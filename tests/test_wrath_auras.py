"""Demand-read common-field provider -> actual InfoFrame, both VMs and ZIP roots."""
import argparse,os,sys,unittest,time,statistics
from pathlib import Path
from lupa.lua51 import LuaRuntime as Lua51
from lupa.luajit21 import LuaRuntime as LuaJIT
ROOT=Path(os.environ.get('DBM_TEST_ROOT',Path(__file__).resolve().parents[1]))
HOST=r'''
private={};UIParent={};now=100;rows={};group={'raid1','raid2'};hidden={};dead={};tank={};guids={};nativeCalls=0;legacyCalls=0;guidCalls=0
strmatch=string.match
function string.split(sep,s)local t={};for x in(s..sep):gmatch('(.-)'..sep)do t[#t+1]=x end;return unpack(t)end
function wipe(t)for k in pairs(t)do t[k]=nil end return t end;table.wipe=wipe
function UnitGUID(u)guidCalls=guidCalls+1;return guids[u]or'id-'..u end
function UnitExists()return true end;function UnitIsVisible(u)return not hidden[u]end
function UnitName(u)return u end;function UnitClass()return 'Mage','MAGE'end
function GetTime()return now end;function UnitIsUnit(a,b)return a==b end
function UnitIsDeadOrGhost(u)return dead[u]end
function UnitGroupRolesAssigned(u)return tank[u]and'TANK'or'DAMAGER'end
function UnitPower()return 50 end;function UnitPowerMax()return 100 end
function GetPartyAssignment()return false end;function GetRaidTargetIndex()return nil end
function GetSpellInfo(id)return spellName or'Watch','Rank 2','icon',1,false,0,1000,0,30 end
function aura(id,name,expiry,count,caster)return {n=11,name or'Watch','Rank 2','icon',count or 0,'Magic',10,expiry or 120,caster or'player',false,true,id}end
function put(u,index,row,filter)rows[u]=rows[u]or{HELPFUL={},HARMFUL={}};rows[u][filter or'HELPFUL'][index]=row end
function legacy(u,index,filter)legacyCalls=legacyCalls+1;local row=rows[u]and rows[u][filter][index];if row then return unpack(row,1,11)end end
function UnitBuff(u,i)return legacy(u,i,'HELPFUL')end;function UnitDebuff(u,i)return legacy(u,i,'HARMFUL')end;UnitAura=UnitBuff
function installNative()
 C_UnitAuras={}
 function C_UnitAuras.GetAuraDataByIndex(u,index,filter)
  nativeCalls=nativeCalls+1
  if mutate then mutate(u,index,filter)end
  if fault=='throw'then error('native aura')end
  if fault=='false'then return false end
  local row=rows[u]and rows[u][filter][index];if not row then return nil end
  local r={name=row[1],icon=row[3],applications=row[4],dispelName=row[5],duration=row[6],expirationTime=row[7],sourceUnit=row[8],isStealable=row[9],spellId=row[11],auraInstanceID=1000+index}
  if fault=='count'then r.applications=false elseif fault=='expiry'then r.expirationTime=0/0 elseif fault=='id'then r.spellId=nil end
  return r
 end
end
DBM={Options={InfoFrameLines=0,InfoFrameCols=0,InfoFrameFontSize=12,InfoFrameFont='standardFont',InfoFrameFontStyle='none'}}
function DBM:Debug()end
function DBM:GetGroupMembers()local i=0;return function()i=i+1;return group[i]end end
function DBM:GetUnitFullName(u)return u end
function DBM:GetShortServerName(u)return u end
function DBM:GetRaidUnitId(u)return u end
function DBM:GetGroupId(u)return tonumber(u:match('%d+'))or 0 end
function DBM:Schedule(_,fn,...)fn(...)end;function DBM:Unschedule()end
NORMAL_FONT_COLOR={r=1,g=1,b=1};RAID_CLASS_COLORS={MAGE=NORMAL_FONT_COLOR};SPELL_FAILED_OUT_OF_RANGE='OUT OF RANGE';DBM_CORE_L=setmetatable({},{__index=function(_,k)return k end})
frames={};local methods={}
function methods:SetText(v)self.text=v end;function methods:SetTextColor(...)self.color={...}end
function methods:Show()self.shown=true end;function methods:Hide()self.shown=false end;function methods:IsShown()return self.shown end
function methods:SetScript(k,v)self[k]=v end
function methods:SetSize(w,h)self.width=w;self.height=h end;function methods:SetWidth(w)self.width=w end
function methods:GetStringWidth()return #(tostring(self.text or''))*6 end
function methods:SetPoint(...)self.point={...}end
function methods:CreateFontString(name)local w=setmetatable({},{__index=methods});if name then self[name]=w end;return w end
for _,name in ipairs({'SetFrameStrata','SetBackdrop','SetClampedToScreen','EnableMouse','SetToplevel','SetMovable','RegisterForDrag','RegisterEvent','UnregisterEvent','SetFont','SetJustifyH','StartMoving','StopMovingOrSizing'})do methods[name]=function()end end
function CreateFrame(_,name)local w=setmetatable({},{__index=methods});frames[name]=w;return w end
function view()
 local f=frames.DBMInfoFrame;local t={};if not f then return ''end
 for i,v in ipairs(f.lines)do if v.shown then t[#t+1]=tostring(v.text)..'/'..table.concat(v.color or{},',')end end
 return table.concat(t,'|')
end
'''

def read(path):return (ROOT/path).read_text('utf-8-sig')
def vm(engine,baseline=False,strategy='index'):
    l=engine(unpack_returned_tuples=True);l.execute(HOST)
    l.execute(read('DBM-Core/Libs/Ace3/LibStub/LibStub.lua'))
    l.execute(read('DBM-Core/Libs/LibMortoizeWrathAPI-1.0/LibMortoizeWrathAPI-1.0.lua'))
    l.execute(read('DBM-Core/modules/Metadata.lua'),'DBM-Core',l.globals().private)
    core=read('DBM-Core/DBM-Core.lua');a=core.index('function DBM:GetSpellInfo(spellId)');b=core.index('function DBM:UNIT_DIED(args)',a);l.execute(core[a:b])
    l.execute(read('DBM-Core/modules/AuraQuery.lua'),'DBM-Core',l.globals().private)
    l.globals().private.AuraQuery.strategy=strategy
    l.globals().private.AuraQuery.enabled=True
    l.execute("local a=LibStub:NewLibrary('AceTimer-3.0',999);function a:ScheduleRepeatingTimer(fn,period)ticker=fn;return 1 end;function a:CancelTimer()ticker=nil end;local b=LibStub:NewLibrary('SpecializedAbsorbs-1.0',999);function b.UnitTotal()return 0 end")
    src=(Path(__file__).parent/'fixtures/aura_info_baseline.lua').read_text('utf-8-sig')if baseline else read('DBM-Core/DBM-InfoFrame.lua')
    l.execute(src,'DBM-Core',l.globals().private)
    l.execute("helper=LibStub('LibMortoizeWrathAPI-1.0');Q=private.AuraQuery")
    return l

class AuraCases:
    def vm(self,**kwargs):return vm(self.engine,**kwargs)
    def test_public_legacy_tuples_rank_consolidate_and_sixty_remain(self):
        l=self.vm();l.execute("installNative();for i=1,61 do put('raid1',i,aura(i,'A'..i))end;local n,r,_,c,_,_,e,_,_,sc,id=DBM:UnitBuff('raid1',60);assert(n=='A60'and r=='Rank 2'and c==0 and e==120 and sc==true and id==60);assert(DBM:UnitBuff('raid1',61)==nil and nativeCalls==0)")
    def test_source_first_four_alternatives_and_sixty_boundary(self):
        for strategy in ['index','bulk']:
            l=self.vm(strategy=strategy);l.execute("installNative();put('raid1',1,aura(4,'Earlier',110,1));put('raid1',2,aura(1,'Later',140,2));local ok,n,c,e=Q:Find('raid1','HELPFUL',1,2,3,4);assert(ok and n=='Earlier'and c==1 and e==110 and nativeCalls>0)")
            l=self.vm(strategy=strategy);l.execute("installNative();for i=1,61 do put('raid1',i,aura(i,'A'..i))end;local ok,n=Q:Find('raid1','HELPFUL',60);assert(ok and n=='A60');ok,n=Q:Find('raid1','HELPFUL',61);assert(ok and n==nil)")
    def test_duplicate_name_preserves_first_record_and_sparse_input(self):
        l=self.vm();l.execute("installNative();put('raid1',1,aura(1,'Same',110,2));put('raid1',2,aura(2,'Same',150,5));local ok,n,c,e=Q:Find('raid1','HELPFUL','Same');assert(ok and c==2 and e==110);ok,n,c=Q:Find('raid1','HELPFUL',nil,nil,2);assert(ok and c==5)")
    def test_no_native_getter_is_no_library_or_guid_work(self):
        l=self.vm();l.execute("LibStub=nil;UnitGUID=function()error('must not read')end;assert(Q:Find('raid1','HELPFUL',1)==false and nativeCalls==0)")
    def test_absence_partial_fault_invalid_and_recovery(self):
        for fault in ['throw','false','count','expiry','id']:
            for strategy in ['index','bulk']:
                with self.subTest(fault=fault,strategy=strategy):
                    l=self.vm(strategy=strategy);l.globals().fault=fault;l.execute("installNative();put('raid1',1,aura(1));assert(Q:Find('raid1','HELPFUL',1)==false);fault=nil;local ok,n=Q:Find('raid1','HELPFUL',1);assert(ok and n=='Watch')")
    def test_missing_metadata_and_invisible_native_are_legacy(self):
        for defect in ["LibStub=nil","helper.ReadAuraByIndex=false;helper.CaptureUnitAuras=false","helper.GetContractVersion=function()return 2 end","UnitIsVisible=nil","hidden.raid1=true"]:
            l=self.vm();l.execute("installNative();put('raid1',1,aura(1));"+defect+";assert(Q:Find('raid1','HELPFUL',1)==false)")
    def test_guid_alias_rebind_reference_and_callback_time_freshness(self):
        l=self.vm();l.execute("installNative();guids.raid1='same';guids.target='same';put('raid1',1,aura(1,'A',110,1));put('target',1,aura(1,'A',110,1));local ok,n,c=Q:Find('raid1','HELPFUL',1);assert(ok and c==1);put('target',1,aura(1,'A',140,4));ok,n,c=Q:Find('target','HELPFUL',1);assert(ok and c==4)")
        for change in ["guids[u]='new-guid'","UnitIsVisible=function()return true end"]:
            l=self.vm();l.execute("installNative();put('raid1',1,aura(1));mutate=function(u) "+change+" end;assert(Q:Find('raid1','HELPFUL',1)==false)")
    def test_actual_infoframe_presence_expiry_stack_and_filters_match_baseline(self):
        for event in ['playerbuff','playergooddebuff','playerbaddebuff','playerdebuffremaining','playerbuffremaining','reverseplayerbaddebuff','playerbuffstacks','playerdebuffstacks','playerpower']:
            reference=None
            for baseline,strategy,fault in [(True,'index',None),(False,'index',None),(False,'bulk',None),(False,'index','throw'),(False,'index','false')]:
                with self.subTest(event=event,baseline=baseline,strategy=strategy,fault=fault):
                    l=self.vm(baseline=baseline,strategy=strategy);l.globals().fault=fault
                    l.execute("installNative();put('raid1',1,aura(1,'Watch',114,0));put('raid2',1,aura(2,'Watch',0,3));put('raid1',1,aura(1,'Watch',108,2),'HARMFUL');put('raid2',1,aura(2,'Other',120,5),'HARMFUL');function UnitPower()return 50 end;function UnitPowerMax()return 100 end")
                    # The complete InfoFrame constructor, sorting, color, width,
                    # Show's immediate reads and the existing 0.5s ticker run.
                    if event=='playerpower':l.execute("DBM.InfoFrame:Show(5,'playerpower',40,0,1);ticker()")
                    else:l.globals().event=event;l.execute("DBM.InfoFrame:Show(5,event,1);ticker()")
                    state=l.globals().view()
                    if reference is None:reference=state
                    self.assertEqual(reference,state)
                    if not baseline and fault is None:self.assertGreater(l.globals().nativeCalls,0)
    def test_full_infoframe_tank_dead_and_spirit_filters(self):
        for baseline in [True,False]:
            l=self.vm(baseline=baseline);l.execute("installNative();group={'raid1','raid2','raid3'};tank.raid1=true;dead.raid2=true;DBM.InfoFrame:Show(5,'playerbuff',1,true);assert(view():find('raid3',1,true)and not view():find('raid1',1,true)and not view():find('raid2',1,true));put('raid3',1,aura(27827,'Spirit'));DBM.InfoFrame:Show(5,'reverseplayerbaddebuff',1,true);assert(view()=='')")
    def test_retained_native_row_does_not_change_returned_scalars(self):
        l=self.vm();l.execute("installNative();put('raid1',1,aura(1,'Watch',112,2));local ok,n,c,e=Q:Find('raid1','HELPFUL',1);put('raid1',1,aura(1,'Changed',190,8));assert(ok and n=='Watch'and c==2 and e==112)")
    def test_modeled_native_detachment_is_not_a_false_acceptance_pass(self):
        l=self.vm();l.execute("installNative();put('raid1',1,aura(1));Q.enabled=false;DBM.InfoFrame:Show(5,'playerbuffstacks',1);assert(view():find('raid1',1,true))")
        with self.assertRaises(Exception):l.execute('assert(nativeCalls>0)')

class Lua51Aura(AuraCases,unittest.TestCase):engine=Lua51
class LuaJITAura(AuraCases,unittest.TestCase):engine=LuaJIT

if __name__=='__main__':
    parser=argparse.ArgumentParser(add_help=False);parser.add_argument('--root',type=Path)
    args,remaining=parser.parse_known_args()
    if args.root:ROOT=args.root.resolve()
    unittest.main(argv=[sys.argv[0]]+remaining)
