"""Whole Arrow source: legacy differential and explicit world/frozen interfaces."""
import argparse,os,sys,unittest,math
from pathlib import Path
from lupa.lua51 import LuaRuntime as Lua51
from lupa.luajit21 import LuaRuntime as LuaJIT
from test_wrath_geometry_provider import HOST as GEOMETRY_HOST
ROOT=Path(os.environ.get('DBM_TEST_ROOT',Path(__file__).resolve().parents[1]))
HOST=r'''
private=Private;UIParent={};DBM_CORE_L={};SlashCmdList={};now=100;heading=0;mapReads=0;mapFixes=0;restricted=false
mapPositions={player={.5,.5},raid1={.6,.6}};DBM={Options={}};DBT={};named={};textures={};scheduled={}
function DBM:HasMapRestrictions()return restricted end;function DBM:GetMapSize()return 100,200 end
function DBM:Schedule(t,fn)scheduled[#scheduled+1]={t,fn}end;function DBM:Unschedule()end
function DBT:CreateBar(...)barArgs={...}end
function GetTime()return now end;function GetPlayerFacing()return heading end
function GetMapInfo()return mapName or'TestMap'end;function GetCurrentMapDungeonLevel()return mapFloor or 1 end
function GetPlayerMapPosition(u)mapReads=mapReads+1;local p=mapPositions[u]or{0,0};return unpack(p)end
function SetMapToCurrentZone()mapFixes=mapFixes+1 end
local methods={}
function methods:SetScript(k,v)self[k]=v end;function methods:SetSize(w,h)self.width=w;self.height=h end
function methods:Show()self.shown=true end;function methods:Hide()self.shown=false;if self.OnHide then self.OnHide(self)end end;function methods:IsShown()return self.shown end
function methods:SetText(v)self.text=v end;function methods:SetVertexColor(...)self.color={...}end
function methods:SetTexCoord(...)self.uv={...}end;function methods:SetTexture(v)self.texture=v end
function methods:CreateFontString()return CreateFrame('Font')end
function methods:CreateTexture()local f=CreateFrame('Texture');textures[#textures+1]=f;return f end
for _,k in ipairs({'SetFrameStrata','SetMovable','EnableMouse','RegisterForDrag','SetPoint','SetAllPoints','StartMoving','StopMovingOrSizing','RegisterEvent','UnregisterEvent'})do methods[k]=function()end end
function CreateFrame(_,name)local f=setmetatable({},{__index=methods});if name then named[name]=f end;return f end
function Tick(e)now=now+e;local f=named.DBMArrow;if f.shown then f.OnUpdate(f,e)end end
function output()local f=named.DBMArrow;local a=textures[1];local t={tostring(f.shown),tostring(f.distance.text)};for _,v in ipairs(a.uv or{})do t[#t+1]=tostring(v)end;for _,v in ipairs(a.color or{})do t[#t+1]=tostring(v)end;return table.concat(t,'/')end
'''
def vm(kind,baseline=False,mutation=None):
    l=kind(unpack_returned_tuples=True);l.execute(GEOMETRY_HOST+HOST)
    for path in ['RangeGeometry.lua','ArrowGeometry.lua']:
        l.execute((ROOT/'DBM-Core/modules'/path).read_text('utf-8-sig'),'DBM-Core',l.globals().private)
    p=Path(__file__).parent/'fixtures/arrow_baseline.lua'if baseline else ROOT/'DBM-Core/DBM-Arrow.lua'
    source=p.read_text('utf-8-sig')
    if mutation=='follow':source=source.replace('targetType, targetPlayer, worldPoint = "world", nil, point','targetType, targetPlayer, worldPoint = "player", unit, nil')
    if mutation=='axes':source=source.replace('atan2(-dx, -dy)','atan2(-dy, -dx)')
    l.execute(source,'DBM-Core',l.globals().private)
    return l
class Cases:
    def vm(self,**kw):return vm(self.kind,**kw)
    def test_default_and_no_api_all_original_arrow_modes_match_frozen_baseline(self):
        for code in ["DBM.Arrow:ShowRunTo('raid1',0,0,10)","DBM.Arrow:ShowRunAway(.6,.6,12,5)","DBM.Arrow:ShowStatic(90,5)","DBM.Arrow:Move()"]:
            state=[]
            for baseline in [True,False]:
                l=self.vm(baseline=baseline);l.execute('UnitPosition=nil;'+code+';Tick(.1);Tick(.1)');state.append(l.globals().output())
            self.assertEqual(*state)
    def test_legacy_frozen_unit_helper_preserves_old_map_capture(self):
        l=self.vm();l.execute("UnitPosition=nil;DBM.Arrow:ShowRunAwayFromUnit('raid1',12,5);mapPositions.raid1={.1,.1};Tick(.1)")
        b=self.vm(baseline=True);b.execute("DBM.Arrow:ShowRunAway(.6,.6,12,5);mapPositions.raid1={.1,.1};Tick(.1)")
        self.assertEqual(l.globals().output(),b.globals().output())
        # A later map addon changes the callback's global getter while Arrow's
        # own player-map cache keeps its original binding, exactly as before.
        l=self.vm();l.execute("UnitPosition=nil;oldPosition=GetPlayerMapPosition;GetPlayerMapPosition=function(u)if u=='raid1'then return .8,.7 end;return oldPosition(u)end;DBM.Arrow:ShowRunAwayFromUnit('raid1',50,5);Tick(.1)")
        b=self.vm(baseline=True);b.execute("DBM.Arrow:ShowRunAway(.8,.7,50,5);Tick(.1)")
        self.assertEqual(l.globals().output(),b.globals().output())
        # NorthrendBeasts captured its originals on module load; it passes them
        # explicitly rather than accidentally taking a later global provider.
        l=self.vm();l.execute("UnitPosition=nil;oldPosition=GetPlayerMapPosition;GetPlayerMapPosition=function()return .8,.7 end;DBM.Arrow:ShowRunAwayFromUnit('raid1',50,5,oldPosition,SetMapToCurrentZone);Tick(.1)")
        b=self.vm(baseline=True);b.execute("DBM.Arrow:ShowRunAway(.6,.6,50,5);Tick(.1)")
        self.assertEqual(l.globals().output(),b.globals().output())
    def test_native_world_live_cardinals_distance_facing_and_retarget(self):
        l=self.vm();l.execute("DBM.Arrow:SetWorldGeometryEnabled(true);positions.raid1=P(120,200,99,0);DBM.Arrow:ShowRunTo('raid1',0,0);Tick(.1);assert(named.DBMArrow.distance.text=='20y'and mapReads==0 and calls['UnitPosition:raid1']>0);north=output();heading=math.pi;Tick(.1);assert(output()~=north);positions.raid1=P(100,180,99,0);Tick(.1);assert(named.DBMArrow.distance.text=='20y');positions.raid1=P(100,190,99,0);Tick(.1);assert(named.DBMArrow.distance.text=='10y')")
    def test_world_frozen_target_movement_and_current_map_hide(self):
        l=self.vm();l.execute("DBM.Arrow:SetWorldGeometryEnabled(true);positions.raid1=P(120,200,99,0);DBM.Arrow:ShowRunAwayFromUnit('raid1',50,5);Tick(.1);snapshot=output();positions.raid1=P(100,180,99,0);Tick(.1);assert(output()==snapshot);positions.player=P(101,200,30,0);Tick(.1);assert(output()~=snapshot);positions.player=P(101,200,30,1);Tick(.1);assert(not DBM.Arrow:IsShown())")
    def test_partial_visibility_vehicle_malformed_heading_and_native_fault_fall_back_live(self):
        for code in ["UnitPosition=nil","visible.raid1=false","vehicles.player=true","faults.UnitPosition=true","heading=0/0","positions.raid1=P(120,200,0,1)","positions.raid1=P(120,200,0,0,3)"]:
            l=self.vm();l.execute("DBM.Arrow:SetWorldGeometryEnabled(true);"+code+";DBM.Arrow:ShowRunTo('raid1',0,0);Tick(.1)")
            b=self.vm(baseline=True);b.execute(code+";DBM.Arrow:ShowRunTo('raid1',0,0);Tick(.1)")
            # A NaN heading is an invalid legacy input too; native must reject it.
            if code=='heading=0/0':self.assertGreater(l.globals().mapReads,1)
            else:self.assertEqual(l.globals().output(),b.globals().output())
    def test_frozen_own_point_does_not_read_old_unit_or_infer_ground_target(self):
        l=self.vm();l.execute("DBM.Arrow:SetWorldGeometryEnabled(true);DBM.Arrow:ShowRunAwayFromUnit('raid1',100,5);local count=calls['UnitPosition:raid1'];guids.raid1='rebound';positions.raid1=nil;Tick(.1);assert(calls['UnitPosition:raid1']==count and DBM.Arrow:IsShown());DBM.Arrow:Hide();assert(not DBM.Arrow:IsShown());assert(not DBM.Arrow:SetWorldGeometryEnabled(1))")
    def test_native_runaway_hide_distance_and_timeout(self):
        l=self.vm();l.execute("DBM.Arrow:SetWorldGeometryEnabled(true);positions.raid1=P(120,200,0,0);DBM.Arrow:ShowRunAwayFromUnit('raid1',20,5);Tick(.1);assert(not DBM.Arrow:IsShown());DBM.Arrow:ShowRunAwayFromUnit('raid1',30,1);Tick(2);assert(not DBM.Arrow:IsShown());DBM.Arrow:ShowStatic(90,1);Tick(.1);assert(DBM.Arrow:IsShown())")
    def test_frozen_follow_and_world_axis_mutations_are_detected(self):
        frozen="DBM.Arrow:SetWorldGeometryEnabled(true);DBM.Arrow:ShowRunAwayFromUnit('raid1',100,5);Tick(.1);local old=output();positions.raid1=P(130,190,0,0);Tick(.1);assert(output()==old)"
        self.vm().execute(frozen)
        with self.assertRaises(Exception):self.vm(mutation='follow').execute(frozen)
        normal=self.vm();normal.execute("DBM.Arrow:SetWorldGeometryEnabled(true);positions.raid1=P(120,200,30,0);DBM.Arrow:ShowRunTo('raid1');Tick(.1)")
        bad=self.vm(mutation='axes');bad.execute("DBM.Arrow:SetWorldGeometryEnabled(true);positions.raid1=P(120,200,30,0);DBM.Arrow:ShowRunTo('raid1');Tick(.1)")
        self.assertNotEqual(normal.globals().output(),bad.globals().output())
class Lua51Arrow(Cases,unittest.TestCase):kind=Lua51
class LuaJITArrow(Cases,unittest.TestCase):kind=LuaJIT
if __name__=='__main__':
    p=argparse.ArgumentParser(add_help=False);p.add_argument('--root',type=Path);a,left=p.parse_known_args()
    if a.root:ROOT=a.root.resolve()
    unittest.main(argv=[sys.argv[0]]+left)
