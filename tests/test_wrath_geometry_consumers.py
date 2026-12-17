"""Full RangeCheck source -> actual Show/AnimationGroup/OnLoop/UI consumers.

Frozen pre-geometry baseline is data, loaded as Lua in an explicit host. No game
or native timing claims. --root / DBM_TEST_ROOT support extracted installers.
"""
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import unittest

ROOT=Path(os.environ.get('DBM_TEST_ROOT',Path(__file__).resolve().parents[1]))
if '--root' in sys.argv:
    index=sys.argv.index('--root');ROOT=Path(sys.argv[index+1]);del sys.argv[index:index+2]
FIXTURES=Path(__file__).parent/'fixtures'
BASELINE_COMMIT='99b2cc50e72e09c7434d6205e288c1f0bb4fa87d'
PINS={'geometry_range_baseline.txt':'e502c2b3522a7e46ff148c2f37de087f883fd6d2d6e0697af55d5fc44a027110',
      'geometry_core_baseline.txt':'a3675617520cae20e6347037ab92e4df49383c7fb2523943bf8eda7ec21b5b59'}


def load(engine,baseline=False,mutation=None):
    lua=importlib.import_module('lupa.'+engine).LuaRuntime(unpack_returned_tuples=True)
    lua.execute((FIXTURES/'geometry_host.txt').read_text('utf-8-sig'),name='@geometry-host')
    # Actual map functions, pinned alongside the unchanged map-size baseline.
    lua.execute((FIXTURES/'geometry_core_baseline.txt').read_text('utf-8-sig'),name='@actual-Core-map-methods')
    # Use the actual localized RangeCheck strings, including format arity.
    locale=(ROOT/'DBM-Core/localization.en.lua').read_text('utf-8-sig')
    lines=[line for line in locale.splitlines()if line.startswith(('L.RANGECHECK_','L.RANGERADAR_'))]
    lua.execute('DBM_CORE_L={};local L=DBM_CORE_L\n'+'\n'.join(lines))
    text=(FIXTURES/'geometry_range_baseline.txt').read_text('utf-8-sig')if baseline else(ROOT/'DBM-Core/DBM-RangeCheck.lua').read_text('utf-8-sig')
    if mutation=='roster-boundary':text=text.replace('range < activeRange + 0.5','range <= activeRange + 0.5')
    elif mutation=='boss-boundary':text=text.replace('range <= activeRange','range < activeRange')
    elif mutation=='line-limit':text=text.replace('closePlayer < 6','closePlayer < 5')
    elif mutation=='reverse':text=text.replace('local reverse = mainFrame.reverse','local reverse = false')
    elif mutation=='facing':text=text.replace('rotation = pi2 - (GetPlayerFacing() or 0)','rotation = 0')
    elif mutation=='sound-cadence':text=text.replace('(GetTime() - soundUpdate) < 5','(GetTime() - soundUpdate) < 0')
    elif mutation=='cadence':text=text.replace('anim:SetDuration(0.05)','anim:SetDuration(0.1)')
    elif mutation=='dead-filter':text=text.replace('and not UnitIsDeadOrGhost(uId)','')
    module=ROOT/'DBM-Core/modules/RangeGeometry.lua'
    if not baseline and module.exists():
        lua.execute('return function(...)\n'+module.read_text('utf-8-sig')+'\nend',name='@RangeGeometry.lua')('DBM-Core',lua.globals().private)
    probe=ROOT/'DBM-Core/modules/RangeGeometryProbe.lua'
    if not baseline and probe.exists():
        lua.execute('return function(...)\n'+probe.read_text('utf-8-sig')+'\nend',name='@RangeGeometryProbe.lua')('DBM-Core',lua.globals().private)
    lua.execute('return function(...)\n'+text+'\nend',name='@actual-full-RangeCheck.lua')('DBM-Core',lua.globals().private)
    lua.execute('''
        DBM:RegisterMapSize('TestMap',1,1024,512)
        local actual=DBM.HasMapRestrictions
        function DBM:HasMapRestrictions()if forcedRestrictions~=nil then return forcedRestrictions end;return actual(self)end
    ''')
    return lua


def snapshot(lua):return lua.eval('Canon(Snapshot())')


class GeometryCases:
    def vm(self,baseline=False,mutation=None,native=False):
        lua=load(self.engine,baseline,mutation)
        if native:
            lua.execute('assert(type(DBM.RangeCheck.SetNativeGeometryEnabled)=="function");DBM.RangeCheck:SetNativeGeometryEnabled(true)')
        return lua

    def parity(self,code,trace=True):
        values=[];traces=[]
        for baseline in (True,False):
            lua=self.vm(baseline);lua.execute(code)
            values.append(snapshot(lua));traces.append(lua.eval('Canon(uiTrace)'))
        self.assertEqual(values[0],values[1])
        if trace:self.assertEqual(traces[0],traces[1])

    def test_baseline_full_file_and_core_map_pins(self):
        manifest=json.loads((FIXTURES/'geometry_baseline_manifest.json').read_text('utf-8'))
        self.assertEqual(BASELINE_COMMIT,manifest['commit'])
        self.assertEqual(PINS,manifest['sha256'])
        for filename,pin in PINS.items():self.assertEqual(pin,hashlib.sha256((FIXTURES/filename).read_bytes()).hexdigest())

    def test_full_show_registered_roster_callbacks_and_005_update(self):
        self.parity('''
            groupCount=2;SetUnit('raid1',3,4);SetUnit('raid2',20,0)
            DBM.RangeCheck:Show(10,nil,true);assert(DBM.RangeCheck:IsShown() and DBM.RangeCheck:IsRadarShown())
            local g=animations[1];assert(g.animation.duration==.05 and g.looping=='REPEAT'and g.playing)
            assert(frames[1].events.RAID_ROSTER_UPDATE and g.scripts.OnLoop)
            ClearTrace();Advance(.024);Advance(.025);assert(not g.loops)
            Advance(.001);assert(g.loops==1 and DBMRangeCheck.inRangeText.text=='1 in range')
        ''')

    def test_roster_strict_range_plus_half_boundary(self):
        self.parity('''
            groupCount=3;SetUnit('raid1',10.499,0);SetUnit('raid2',10.5,0);SetUnit('raid3',10.501,0)
            DBM.RangeCheck:Show(10,nil,true);ClearTrace();Advance(.05)
            assert(DBMRangeCheck.inRangeText.text=='1 in range'and DBMRangeCheck.lines[1].text=='raid1')
        ''')

    def test_boss_inclusive_range_interval_and_legacy_no_roster(self):
        self.parity('''
            groupCount=2;SetUnit('raid1',2,0);SetUnit('raid2',3,0)
            SetUnit('target',999,0,{player=false,min=10,max=40,name='Boss'})
            DBM.RangeCheck:SetBossRange(10,'target');ClearTrace();Advance(.05)
            assert(DBMRangeCheck.inRangeText.text=='1 in range'and DBMRangeCheck.lines[1].text=='Boss')
            assert(reads.interval==1 and DBMRangeCheck.text.text=='Boss Range (10 yd)')
            Units.target.min=10.001;Advance(.05);assert(DBMRangeCheck.inRangeText.text=='0 in range')
        ''')

    def test_eligibility_filter_self_dead_disconnected_missing_and_custom(self):
        self.parity('''
            groupCount=7;SetUnit('raid1',1,0,{guid='player'});SetUnit('raid2',2,0,{dead=true})
            SetUnit('raid3',3,0,{connected=false});SetUnit('raid4',4,0,{absent=true})
            SetUnit('raid5',5,0);SetUnit('raid6',6,0);SetUnit('raid7',30,0)
            local visited={};local filter=function(u)visited[u]=(visited[u]or 0)+1;return u~='raid5'end
            DBM.RangeCheck:Show(10,filter,true);ClearTrace();Advance(.05)
            assert(DBMRangeCheck.inRangeText.text=='1 in range'and DBMRangeCheck.lines[1].text=='raid6')
            assert(not visited.raid1 and not visited.raid2 and not visited.raid3 and not visited.raid4 and visited.raid5==1)
        ''')

    def test_five_lines_cap_keeps_total_summary_and_class_icon(self):
        self.parity('''
            groupCount=8;for i=1,8 do SetUnit('raid'..i,i,0,{class=i==1 and'WARRIOR'or'MAGE'})end
            Units.raid2.icon=3;DBM.RangeCheck:Show(10,nil,true);ClearTrace();Advance(.05)
            assert(DBMRangeCheck.inRangeText.text=='8 in range'and #DBMRangeCheck.lines==5)
            assert(DBMRangeCheck.lines[5].shown and DBMRangeCheck.lines[5].text=='raid5')
            assert(DBMRangeCheck.lines[1].textColor[1]==.75 and DBMRangeCheckRadar.dots[2].icon==3)
        ''')

    def test_summary_only_leaves_no_visible_list_lines(self):
        self.parity('''
            groupCount=3;for i=1,3 do SetUnit('raid'..i,i,0)end
            DBM.RangeCheck:Show(10,nil,true,2,false,nil,true);ClearTrace();Advance(.05)
            assert(DBMRangeCheck.inRangeText.text=='3 in range')
            for _,line in ipairs(DBMRangeCheck.lines)do assert(not line.shown)end
        ''')

    def test_normal_reverse_and_threshold_outputs(self):
        for reverse in (False,True):
            for count in (0,1,2,3):
                with self.subTest(reverse=reverse,count=count):
                    code=f"groupCount={count};for i=1,groupCount do SetUnit('raid'..i,i,0)end;Reverse={str(reverse).lower()}\n"
                    self.parity(code+'''
                        DBM.RangeCheck:Show(10,nil,true,2,Reverse);ClearTrace();Advance(.05)
                        local green=Reverse and groupCount>=2 or not Reverse and groupCount<2
                        assert(DBMRangeCheck.inRangeText.textColor[green and 2 or 1]==1)
                    ''')

    def test_radar_dot_strict_one_point_five_radius_and_heading(self):
        for facing in (0,.5,1.5707963267948966,-.5,6.283185307179586-.5):
            with self.subTest(facing=facing):
                self.parity(f"heading={facing}\n"+'''
                    groupCount=3;SetUnit('raid1',3,4);SetUnit('raid2',15,0);SetUnit('raid3',14.999,0)
                    DBM.RangeCheck:Show(10,nil,true);ClearTrace();Advance(.05)
                    local dots=DBMRangeCheckRadar.dots;assert(dots[1].shown and not dots[2].shown and dots[3].shown)
                    local scale=128/30;local angle=2*math.pi-heading
                    assert(math.abs(dots[1].point[4]-(3*math.cos(angle)+4*math.sin(angle))*scale)<1e-8)
                    assert(math.abs(dots[1].point[5]-(3*math.sin(angle)-4*math.cos(angle))*scale)<1e-8)
                ''')

    def test_roster_change_recolors_icons_and_hides_removed_dots(self):
        self.parity('''
            groupCount=3;for i=1,3 do SetUnit('raid'..i,i,0)end
            DBM.RangeCheck:Show(10,nil,true);Advance(.05);ClearTrace()
            groupCount=1;Units.raid1.class='WARRIOR';Units.raid1.icon=4
            RosterEvent('RAID_ROSTER_UPDATE');Advance(.05)
            assert(DBMRangeCheckRadar.dots[1].class=='WARRIOR'and not DBMRangeCheckRadar.dots[2].shown)
            assert(DBMRangeCheck.lines[1].text:find('UI%-RaidTargetingIcon_4'))
        ''')

    def test_icon_only_roster_event_keeps_strict_original_ui_trace(self):
        self.parity('''
            groupCount=2;SetUnit('raid1',3,4);SetUnit('raid2',20,0)
            DBM.RangeCheck:Show(10,nil,true);Advance(.05);ClearTrace()
            Units.raid1.icon=8;RosterEvent('RAID_TARGET_UPDATE');Advance(.05)
            assert(DBMRangeCheck.lines[1].text:find('UI%-RaidTargetingIcon_8'))
        ''')

    def test_disabled_trace_observer_retains_complete_ui_state(self):
        outputs=[]
        for recorded in (True,False):
            lua=self.vm();lua.globals().recordTrace=recorded
            lua.execute('''
                groupCount=2;SetUnit('raid1',3,4);SetUnit('raid2',20,0)
                DBM.RangeCheck:Show(10,nil,true);ClearTrace();Advance(.05)
            ''')
            self.assertEqual(recorded,lua.eval('#uiTrace>0'))
            outputs.append(snapshot(lua))
        self.assertEqual(outputs[0],outputs[1])

    def test_sound_single_multiple_dedup_and_five_second_boundary(self):
        self.parity('''
            groupCount=1;SetUnit('raid1',1,0);DBM.RangeCheck:Show(10,nil,true)
            ClearTrace();LoopAt(100);assert(#sounds==1 and sounds[1].sound=='one.ogg')
            groupCount=2;SetUnit('raid2',2,0);RosterEvent('RAID_ROSTER_UPDATE')
            LoopAt(104.999);assert(#sounds==1);LoopAt(105);assert(#sounds==2 and sounds[2].sound=='many.ogg')
            combat=false;LoopAt(111);assert(#sounds==2)
        ''')

    def test_text_radar_modes_and_restricted_map_force_text(self):
        for mode in ('text','radar','both'):
            for restricted in (False,True):
                with self.subTest(mode=mode,restricted=restricted):
                    self.parity(f"DBM.Options.RangeFrameFrames='{mode}';Restricted={str(restricted).lower()};mapLevel=Restricted and 99 or 1\n"+'''
                        groupCount=1;SetUnit('raid1',1,0,{min=8,max=15})
                        DBM.RangeCheck:Show(10,nil,true);ClearTrace();Advance(.05)
                        assert(DBMRangeCheck.shown==(Restricted or DBM.Options.RangeFrameFrames~='radar'))
                        assert(DBMRangeCheckRadar.shown==(not Restricted and DBM.Options.RangeFrameFrames~='text'))
                        if Restricted then assert(reads.interval==1 and DBMRangeCheck.inRangeText.text=='1 in range')end
                    ''')

    def test_hide_time_strict_boundary_stop_and_restore(self):
        self.parity('''
            groupCount=2;SetUnit('raid1',1,0);SetUnit('raid2',20,0)
            DBM.RangeCheck:Show(10,nil,true,nil,false,1);ClearTrace()
            LoopAt(101);assert(DBM.RangeCheck:IsShown())
            LoopAt(101.001);assert(DBM.RangeCheck:IsShown()) -- user force-show restore retains the frame
            DBM.RangeCheck:Hide(true);assert(not DBM.RangeCheck:IsShown()and not animations[1].playing)
            assert(next(frames[1].events)==nil)
        ''')

    def test_show_option_guards_and_hide_without_restore(self):
        self.parity('''
            DBM.Options.DontShowRangeFrame=true;DBM.RangeCheck:Show(10);assert(not DBM.RangeCheck:IsShown())
            DBM.Options.DontShowRangeFrame=false;groupCount=2;SetUnit('raid1',1,0);SetUnit('raid2',2,0)
            DBM.RangeCheck:Show(10,nil,false,nil,nil,1);ClearTrace();LoopAt(101.001)
            assert(not DBM.RangeCheck:IsShown()and not animations[1].playing)
        ''')

    def test_public_distance_overloads_and_getdistanceall_baseline_contract(self):
        self.parity('''
            groupCount=2;SetUnit('raid1',3,4);SetUnit('raid2',6,8)
            assert(DBM.RangeCheck:GetDistance('raid1')==5)
            assert(DBM.RangeCheck:GetDistance('raid1','raid2')==5)
            assert(DBM.RangeCheck:GetDistance('raid1',Units.player.x,Units.player.y)==5)
            assert(DBM.RangeCheck:GetDistanceAll(10)==true) -- original comparison: checkrange < range+.5
            forcedRestrictions=true;local r=pack(DBM.RangeCheck:GetDistance('raid1'));assert(r.n==2 and r[1]==3 and r[2]==4)
            assert(DBM.RangeCheck:GetDistance('raid1','raid2')==1000)
        ''')

    def test_party_unit_mapping_and_player_dead_circle(self):
        self.parity('''
            raid=false;groupCount=2;SetUnit('party1',3,4);SetUnit('party2',20,0)
            DBM.RangeCheck:Show(10,nil,true);ClearTrace();Advance(.05)
            assert(DBMRangeCheck.lines[1].text=='party1')
            Units.player.dead=true;Advance(.05);local c=DBMRangeCheckRadar.circle.color
            assert(c[1]==1 and c[2]==1 and c[3]==1)
        ''')

    def test_native_full_update_output_and_fallback_profiles(self):
        code='''
            groupCount=4;Units.player.map=0
            SetUnit('raid1',3,4,{map=0});SetUnit('raid2',-6,1,{map=0});SetUnit('raid3',14,0,{map=0});SetUnit('raid4',30,0,{map=0})
            -- Fault fixtures deliberately disagree with the legacy map vector;
            -- accepting bad native data cannot accidentally pass output parity.
            if Mode and Mode~='valid'and Mode~='absent'then
                for i=1,4 do Units['raid'..i].worldX=999+i;Units['raid'..i].worldY=999 end
            end
            heading=.7;DBM.RangeCheck:Show(10,nil,true,2);ClearTrace();Advance(.05)
            assert(DBMRangeCheck.inRangeText.text=='2 in range')
        '''
        reference=self.vm(True);reference.execute(code);expected=snapshot(reference)
        for profile in ('absent','valid','throw','unit-throw','partial','bad-map','map-mismatch','retarget','moving-origin','provider-change'):
            with self.subTest(profile=profile):
                lua=self.vm(native=profile!='absent');lua.globals().Mode=profile
                # Install after loading; capabilities are resolved at each update.
                lua.execute('InstallPosition(Mode)');lua.execute(code)
                self.assertEqual(expected,snapshot(lua))
                if profile=='valid':self.assertEqual(9,lua.eval('reads.position'))

    def test_native_world_vector_is_consumed_and_remains_2d(self):
        lua=self.vm(native=True);lua.execute('''
            groupCount=1;Units.player.map=0;SetUnit('raid1',30,0,{map=0,worldX=3,worldY=4,z=100})
            InstallPosition('valid');DBM.RangeCheck:Show(10,nil,true);ClearTrace();Advance(.05)
            assert(reads.position==3 and DBMRangeCheck.inRangeText.text=='1 in range')
            local dot=DBMRangeCheckRadar.dots[1];assert(dot.shown and math.abs(dot.point[4]-3*128/30)<1e-8 and math.abs(dot.point[5]+4*128/30)<1e-8)
        ''')

    def test_native_update_workcounts_and_no_eligible_lazy_context(self):
        for count in (10,25,40):
            with self.subTest(eligible=count):
                lua=self.vm(native=True);lua.globals().N=count
                lua.execute('''
                    groupCount=N;Units.player.map=0
                    for i=1,N do SetUnit('raid'..i,i,0,{map=0})end
                    InstallPosition('valid');DBM.RangeCheck:Show(10,nil,true);ClearTrace();Advance(.05)
                    assert(reads.position==1+2*N and reads.mapPosition==1+N)
                    assert(reads.mapInfo==1 and reads.floor==1 and reads.terrain==1)
                ''')
        lua=self.vm(native=True);lua.execute('''
            groupCount=2;SetUnit('raid1',1,0,{dead=true});SetUnit('raid2',2,0,{guid='player'})
            InstallPosition('valid');DBM.RangeCheck:Show(10,nil,true);ClearTrace();Advance(.05)
            assert(not reads.position and not reads.mapInfo and not reads.mapPosition)
        ''')

    def test_filter_refreshes_context_and_preserves_filter_side_effects(self):
        lua=self.vm(native=True);lua.execute('''
            groupCount=3;Units.player.map=0;for i=1,3 do SetUnit('raid'..i,i,0,{map=0})end
            InstallPosition('valid');local n=0
            local filter=function(u)n=n+1;return true end
            DBM.RangeCheck:Show(10,filter,true);ClearTrace();Advance(.05)
            assert(n==3 and reads.position==9 and reads.mapInfo==3 and reads.floor==3 and reads.terrain==3 and reads.mapPosition==6)
        ''')

    def test_public_and_boss_paths_do_not_consume_native_geometry(self):
        lua=self.vm(native=True);lua.execute('''
            groupCount=2;SetUnit('raid1',3,4);SetUnit('raid2',6,8);SetUnit('target',99,0,{player=false,min=10,max=40})
            InstallPosition('valid');ClearTrace()
            assert(DBM.RangeCheck:GetDistance('raid1')==5 and DBM.RangeCheck:GetDistance('raid1','raid2')==5)
            assert(DBM.RangeCheck:GetDistance('raid1',Units.player.x,Units.player.y)==5 and not reads.position)
            forcedRestrictions=true;local r=pack(DBM.RangeCheck:GetDistance('raid1'));assert(r.n==2 and r[1]==3 and r[2]==4)
            assert(DBM.RangeCheck:GetDistance('raid1','raid2')==1000 and not reads.position)
            DBM.RangeCheck:SetBossRange(10,'target');ClearTrace();Advance(.05);assert(reads.interval==1 and not reads.position)
        ''')

    def test_existing_summary_name_binding_cache_counterexample(self):
        setup='''
            groupCount=1;SetUnit('raid1',3,4);DBM.RangeCheck:Show(10,nil,true);Advance(.05)
            Units.raid1.name='Replacement';Units.raid1.guid='new-guid';RosterEvent('RAID_ROSTER_UPDATE');Advance(.05)
        '''
        original=self.vm(True);original.execute(setup)
        self.assertIn('raid1',original.eval('DBMRangeCheckRadar.inRangeText.text'))
        for profile in ('absent','valid'):
            candidate=self.vm(native=profile=='valid');candidate.globals().Mode=profile;candidate.execute('InstallPosition(Mode)');candidate.execute(setup)
            self.assertIn('Replacement',candidate.eval('DBMRangeCheckRadar.inRangeText.text'))
            if profile=='valid':self.assertEqual(6,candidate.eval('reads.position'))

    def test_existing_threshold_and_hidden_summary_after_reshow_counterexample(self):
        setup='''
            groupCount=1;SetUnit('raid1',3,4);DBM.RangeCheck:Show(10,nil,true,2);Advance(.05)
            assert(not DBMRangeCheckRadar.inRangeText.shown)
            DBM.RangeCheck:Hide(true);DBM.RangeCheck:Show(10,nil,true,1)
            if Mode=='valid'then DBM.RangeCheck:SetNativeGeometryEnabled(true)end
            Advance(.05)
        '''
        original=self.vm(True);original.execute(setup)
        self.assertFalse(original.eval('DBMRangeCheckRadar.inRangeText.shown'))
        for profile in ('absent','valid'):
            candidate=self.vm(native=profile=='valid');candidate.globals().Mode=profile;candidate.execute('InstallPosition(Mode)');candidate.execute(setup)
            self.assertTrue(candidate.eval('DBMRangeCheckRadar.inRangeText.shown'))
            candidate.execute('assert(DBMRangeCheckRadar.circle.color[1]==1 and DBMRangeCheckRadar.circle.color[2]==0)')
            # Reverse transition must also recolor with unchanged count/distance.
            candidate.execute('DBM.RangeCheck:Show(10,nil,true,2);Advance(.05);assert(DBMRangeCheckRadar.circle.color[1]==0 and DBMRangeCheckRadar.circle.color[2]==1)')

    def test_unknown_map_original_error_and_safe_interval_output(self):
        code='''
            groupCount=1;SetUnit('raid1',2,0,{min=8,max=15});mapName='UnknownMap'
            DBM.RangeCheck:Show(10,nil,true);ClearTrace();Advance(.05)
        '''
        with self.assertRaises(Exception):self.vm(True).execute(code)
        for profile in ('absent','valid'):
            lua=self.vm(native=profile=='valid');lua.globals().Mode=profile;lua.execute('InstallPosition(Mode)');lua.execute(code)
            lua.execute("assert(DBMRangeCheck.inRangeText.text=='1 in range'and not DBMRangeCheckRadar.dots[1].shown and reads.interval==1 and not reads.position)")

    def test_interval_unit_never_inherits_a_preceding_player_dot(self):
        code='''
            groupCount=2;SetUnit('raid1',3,4);SetUnit('raid2',2,0,{player=false,min=8,max=15})
            DBM.RangeCheck:Show(10,nil,true);ClearTrace();Advance(.05)
            assert(DBMRangeCheck.inRangeText.text=='2 in range')
        '''
        original=self.vm(True);original.execute(code)
        self.assertTrue(original.eval('DBMRangeCheckRadar.dots[2].shown'))
        candidate=self.vm();candidate.execute(code)
        self.assertFalse(candidate.eval('DBMRangeCheckRadar.dots[2].shown'))
        self.assertTrue(candidate.eval('DBMRangeCheckRadar.dots[1].shown'))

    def test_native_session_default_closed_explicit_enable_disable_and_hide(self):
        lua=self.vm();lua.execute('''
            groupCount=1;Units.player.map=0;SetUnit('raid1',30,0,{map=0,worldX=3,worldY=4})
            InstallPosition('valid');DBM.RangeCheck:Show(10,nil,true);ClearTrace();Advance(.05)
            assert(not reads.position and DBMRangeCheck.inRangeText.text=='0 in range')
            DBM.RangeCheck:SetNativeGeometryEnabled(true);Advance(.05)
            assert(reads.position==3 and DBMRangeCheck.inRangeText.text=='1 in range')
            DBM.RangeCheck:SetNativeGeometryEnabled(false);Advance(.05)
            assert(reads.position==3 and DBMRangeCheck.inRangeText.text=='0 in range')
            DBM.RangeCheck:SetNativeGeometryEnabled(true);DBM.RangeCheck:Hide(true)
            DBM.RangeCheck:Show(10,nil,true);Advance(.05)
            assert(reads.position==3 and DBMRangeCheck.inRangeText.text=='0 in range')
        ''')

    def test_actual_geometry_probe_start_default_flags_and_alternating_updates(self):
        lua=self.vm();lua.execute('''
            assert(private.RangeGeometryProbe and not private.RangeGeometryProbe.active)
            local ok=DBM.RangeCheck:StartGeometryTest();assert(not ok and profileCalls==0)
            groupCount=1;Units.player.map=0;SetUnit('raid1',3,4,{map=0});InstallPosition('valid')
            DBM.RangeCheck:Show(10,nil,true);Advance(.05);assert(profileCalls==0 and not reads.position)
            DBM.RangeCheck:SetNativeGeometryEnabled(true)
            ok=DBM.RangeCheck:StartGeometryTest();assert(ok and not DBM.RangeCheck:IsNativeGeometryEnabled())
            ClearTrace();Advance(.05);assert(not reads.position) -- first full frame is legacy
            Advance(.05);assert(reads.position==3)
            Advance(.05);Advance(.05);assert(reads.position==6)
            local report=private.RangeGeometryProbe:Stop('manual')
            assert(report.updates==4 and report.legacy.samples==2 and report.native.samples==2)
            assert(report.legacy.eligibleUnits==2 and report.native.eligibleUnits==2 and report.native.acceptedUnits==2)
            assert(not private.RangeGeometryProbe.active and not DBM.RangeCheck:IsNativeGeometryEnabled())
            local calls=profileCalls;Advance(.05);assert(profileCalls==calls and reads.position==6)
        ''')

    def test_actual_geometry_probe_hide_restore_and_forced_hide_cleanup(self):
        for force in (False,True):
            lua=self.vm();lua.globals().Force=force;lua.execute('''
                groupCount=1;SetUnit('raid1',3,4);DBM.RangeCheck:Show(10,nil,true)
                DBM.RangeCheck:SetNativeGeometryEnabled(true);assert(DBM.RangeCheck:StartGeometryTest())
                Advance(.05);DBM.RangeCheck:Hide(Force)
                assert(not private.RangeGeometryProbe.active and not DBM.RangeCheck:IsNativeGeometryEnabled())
                assert(DBM.RangeCheck:IsShown()==(not Force))
                local report=private.RangeGeometryProbe:Stop('late');assert(report.reason=='hidden'and report.updates==1)
                local before=profileCalls
                if not Force then Advance(.05)end
                assert(profileCalls==before)
            ''')

    def test_actual_geometry_probe_original_error_identity_and_recovery(self):
        lua=self.vm();lua.execute('''
            groupCount=1;SetUnit('raid1',3,4);local original={failure='filter-original'};local bad=true
            local filter=function()if bad then error(original)end;return true end
            DBM.RangeCheck:Show(10,filter,true)
            local ok,err=pcall(Advance,.05);assert(not ok and rawequal(err,original)and profileCalls==0)
            assert(DBM.RangeCheck:StartGeometryTest())
            ok,err=pcall(Advance,.05);assert(not ok and rawequal(err,original))
            assert(not private.RangeGeometryProbe.active)
            local report=private.RangeGeometryProbe:Stop('late');assert(report.reason=='update_error')
            bad=false;local calls=profileCalls;Advance(.05)
            assert(profileCalls==calls and DBMRangeCheck.inRangeText.text=='1 in range')
        ''')

    def test_baseline_counterexample_mutations_are_observed_by_ui(self):
        probes={
            'roster-boundary':"groupCount=1;SetUnit('raid1',10.5,0);DBM.RangeCheck:Show(10,nil,true);Advance(.05);assert(DBMRangeCheck.inRangeText.text=='0 in range')",
            'boss-boundary':"SetUnit('target',999,0,{player=false,min=10,max=15});DBM.RangeCheck:SetBossRange(10,'target');Advance(.05);assert(DBMRangeCheck.inRangeText.text=='1 in range')",
            'line-limit':"groupCount=5;for i=1,5 do SetUnit('raid'..i,i,0)end;DBM.RangeCheck:Show(10,nil,true);Advance(.05);assert(DBMRangeCheck.lines[5].shown)",
            'reverse':"groupCount=1;SetUnit('raid1',2,0);DBM.RangeCheck:Show(10,nil,true,2,true);Advance(.05);assert(DBMRangeCheck.inRangeText.textColor[1]==1)",
            'facing':"heading=math.pi/2;groupCount=1;SetUnit('raid1',3,4);DBM.RangeCheck:Show(10,nil,true);Advance(.05);assert(math.abs(DBMRangeCheckRadar.dots[1].point[4]+4*128/30)<1e-8)",
            'sound-cadence':"groupCount=1;SetUnit('raid1',2,0);DBM.RangeCheck:Show(10,nil,true);LoopAt(100);LoopAt(100.1);assert(#sounds==1)",
            'cadence':"groupCount=1;SetUnit('raid1',2,0);DBM.RangeCheck:Show(10,nil,true);Advance(.05);assert(animations[1].loops==1)",
            'dead-filter':"groupCount=1;SetUnit('raid1',2,0,{dead=true});DBM.RangeCheck:Show(10,nil,true);Advance(.05);assert(DBMRangeCheck.inRangeText.text=='0 in range')",
        }
        for name,probe in probes.items():
            with self.subTest(mutation=name):
                self.vm(True).execute(probe)
                with self.assertRaises(Exception):self.vm(True,name).execute(probe)


class Lua51Geometry(GeometryCases,unittest.TestCase):engine='lua51'
class LuaJITGeometry(GeometryCases,unittest.TestCase):engine='luajit21'


if __name__=='__main__':unittest.main()
