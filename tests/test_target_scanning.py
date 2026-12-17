"""Actual Modules/Scheduler/TargetScanning + full LK cast->Defile consumers."""
import argparse,os,sys,unittest
from pathlib import Path
from lupa.lua51 import LuaRuntime as Lua51
from lupa.luajit21 import LuaRuntime as LuaJIT
ROOT=Path(os.environ.get('DBM_TEST_ROOT',Path(__file__).resolve().parents[1]))
HOST=r'''
private={updateFunctions={},modSyncSpam={}};DBM={};DBM_COMMON_L={UNKNOWN='Unknown'};DBM_CORE_L=setmetatable({},{__index=function(_,k)return k..' %s'end});now=100;frames={};logs={};calls={};scheduled={};errors={};outputs={};mods={};grouped=true
function table.wipe(t)for k in pairs(t)do t[k]=nil end end
function strsplit(sep,s)local t={};for v in(s..sep):gmatch('(.-)'..sep)do t[#t+1]=v end;return unpack(t)end
function pack(...)return{n=select('#',...),...}end
function GetTime()return now end;function debugprofilestop()return 0 end
function geterrorhandler()return function(e)errors[#errors+1]=e end end
function CreateFrame(_,name)
 local f={shown=false,events={}};if name then frames[name]=f end
 function f:SetScript(k,v)self[k]=v end;function f:Show()self.shown=true end;function f:Hide()self.shown=false end;function f:IsShown()return self.shown end
 function f:RegisterEvent(e)self.events[e]=true end;function f:UnregisterEvent(e)self.events[e]=nil end
 return f
end
function tick(dt)now=now+(dt or .1);local f=frames.DBMScheduler;if f.OnUpdate then f.OnUpdate(f,dt or .1)end end
guids={boss1='Boss-A',boss1target='Target-A',boss2='Boss-B',boss2target='Target-B',player='Player'}
names={['Boss-A']='Boss A',['Boss-B']='Boss B',['Target-A']='Alice',['Target-B']='Bob',Player='Player'}
cids={['Boss-A']=36597,['Boss-B']=36598};friends={};players={Alice=true,Bob=true,Player=true};guidReads=0
function UnitGUID(u)guidReads=guidReads+1;if onGUID then onGUID(u)end;return guids[u]end
function UnitName(u)return names[guids[u]]end
function UnitExists(u)return guids[u]~=nil end
function UnitPlayerOrPetInRaid()return inGroup~=false end;UnitPlayerOrPetInParty=UnitPlayerOrPetInRaid
function UnitIsFriend(_,u)if onFriend then onFriend(u)end;return friends[u]end
function UnitIsPlayer(u)return players[names[guids[u]]]or false end
function UnitDetailedThreatSituation(u,t)if onThreat then onThreat(u,t)end;return tanking,status end
private.IsInGroup=function()return grouped end
function DBM:Debug(s,level)logs[#logs+1]={s,level}end
function DBM:GetUnitFullName(u)local n=names[guids[u]];if onName then onName(u)end;return n end
function DBM:GetUnitIdFromGUID(guid)for _,u in ipairs({'boss1','boss2','focus','target'})do if guids[u]==guid then return u end end end
function DBM:GetModByName(id)return mods[id]end
function DBM:GetMyPlayerInfo()return 'Player','MAGE'end
function DBM:GetCurrentArea()return 1 end;function DBM:GetCurrentAreaName()return'Test'end
function GetSpellInfo(id)return'Spell'..id,nil,'icon'end;function DBM:GetSpellInfo(id)return GetSpellInfo(id)end
function UnitSpellTargetName()error('native resolver must remain closed')end;function UnitSpellTargetClass()error('native resolver must remain closed')end
bossModPrototype={}
function bossModPrototype:GetUnitCreatureId(u)if onCID then onCID(u)end;return cids[guids[u]]or 0 end
function bossModPrototype:IsTanking(u,b)if onTank then return onTank(self,u,b)end;return isTank or false end
function bossModPrototype:GetLocalizedStrings()return setmetatable({},{__index=function(_,k)return k end})end
function bossModPrototype:SetIcon(...)outputs[#outputs+1]=pack('icon',...)end
function bossModPrototype:CheckNearby()return near or false end
local sink={}
setmetatable(sink,{__index=function(_,method)return function(self,...)outputs[#outputs+1]=pack(self.kind,self.id,method,...)end end})
setmetatable(bossModPrototype,{__index=function(_,key)
 if key:sub(1,3)=='New'then return function(_,id)return setmetatable({kind=key,id=id},{__index=sink})end end
 return function()end
end})
function NewMod(id)local m=setmetatable({id=id,creatureId=36597,Options={Enabled=true},vb={},timers={}},{__index=bossModPrototype});mods[id]=m;return m end
function DBM:NewMod(id)LK=NewMod(id);return LK end
function bossModPrototype:Result(...)outputs[#outputs+1]=pack(self.id,...)end
function event(unit)local f=frames.DBMTargetScanning;if f.events.UNIT_TARGET then f.OnEvent(f,'UNIT_TARGET',unit)end end
DBM.RangeCheck={GetDistance=function(_,u)return 17 end};DBM.Arrow={ShowRunAwayFromUnit=function(_,...)outputs[#outputs+1]=pack('arrow',...)end}
function args(id)return{spellId=id,IsSpellID=function(self,...)for i=1,select('#',...)do if self.spellId==select(i,...)then return true end end return false end}end
'''
def section(s,start,end):a=s.index(start);return s[a:s.index(end,a)]
def vm(kind,baseline=False,mutation=None,lk=False):
    l=kind(unpack_returned_tuples=True);l.execute(HOST)
    for path in ['Modules.lua','Scheduler.lua']:
        l.execute((ROOT/'DBM-Core/modules'/path).read_text('utf-8-sig'),'DBM-Core',l.globals().private)
    p=Path(__file__).parent/'fixtures/target_scanning_baseline.lua'if baseline else ROOT/'DBM-Core/modules/TargetScanning.lua'
    source=p.read_text('utf-8-sig')
    if mutation=='guid':source=source.replace('local function bindingCurrent(sample)\n','local function bindingCurrent(sample)\n\tif true then return sample ~= nil end\n')
    if mutation=='finite-generation':source=source.replace('and byUnit[request.callback] == request','')
    if mutation=='consume':source=source.replace('if not record or record.mod ~= mod or expected and expected ~= record then return end','if not record or record.mod ~= mod then return end')
    l.execute(source,'DBM-Core',l.globals().private)
    core=(ROOT/'DBM-Core/DBM-Core.lua').read_text('utf-8-sig')
    forwarding=section(core,'do\n\tlocal TargetScanning = private:GetModule("TargetScanning")','\ndo\n')
    scheduling=section(core,'function bossModPrototype:Schedule(t, f, ...)','\n-------------')
    l.execute('local private=private;local DBMScheduler=private:GetModule("DBMScheduler");'+forwarding+'\n'+scheduling)
    l.execute('local private=private;'+section(core,'function bossModPrototype:Stop()','\nfunction bossModPrototype:SetUsedIcons'))
    l.execute("scanner=private:GetModule('TargetScanning');scheduler=private:GetModule('DBMScheduler');A=NewMod('A');B=NewMod('B');local original=scheduler.Schedule;function scheduler:Schedule(t,fn,mod,...)scheduled[#scheduled+1]={fn=fn,mod=mod,args=pack(...)};return original(self,t,fn,mod,...)end;function late(index)local j=scheduled[index];return j.fn(unpack(j.args,1,j.args.n))end")
    if lk:
        l.execute((ROOT/'DBM-Icecrown/TheFrozenThrone/LichKing.lua').read_text('utf-8-sig'))
        l.execute("LK.Options.DefileIcon=true;LK.Options.DefileArrow=true;outputs={}")
    return l

class Cases:
    def vm(self,**kw):return vm(self.kind,**kw)
    def test_normal_guid_cid_and_missing_target_public_tuple(self):
        for baseline in [True,False]:
            l=self.vm(baseline=baseline);l.execute("local a=pack(A:GetBossTarget('Boss-A'));assert(a.n==3 and a[1]=='Alice'and a[2]=='boss1target'and a[3]=='boss1');local b=pack(A:GetBossTarget(36597));assert(b.n==3 and b[1]=='Alice');guids.boss1target=nil;local c=pack(A:GetBossTarget(36597));assert(c.n==3 and c[1]==nil and c[2]=='boss1target'and c[3]=='boss1')")
            l=self.vm(baseline=baseline);l.execute("guids.boss1target=nil;guids.focus='Boss-A';guids.focustarget='Target-B';aliasResolves=0;function DBM:GetUnitIdFromGUID(g)aliasResolves=aliasResolves+1;assert(g=='Boss-A');return 'focus'end;local a=pack(A:GetBossTarget('Boss-A'));assert(a.n==3 and a[1]=='Bob'and a[2]=='focustarget'and a[3]=='focus'and aliasResolves==1);local b=pack(A:GetBossTarget(36597));assert(b.n==3 and b[1]=='Bob'and b[2]=='focustarget'and b[3]=='focus'and aliasResolves==2)")
    def test_target_rebind_in_name_read_is_rejected(self):
        l=self.vm();l.execute("onName=function(u)onName=nil;guids[u]='Target-B'end;assert(A:GetBossTarget(36597)==nil)")
        b=self.vm(baseline=True);b.execute("onName=function(u)onName=nil;guids[u]='Target-B'end;assert(A:GetBossTarget(36597)=='Alice')")
    def test_boss_rebind_in_name_and_post_cid_read_is_rejected(self):
        l=self.vm();l.execute("onName=function()onName=nil;guids.boss1='Boss-B'end;assert(A:GetBossTarget(36597)==nil)")
        l=self.vm();l.execute("seen=false;onName=function()seen=true end;onCID=function(u)if seen and u=='boss1'then guids.boss1='Boss-B'end end;assert(A:GetBossTarget(36597)==nil)")
        l=self.vm();l.execute("local f=A.GetUnitCreatureId;function A:GetUnitCreatureId(u)local c=f(self,u);if u=='boss1'then guids.boss1='Boss-B'end;return c end;assert(A:GetBossUnitByCreatureId(36597)=='target')")
    def test_cid_match_then_missing_guid_cannot_index_nil_cache(self):
        l=self.vm();l.execute("local f=A.GetUnitCreatureId;function A:GetUnitCreatureId(u)local c=f(self,u);if u=='boss1'then guids.boss1=nil end;return c end;assert(A:GetBossTarget(36597)==nil)")
    def test_source_unit_filter_and_no_native_resolver(self):
        for baseline in [True,False]:
            l=self.vm(baseline=baseline);l.execute("cids['Target-A']=24207;assert(select('#',A:GetBossTarget(36597))==0);cids['Target-A']=0;A:BossTargetScanner('Boss-A','Result');assert(#outputs==1 and outputs[1][1]=='A'and outputs[1][2]=='Alice')")
    def test_retry_limit_and_callback_fourth_interval_legacy_output(self):
        for baseline in [True,False]:
            l=self.vm(baseline=baseline);l.execute("guids.boss1target=nil;A:BossTargetScanner(36597,'Result',.1,3);tick(.1);tick(.1);assert(#outputs==0 and #scheduled==2);tick(1);assert(#outputs==0)")
            l=self.vm(baseline=baseline);l.execute("A:BossTargetScanner(36597,'Result',.02,15);assert(outputs[1].n==5 and outputs[1][5]==.02)")
    def test_tank_final_filter_enemy_and_onlyplayer_legacy_outputs(self):
        for baseline in [True,False]:
            # Stock UnitIsPlayer consumes only its first argument. Preserve the
            # existing scanner's extra-argument filter policy in this scoped fix.
            l=self.vm(baseline=baseline);l.execute("isTank=true;A:BossTargetScanner(36597,'Result',.1,1);assert(#outputs==1);outputs={};A:BossTargetScanner(36597,'Result',.1,1,nil,nil,nil,nil,true);assert(#outputs==0);isTank=false;players.Alice=false;A:BossTargetScanner(36597,'Result',.1,1,nil,nil,nil,nil,nil,true);assert(#outputs==1)")
    def test_same_cid_distinct_callbacks_and_mods_do_not_cancel_each_other(self):
        l=self.vm();l.execute("A.Other=A.Result;guids.boss1target=nil;A:BossTargetScanner(36597,'Result',.1,3);A:BossTargetScanner(36597,'Other',.1,3);B:BossTargetScanner(36597,'Result',.1,3);guids.boss1target='Target-A';tick(.1);assert(#outputs==3)")
    def test_aborted_old_finite_callback_does_no_read_or_output(self):
        l=self.vm();l.execute("guids.boss1target=nil;A:BossTargetScanner(36597,'Result',.1,3);A:BossTargetScannerAbort(36597,'Result');guids.boss1target='Target-A';local n=guidReads;late(1);assert(#outputs==0 and guidReads==n)")
    def test_replaced_old_finite_callback_cannot_consume_new_generation(self):
        l=self.vm();l.execute("guids.boss1target=nil;A:BossTargetScanner(36597,'Result',.1,3);A:BossTargetScanner(36597,'Result',.1,3);guids.boss1target='Target-B';late(1);assert(#outputs==0);tick(.1);assert(#outputs==1 and outputs[1][2]=='Bob')")
    def test_name_callback_abort_and_restart_preserves_only_new_generation(self):
        l=self.vm();l.execute("onName=function()onName=nil;A:BossTargetScannerAbort(36597,'Result');guids.boss1target='Target-B';A:BossTargetScanner(36597,'Result',.1,3)end;A:BossTargetScanner(36597,'Result',.1,3);assert(#outputs==1 and outputs[1][2]=='Bob')")
    def test_filter_callback_rebind_retries_without_wrong_name(self):
        l=self.vm();l.execute("onTank=function()onTank=nil;guids.boss1target='Target-B';return false end;A:BossTargetScanner(36597,'Result',.1,3);assert(#outputs==0);tick(.1);assert(#outputs==1 and outputs[1][2]=='Bob')")
    def test_module_end_during_read_and_late_task_does_not_revive(self):
        l=self.vm();l.execute("onName=function()onName=nil;private:ClearModuleTasks()end;A:BossTargetScanner(36597,'Result');assert(#outputs==0 and #scheduled==0);guids.boss1target=nil;A:BossTargetScanner(36597,'Result',.1,3);private:ClearModuleTasks();guids.boss1target='Target-A';local n=guidReads;late(1);assert(guidReads==n and #outputs==0);A:BossTargetScanner(36597,'Result');assert(#outputs==1)")
    def test_unit_event_and_allow_tank_deadline_ordinary_output(self):
        for baseline in [True,False]:
            l=self.vm(baseline=baseline);l.execute("A:BossUnitTargetScanner('boss1','Result',1,true);event('boss1');assert(#outputs==1 and outputs[1].n==4 and outputs[1][2]=='Alice'and not frames.DBMTargetScanning.events.UNIT_TARGET)")
            l=self.vm(baseline=baseline);l.execute("A:BossUnitTargetScanner('boss1','Result',1,true);tick(1);assert(#outputs==1 and outputs[1][2]=='Alice')")
    def test_unit_replace_count_and_old_abort_token_are_isolated(self):
        l=self.vm();l.execute("A:BossUnitTargetScanner('boss1','Result',1,true);A:BossUnitTargetScanner('boss1','Result',2,true);late(1);assert(#outputs==0 and frames.DBMTargetScanning.events.UNIT_TARGET);event('boss1');assert(#outputs==1 and not frames.DBMTargetScanning.events.UNIT_TARGET);late(2);assert(#outputs==1);A:BossUnitTargetScanner('boss1','Result',1,true);event('boss1');assert(#outputs==2 and not frames.DBMTargetScanning.events.UNIT_TARGET)")
    def test_unit_callback_reentrant_start_is_not_erased(self):
        l=self.vm();l.execute("local f=A.Result;function A:Result(...)f(self,...);if #outputs==1 then self:BossUnitTargetScanner('boss1','Result',1,true)end end;A:BossUnitTargetScanner('boss1','Result',1,true);event('boss1');assert(#outputs==1 and frames.DBMTargetScanning.events.UNIT_TARGET);event('boss1');assert(#outputs==2 and not frames.DBMTargetScanning.events.UNIT_TARGET)")
    def test_unit_abort_owner_and_clear_all_preserve_other_owner(self):
        l=self.vm();l.execute("A:BossUnitTargetScanner('boss1','Result',1,true);B:BossUnitTargetScanner('boss2','Result',1,true);A:BossUnitTargetScannerAbort('boss2');A:BossUnitTargetScannerAbort();assert(frames.DBMTargetScanning.events.UNIT_TARGET);event('boss1');assert(#outputs==0);event('boss2');assert(#outputs==1 and outputs[1][1]=='B'and not frames.DBMTargetScanning.events.UNIT_TARGET)")
    def test_unit_name_and_threat_rebind_do_not_produce_wrong_target(self):
        for hook in ["onName=function()onName=nil;guids.boss1target='Target-B'end","onThreat=function()onThreat=nil;guids.boss1target='Target-B'end","onName=function()onName=nil;guids.boss1='Boss-B'end"]:
            l=self.vm();l.execute("A:BossUnitTargetScanner('boss1','Result',1);"+hook+";event('boss1');assert(#outputs==0)")
    def test_unit_callback_error_is_clean_and_new_scan_recovers(self):
        l=self.vm();l.execute("local original=A.Result;local failure={};function A:Result()error(failure)end;A:BossUnitTargetScanner('boss1','Result',1,true);local ok,e=pcall(event,'boss1');assert(not ok and e==failure and not frames.DBMTargetScanning.events.UNIT_TARGET);A.Result=original;A:BossUnitTargetScanner('boss1','Result',1,true);event('boss1');assert(#outputs==1)")
        l=self.vm();l.execute("local original=A.Result;local failure={};function A:Result()error(failure)end;A:BossUnitTargetScanner('boss1','Result',1,true);local ok,e=pcall(tick,1);assert(not ok and e==failure and not frames.DBMTargetScanning.events.UNIT_TARGET);A.Result=original;A:BossUnitTargetScanner('boss1','Result',1,true);event('boss1');assert(#outputs==1)")
    def test_repeated_stop_inside_callback_does_not_requeue(self):
        l=self.vm();l.execute("local f=A.Result;function A:Result(...)f(self,...);self:StopRepeatedScan('Result')end;A:StartRepeatedScan(36597,'Result');assert(#outputs==1 and #scheduled==0)")
        l=self.vm();l.execute("local original=A.Result;local failure={};function A:Result()error(failure)end;local ok,e=pcall(A.StartRepeatedScan,A,36597,'Result');assert(not ok and e==failure and #scheduled==0);A.Result=original;A:StartRepeatedScan(36597,'Result');assert(#outputs==1 and #scheduled==1)")
    def test_repeated_restart_and_module_epoch_ignore_old_callbacks(self):
        l=self.vm();l.execute("local f=A.Result;function A:Result(...)f(self,...);if #outputs==1 then self:StopRepeatedScan('Result');self:StartRepeatedScan(36597,'Result')end end;A:StartRepeatedScan(36597,'Result');assert(#outputs==2 and #scheduled==1);private:ClearModuleTasks();local n=guidReads;late(1);assert(#outputs==2 and guidReads==n and not frames.DBMTargetScanning.events.UNIT_TARGET)")
    def test_actual_lk_cast_to_scanner_defile_warning_icon_and_arrow(self):
        for baseline in [True,False]:
            l=self.vm(baseline=baseline,lk=True);l.execute("LK:SPELL_CAST_START(args(72762));assert(LK.vb.defileCount==1);assert(outputs[1][1]=='icon'and outputs[1][2]=='Alice');local found=false;for _,r in ipairs(outputs)do if r[1]=='NewTargetCountDistanceAnnounce'and r[3]=='Show'then assert(r[2]==72762 and r[4]==1 and r[5]=='Alice'and r[6]==17);found=true end end;assert(found);assert(outputs[3][1]=='arrow'and outputs[3][2]=='boss1target')")
    def test_actual_defile_rebind_no_wrong_personal_alert_then_fresh_retry(self):
        l=self.vm(lk=True);l.execute("onName=function()onName=nil;guids.boss1target='Player'end;LK:SPELL_CAST_START(args(72762));for _,r in ipairs(outputs)do assert(r[1]~='icon'and r[1]~='NewSpecialWarningMoveAway')end;tick(.021);local personal=false;for _,r in ipairs(outputs)do if r[1]=='icon'then assert(r[2]=='Player')end;if r[1]=='NewSpecialWarningMoveAway'and r[3]=='Show'then personal=true end end;assert(personal)")
    def test_compiling_guid_generation_and_abort_mutations_are_rejected(self):
        probes={
          'guid':"onName=function(u)onName=nil;guids[u]='Target-B'end;assert(A:GetBossTarget(36597)==nil)",
          'finite-generation':"guids.boss1target=nil;A:BossTargetScanner(36597,'Result',.1,3);A:BossTargetScanner(36597,'Result',.1,3);guids.boss1target='Target-A';late(1);assert(#outputs==0)",
          'consume':"A:BossUnitTargetScanner('boss1','Result',1,true);A:BossUnitTargetScanner('boss1','Result',2,true);late(1);assert(#outputs==0)"}
        for name,probe in probes.items():
            with self.subTest(mutation=name):
                self.vm().execute(probe)
                with self.assertRaises(Exception):self.vm(mutation=name).execute(probe)
    def test_actual_stop_owned_finite_unit_repeated_and_other_mod_continues(self):
        l=self.vm();l.execute("guids.boss1target=nil;A:BossTargetScanner(36597,'Result',.1,3);A:BossUnitTargetScanner('boss1','Result',1,true);B:BossUnitTargetScanner('boss2','Result',1,true);A:StartRepeatedScan(36597,'Result');guids.boss2target=nil;B:BossTargetScanner(36598,'Result',.1,3);B.Other=B.Result;B:StartRepeatedScan(36598,'Other');A:Stop();guids.boss1target='Target-A';guids.boss2target='Target-B';local n=guidReads;late(1);late(4);assert(guidReads==n and #outputs==0);event('boss1');assert(#outputs==0);event('boss2');assert(#outputs==1 and outputs[1][1]=='B');tick(.1);assert(#outputs==3 and outputs[2][1]=='B'and outputs[3][1]=='B');B:Stop();A:BossTargetScanner(36597,'Result');assert(#outputs==4 and outputs[4][1]=='A')")
    def test_actual_stop_during_name_read_and_repeated_callback_does_not_revive(self):
        l=self.vm();l.execute("onName=function()onName=nil;A:Stop()end;A:BossTargetScanner(36597,'Result');assert(#outputs==0 and #scheduled==0);onName=function()onName=nil;A:Stop()end;A:BossUnitTargetScanner('boss1','Result',1,true);event('boss1');assert(#outputs==0 and not frames.DBMTargetScanning.events.UNIT_TARGET);local f=A.Result;function A:Result(...)f(self,...);self:Stop()end;A:StartRepeatedScan(36597,'Result');assert(#outputs==1 and #scheduled==1);A.Result=f;A:StartRepeatedScan(36597,'Result');assert(#outputs==2 and #scheduled==2)")
    def test_actual_stop_then_callback_restart_preserves_fresh_monitor(self):
        l=self.vm();l.execute("local f=A.Result;function A:Result(...)f(self,...);if #outputs==1 then self:Stop();self:BossUnitTargetScanner('boss1','Result',1,true)end end;A:BossUnitTargetScanner('boss1','Result',1,true);event('boss1');assert(#outputs==1 and frames.DBMTargetScanning.events.UNIT_TARGET);late(1);assert(#outputs==1);event('boss1');assert(#outputs==2 and not frames.DBMTargetScanning.events.UNIT_TARGET)")
class Lua51Targets(Cases,unittest.TestCase):kind=Lua51
class LuaJITTargets(Cases,unittest.TestCase):kind=LuaJIT
if __name__=='__main__':
    p=argparse.ArgumentParser(add_help=False);p.add_argument('--root',type=Path);a,left=p.parse_known_args()
    if a.root:ROOT=a.root.resolve()
    unittest.main(argv=[sys.argv[0]]+left)
