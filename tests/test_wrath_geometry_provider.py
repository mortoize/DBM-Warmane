"""Actual request-scoped world2D provider, with modeled engine getters only."""
import argparse
import os
from pathlib import Path
import sys
import unittest

parser = argparse.ArgumentParser(add_help=False)
parser.add_argument('--root')
options, remaining = parser.parse_known_args()
if options.root:
    os.environ['DBM_TEST_ROOT'] = options.root
sys.argv = [sys.argv[0], *remaining]

from lupa.lua51 import LuaRuntime as Lua51
from lupa.luajit21 import LuaRuntime as LuaJIT

ROOT = Path(os.environ.get('DBM_TEST_ROOT', Path(__file__).resolve().parents[1]))
SOURCE = (ROOT / 'DBM-Core/modules/RangeGeometry.lua').read_text('utf-8-sig')

HOST = r'''
Private={};calls={};faults={};hooks={}
function Hit(name,unit)
 calls[name]=(calls[name]or 0)+1
 local key=name..':'..tostring(unit);calls[key]=(calls[key]or 0)+1
 if hooks[name]then hooks[name](unit)end
 if faults[name]then error('modeled getter fault: '..name)end
end
function P(x,y,z,map,n)return{[1]=x,[2]=y,[3]=z,[4]=map,n=n or 4}end
positions={player=P(100,200,30,0),raid1=P(103,204,50,0),raid2=P(106,208,30,0)}
guids={player='Player-A',raid1='Player-B',raid2='Player-C'}
exists={player=true,raid1=true,raid2=true}
visible={player=true,raid1=true,raid2=true}
vehicles={player=false,raid1=false,raid2=false};taxis={player=false,raid1=false,raid2=false}
transports={player=false,raid1=false,raid2=false}
function UnitPosition(unit)Hit('UnitPosition',unit);local p=positions[unit];if p then return unpack(p,1,p.n)end end
function UnitGUID(unit)Hit('UnitGUID',unit);return guids[unit]end
function UnitExists(unit)Hit('UnitExists',unit);return exists[unit]end
function UnitIsVisible(unit)Hit('UnitIsVisible',unit);return visible[unit]end
function UnitInVehicle(unit)Hit('UnitInVehicle',unit);return vehicles[unit]end
function UnitOnTaxi(unit)Hit('UnitOnTaxi',unit);return taxis[unit]end
function AddTransport()
 UnitOnTransport=function(unit)Hit('UnitOnTransport',unit);return transports[unit]end
end
function Pack(...)return{n=select('#',...),...}end
function Vector(c,unit)return Private.RangeGeometry:GetVector(c,unit or 'raid1')end
function Begin()return Private.RangeGeometry:Begin()end
function CreateFrame()error('provider allocated a frame')end
C_Timer=setmetatable({},{__index=function()error('provider requested a timer')end})
function hooksecurefunc()error('provider installed a global hook')end
function SetMapToCurrentZone()error('provider changed map selection')end
function SetMapZoom()error('provider changed map zoom')end
'''


class GeometryCases:
    def vm(self):
        lua = self.engine(unpack_returned_tuples=True)
        lua.execute(HOST)
        load = lua.eval('function(code)return assert(loadstring(code))("DBM-Core",Private)end')
        load(SOURCE)
        return lua

    def check(self, code):
        lua = self.vm()
        lua.execute(code)
        return lua

    def test_exact_four_result_schema_and_three_result_vector(self):
        self.check("local c=Begin();assert(type(c)=='table');local v=Pack(Vector(c));assert(v.n==3 and v[1]==5 and v[2]==-4 and v[3]==-3)")

    def test_zero_map_and_zero_player_world_coordinates_are_valid(self):
        self.check('positions.player=P(0,0,0,0);positions.raid1=P(3,4,0,0);local c=Begin();assert(c);assert(Vector(c)==5)')

    def test_zero_target_world_coordinates_are_not_missing(self):
        self.check('positions.player=P(3,4,5,0);positions.raid1=P(0,0,0,0);local c=Begin();local d,x,y=Vector(c);assert(d==5 and x==4 and y==3)')

    def test_zero_center_distance_is_valid_even_with_different_height(self):
        self.check('positions.raid1=P(100,200,900,0);local c=Begin();local d,x,y=Vector(c);assert(d==0 and x==0 and y==0)')

    def test_north_west_provider_projects_to_east_south_radar_axes(self):
        self.check('''local c=Begin();positions.raid1=P(110,200,30,0);local d,x,y=Vector(c);assert(d==10 and x==0 and y==-10)
positions.raid1=P(100,190,30,0);d,x,y=Vector(c);assert(d==10 and x==10 and y==0)
positions.raid1=P(90,200,30,0);d,x,y=Vector(c);assert(d==10 and x==0 and y==10)
positions.raid1=P(100,210,30,0);d,x,y=Vector(c);assert(d==10 and x==-10 and y==0)''')

    def test_integer_xy_and_zero_z_are_not_quantization_heuristics(self):
        self.check('positions.player=P(10,20,0,1);positions.raid1=P(13,24,0,1);local c=Begin();assert(Vector(c)==5)')

    def test_unit_position_absent_scalar_table_and_late_install(self):
        self.check('''local original=UnitPosition;for _,v in ipairs({false,0,{},'bad'})do UnitPosition=v;assert(Begin()==nil)end
UnitPosition=nil;assert(Begin()==nil);UnitPosition=original;assert(Vector(Begin())==5)''')

    def test_required_identity_facility_absent_and_partial(self):
        for field in ('UnitGUID', 'UnitExists', 'UnitIsVisible', 'UnitInVehicle', 'UnitOnTaxi'):
            for value in ('nil', 'false', '{}', '4'):
                with self.subTest(field=field, value=value):
                    self.check(f'local old={field};{field}={value};assert(Begin()==nil);{field}=old;assert(Vector(Begin())==5)')

    def test_begin_rejects_three_five_and_trailing_nil_arity(self):
        for expression in ('P(100,200,30,0,3)', 'P(100,200,30,0,5)', '{n=1,{100,200,30,0}}'):
            with self.subTest(expression=expression):
                self.check(f'positions.player={expression};assert(Begin()==nil)')

    def test_vector_rejects_three_five_and_trailing_nil_arity(self):
        for expression in ('P(103,204,50,0,3)', 'P(103,204,50,0,5)', '{n=1,{103,204,50,0}}'):
            with self.subTest(expression=expression):
                self.check(f'local c=Begin();positions.raid1={expression};assert(Vector(c)==nil);assert(Vector(c,"raid2")==10)')

    def test_begin_nil_false_string_table_coordinates_are_not_zero(self):
        for bad in ('nil', 'false', '"100"', '{}'):
            with self.subTest(bad=bad):
                self.check(f'positions.player=P({bad},200,30,0);assert(Begin()==nil)')

    def test_vector_nil_false_string_table_coordinates_use_no_stale_vector(self):
        for bad in ('nil', 'false', '"103"', '{}'):
            with self.subTest(bad=bad):
                self.check(f'local c=Begin();assert(Vector(c)==5);positions.raid1=P({bad},204,50,0);assert(Vector(c)==nil)')

    def test_all_nil_native_result_is_unavailable_not_an_exception(self):
        self.check('positions.player=P(nil,nil,nil,nil);assert(Begin()==nil);positions.player=P(100,200,30,0);local c=Begin();positions.raid1=P(nil,nil,nil,nil);assert(Vector(c)==nil)')

    def test_no_return_native_result_is_unavailable_and_recovers(self):
        self.check('positions.player=nil;assert(Begin()==nil);positions.player=P(100,200,30,0);local c=Begin();positions.raid1=nil;assert(Vector(c)==nil);positions.raid1=P(103,204,50,0);assert(Vector(c)==5)')

    def test_nonfinite_in_any_position_field_rejects_begin(self):
        for index in range(1, 5):
            for bad in ('0/0', 'math.huge', '-math.huge'):
                with self.subTest(index=index, bad=bad):
                    self.check(f'positions.player[{index}]={bad};assert(Begin()==nil)')

    def test_nonfinite_in_any_position_field_rejects_vector(self):
        for index in range(1, 5):
            for bad in ('0/0', 'math.huge', '-math.huge'):
                with self.subTest(index=index, bad=bad):
                    self.check(f'local c=Begin();positions.raid1[{index}]={bad};assert(Vector(c)==nil)')

    def test_negative_or_fractional_map_is_not_a_valid_context(self):
        for bad in ('-1', '0.5', 'false', 'nil', '"0"'):
            with self.subTest(bad=bad):
                self.check(f'positions.player[4]={bad};assert(Begin()==nil)')

    def test_map_mismatch_and_invalid_map_do_not_emit_vector(self):
        for bad in ('1', '-1', '0.5', 'false', 'nil', '"0"'):
            with self.subTest(bad=bad):
                self.check(f'local c=Begin();positions.raid1[4]={bad};assert(Vector(c)==nil)')

    def test_finite_input_subtraction_or_squared_overflow_is_unknown(self):
        self.check('positions.player=P(1e308,0,0,0);positions.raid1=P(-1e308,0,0,0);assert(Vector(Begin())==nil)')
        self.check('positions.player=P(0,0,0,0);positions.raid1=P(1e200,0,0,0);assert(Vector(Begin())==nil)')

    def test_player_absent_or_not_visible_prevents_native_sampling(self):
        for flag in ('exists', 'visible'):
            for bad in ('nil', 'false', '0', '"true"', '{}'):
                with self.subTest(flag=flag, bad=bad):
                    self.check(f'{flag}.player={bad};assert(Begin()==nil and calls.UnitPosition==nil)')

    def test_remote_roster_position_is_not_promoted_to_precise_geometry(self):
        self.check('visible.raid1=nil;positions.raid1=P(103,204,0,0);local c=Begin();assert(Vector(c)==nil and calls["UnitPosition:raid1"]==nil)')

    def test_unit_absent_or_not_visible_returns_unknown_without_position_read(self):
        for flag in ('exists', 'visible'):
            for bad in ('nil', 'false', '0', '"true"', '{}'):
                with self.subTest(flag=flag, bad=bad):
                    self.check(f'local c=Begin();{flag}.raid1={bad};assert(Vector(c)==nil and calls["UnitPosition:raid1"]==nil)')

    def test_numeric_one_presence_is_supported(self):
        self.check('exists.player=1;exists.raid1=1;visible.player=1;visible.raid1=1;assert(Vector(Begin())==5)')

    def test_missing_empty_or_wrong_guid_rejects_begin(self):
        for bad in ('nil', 'false', '""', '123', '{}'):
            with self.subTest(bad=bad):
                self.check(f'guids.player={bad};assert(Begin()==nil)')

    def test_missing_empty_or_wrong_guid_rejects_vector(self):
        for bad in ('nil', 'false', '""', '123', '{}'):
            with self.subTest(bad=bad):
                self.check(f'local c=Begin();guids.raid1={bad};assert(Vector(c)==nil)')

    def test_begin_player_rebind_during_position_read_is_rejected(self):
        self.check('hooks.UnitPosition=function(u)if u=="player"then guids.player="NewPlayer"end end;assert(Begin()==nil)')

    def test_vector_target_rebind_during_position_read_is_rejected(self):
        self.check('local c=Begin();hooks.UnitPosition=function(u)if u=="raid1"then guids.raid1="NewTarget"end end;assert(Vector(c)==nil)')

    def test_vector_player_rebind_between_begin_and_read_is_rejected(self):
        self.check('local c=Begin();guids.player="NewPlayer";assert(Vector(c)==nil);assert(Vector(Begin())==5)')

    def test_player_origin_xy_z_or_map_move_invalidates_request(self):
        for index in range(1, 5):
            with self.subTest(index=index):
                self.check(f'local c=Begin();local old=positions.player[{index}];positions.player[{index}]=old+1;assert(Vector(c)==nil);positions.player[{index}]=old;assert(Vector(c)==nil);assert(Vector(Begin())==5)')

    def test_player_origin_move_during_unit_getter_is_rejected(self):
        self.check('local c=Begin();hooks.UnitPosition=function(u)if u=="raid1"then positions.player[1]=101 end end;assert(Vector(c)==nil);hooks.UnitPosition=nil;assert(Vector(c,"raid2")==nil)')

    def test_independent_begin_does_not_reuse_invalid_context(self):
        self.check('local old=Begin();positions.player[1]=101;assert(Vector(old)==nil);local new=Begin();local d,x,y=Vector(new);assert(d==math.sqrt(20)and x==-4 and y==-2);assert(Vector(old)==nil)')

    def test_function_reference_change_rejects_old_context_and_recovers(self):
        for field in ('UnitPosition', 'UnitGUID', 'UnitExists', 'UnitIsVisible', 'UnitInVehicle', 'UnitOnTaxi'):
            with self.subTest(field=field):
                self.check(f'local c=Begin();local original={field};{field}=function(...)return original(...)end;assert(Vector(c)==nil);assert(Vector(Begin())==5)')

    def test_function_swap_inside_getter_rejects_mixed_provider(self):
        self.check('local c=Begin();local original=UnitPosition;hooks.UnitPosition=function(u)if u=="raid1"then UnitPosition=function(...)return original(...)end;hooks.UnitPosition=nil end end;assert(Vector(c)==nil);assert(Vector(Begin())==5)')

    def test_function_swap_during_begin_is_rejected(self):
        self.check('local original=UnitGUID;hooks.UnitPosition=function(u)if u=="player"then UnitGUID=function(...)return original(...)end end end;assert(Begin()==nil)')

    def test_getter_faults_during_begin_are_contained_and_recover(self):
        for field in ('UnitPosition', 'UnitGUID', 'UnitExists', 'UnitIsVisible', 'UnitInVehicle', 'UnitOnTaxi'):
            with self.subTest(field=field):
                self.check(f'faults.{field}=true;assert(Begin()==nil);faults.{field}=nil;assert(Vector(Begin())==5)')

    def test_getter_faults_during_vector_are_contained_and_recover(self):
        for field in ('UnitPosition', 'UnitGUID', 'UnitExists', 'UnitIsVisible', 'UnitInVehicle', 'UnitOnTaxi'):
            with self.subTest(field=field):
                self.check(f'local c=Begin();faults.{field}=true;assert(Vector(c)==nil);faults.{field}=nil;assert(Vector(Begin())==5)')

    def test_visibility_lost_inside_position_read_is_rejected(self):
        self.check('local c=Begin();hooks.UnitPosition=function(u)if u=="raid1"then visible.raid1=false end end;assert(Vector(c)==nil)')

    def test_player_vehicle_and_taxi_prevent_begin(self):
        for field in ('vehicles', 'taxis'):
            for yes in ('true', '1'):
                with self.subTest(field=field, yes=yes):
                    self.check(f'{field}.player={yes};assert(Begin()==nil and calls.UnitPosition==nil)')

    def test_unit_vehicle_and_taxi_prevent_vector(self):
        for field in ('vehicles', 'taxis'):
            for yes in ('true', '1'):
                with self.subTest(field=field, yes=yes):
                    self.check(f'local c=Begin();{field}.raid1={yes};assert(Vector(c)==nil and calls["UnitPosition:raid1"]==nil)')

    def test_vehicle_or_taxi_entered_during_position_read_is_rejected(self):
        self.check('local c=Begin();hooks.UnitPosition=function(u)if u=="raid1"then vehicles.raid1=true end end;assert(Vector(c)==nil)')
        self.check('hooks.UnitPosition=function(u)if u=="player"then taxis.player=true end end;assert(Begin()==nil)')

    def test_optional_transport_absent_or_false_allows_qualified_basic_path(self):
        self.check('assert(UnitOnTransport==nil and Vector(Begin())==5);AddTransport();assert(Vector(Begin())==5)')

    def test_optional_transport_marker_is_not_a_function(self):
        for value in ('false', '{}', '1'):
            with self.subTest(value=value):
                self.check(f'UnitOnTransport={value};assert(Begin()==nil)')

    def test_optional_transport_player_and_unit_truthy_blocks_geometry(self):
        self.check('AddTransport();transports.player=true;assert(Begin()==nil);transports.player=false;local c=Begin();transports.raid1=true;assert(Vector(c)==nil)')

    def test_optional_transport_late_install_removal_and_fault_recovery(self):
        self.check('local c=Begin();AddTransport();assert(Vector(c)==nil);assert(Vector(Begin())==5);local other=Begin();UnitOnTransport=nil;assert(Vector(other)==nil);assert(Vector(Begin())==5)')
        self.check('AddTransport();faults.UnitOnTransport=true;assert(Begin()==nil);faults.UnitOnTransport=nil;assert(Vector(Begin())==5)')

    def test_each_call_reads_current_unit_position_without_retained_cache(self):
        self.check('local c=Begin();assert(Vector(c)==5);positions.raid1=P(106,208,30,0);assert(Vector(c)==10 and calls["UnitPosition:raid1"]==2)')

    def test_unknown_unit_and_nil_context_are_noops(self):
        self.check('assert(Private.RangeGeometry:GetVector(nil,"raid1")==nil);assert(Private.RangeGeometry:GetVector(false,"raid1")==nil);local c=Begin();assert(Private.RangeGeometry:GetVector(c,"unknown")==nil)')

    def test_module_load_has_zero_api_queries_or_extra_resources(self):
        self.check('assert(next(calls)==nil and type(Private.RangeGeometry)=="table");assert(Vector(Begin())==5)')


class Lua51GeometryProvider(GeometryCases, unittest.TestCase):
    engine = Lua51


class LuaJITGeometryProvider(GeometryCases, unittest.TestCase):
    engine = LuaJIT


if __name__ == '__main__':
    unittest.main()
