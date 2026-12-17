"""Exercise the real pinned helper and DBM facade on both Lua engines."""
from pathlib import Path
import unittest

from lupa.lua51 import LuaRuntime as Lua51
from lupa.luajit21 import LuaRuntime as LuaJIT

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'DBM-Core/Libs/LibMortoizeWrathAPI-1.0'


class FacadeCases:
    def runtime(self, native=True, library=True):
        lua = self.engine(unpack_returned_tuples=True)
        lua.execute('''
            private={}; calls=0;strmatch=string.match
            function pack(...)return {n=select('#',...),...}end
            function assertSame(a,b)
                assert(a.n==b.n)
                for i=1,a.n do assert(rawequal(a[i],b[i]),'tuple field '..i)end
            end
            function emit()return private.WrathAPI:GetCombatLogEventInfo(unpack(event,1,event.n))end
            payload={opaque=true}
            event=pack(123,'SPELL_DAMAGE','source','Caster',1297,'dest','Target',1298,
                       133,'Spell',4,100,0,4,0,0,5,false,payload,nil)
            function setNative(namespace)
                local function getter()
                    calls=calls+1
                    return event[1],event[2],false,event[3],event[4],event[5],0,
                           event[6],event[7],event[8],0,unpack(event,9,event.n)
                end
                if namespace then C_CombatLog={GetCurrentEventInfo=getter}
                else CombatLogGetCurrentEventInfo=getter end
            end
        ''')
        if library:
            lua.execute((LIB/'LibStub/LibStub.lua').read_text('utf-8-sig'))
            lua.execute((LIB/'LibMortoizeWrathAPI-1.0.lua').read_text('utf-8-sig'))
        lua.eval('function(s)return assert(loadstring(s))("DBM-Core",private)end')(
            (ROOT/'DBM-Core/WrathAPI.lua').read_text('utf-8-sig'))
        if native:
            lua.execute('setNative(false)')
        return lua

    def test_stock_path_does_not_lookup_library_or_invoke_native_getter(self):
        lua = self.runtime(native=False)
        lua.execute('''lookup=0;LibStub={GetLibrary=function()lookup=lookup+1;error('unexpected lookup')end}
            for i=1,1000 do assert(not private.WrathAPI:HasNativeCombatLog());assertSame(event,pack(emit()))end
            assert(lookup==0 and calls==0)''')

    def test_real_native_helper_and_namespace_provider(self):
        for namespace in (False, True):
            lua = self.runtime()
            lua.globals().useNamespace = namespace
            lua.execute('''CombatLogGetCurrentEventInfo=nil;setNative(useNamespace)
                assert(private.WrathAPI:HasNativeCombatLog() and calls==0)
                assertSame(event,pack(emit()));assert(calls==1)
                local lib=LibStub('LibMortoizeWrathAPI-1.0')
                local status,provider=lib:CaptureCombatLogEvent(unpack(event,1,event.n))
                assert(status=='ok' and provider=='native')''')

    def test_no_helper_preserves_supplied_tuple(self):
        lua = self.runtime(library=False)
        lua.execute('assert(not private.WrathAPI:HasNativeCombatLog());assertSame(event,pack(emit()));assert(calls==0)')

    def test_short_callback_never_replays_retained_native_data(self):
        lua = self.runtime()
        lua.execute('''for n=0,7 do
                assert(pack(private.WrathAPI:GetCombatLogEventInfo(unpack(event,1,n))).n==0)
            end;assert(calls==0)''')

    def test_native_fault_malformed_and_stale_callback_fall_back(self):
        for provider in (
            "function()calls=calls+1;error('private native failure')end",
            "function()calls=calls+1;return nil end",
            "function()calls=calls+1;return 123,'SPELL_DAMAGE',1 end",
            "function()calls=calls+1;return 123,'UNIT_DIED',false,'source','Caster',1297,0,'dest','Target',1298,0 end",
        ):
            lua = self.runtime()
            lua.execute('CombatLogGetCurrentEventInfo='+provider)
            lua.execute('assertSame(event,pack(emit()));assert(calls==1)')

    def test_helper_lookup_and_metadata_faults_do_not_escape(self):
        for setup in (
            "LibStub={GetLibrary=function()error('lookup failed')end}",
            "LibStub=setmetatable({},{__index=function()error('metadata trap')end})",
            "LibStub={GetLibrary=function()return setmetatable({},{__index=function()error('trap')end}),1 end}",
            "LibStub={GetLibrary=function()return false,1 end}",
            "LibStub={GetLibrary=function()return {GetContractVersion=function()error('contract failed')end,GetCapability=function()return 'available','native' end,GetCombatLogEventInfo=function(_,...)return ... end},1 end}",
            "LibStub={GetLibrary=function()return {GetContractVersion=function()return 2 end,GetCapability=function()return 'available','native' end,GetCombatLogEventInfo=function(_,...)return ... end},1 end}",
        ):
            lua = self.runtime()
            lua.execute(setup)
            lua.execute('assert(not private.WrathAPI:HasNativeCombatLog());assertSame(event,pack(emit()));assert(calls==0)')

    def test_bad_capability_recovers_without_minor_change(self):
        lua = self.runtime()
        lua.execute('''local lib=LibStub('LibMortoizeWrathAPI-1.0');local original=lib.GetCapability
            lib.GetCapability=function()error('partial provider')end
            assert(not private.WrathAPI:HasNativeCombatLog());assertSame(event,pack(emit()));assert(calls==0)
            lib.GetCapability=original
            assert(private.WrathAPI:HasNativeCombatLog());assertSame(event,pack(emit()));assert(calls==1)''')

    def test_wrong_arity_same_arity_tamper_and_throwing_helper_are_rejected(self):
        for method in (
            "function()error('helper failure')end",
            "function()return 'wrong count' end",
            "function(_,...)return 999,select(2,...)end",
            "function(_,...)local r=pack(...);r[9]=999;return unpack(r,1,r.n)end",
        ):
            lua = self.runtime()
            lua.execute("LibStub('LibMortoizeWrathAPI-1.0').GetCombatLogEventInfo="+method)
            lua.execute('assertSame(event,pack(emit()))')

    def test_late_install_removal_and_same_minor_method_repair(self):
        lua = self.runtime(native=False, library=False)
        lua.execute('assertSame(event,pack(emit()));setNative(false);assert(not private.WrathAPI:HasNativeCombatLog())')
        lua.execute((LIB/'LibStub/LibStub.lua').read_text('utf-8-sig'))
        lua.execute((LIB/'LibMortoizeWrathAPI-1.0.lua').read_text('utf-8-sig'))
        lua.execute('''assert(private.WrathAPI:HasNativeCombatLog());assertSame(event,pack(emit()))
            local lib=LibStub('LibMortoizeWrathAPI-1.0');local method=lib.GetCombatLogEventInfo
            lib.GetCombatLogEventInfo=nil;assert(not private.WrathAPI:HasNativeCombatLog());assertSame(event,pack(emit()))
            lib.GetCombatLogEventInfo=method;assert(private.WrathAPI:HasNativeCombatLog())
            CombatLogGetCurrentEventInfo=nil;assert(not private.WrathAPI:HasNativeCombatLog());assertSame(event,pack(emit()))''')

    def test_negative_contract_result_is_not_cached(self):
        lua = self.runtime()
        lua.execute('''local lib=LibStub('LibMortoizeWrathAPI-1.0');local ready=false
            lib.GetContractVersion=function()return ready and 1 or 2 end
            assert(not private.WrathAPI:HasNativeCombatLog());ready=true
            assert(private.WrathAPI:HasNativeCombatLog());assertSame(event,pack(emit()))''')

    def test_independent_equal_timestamp_callbacks_are_not_cached(self):
        lua = self.runtime()
        lua.execute('''assertSame(event,pack(emit()));event[9]=134
            assertSame(event,pack(emit()));assert(calls==2)''')

    def test_raw_arity_reaches_real_helper_before_any_fixed_signature(self):
        lua = self.runtime()
        lua.execute('''local lib=LibStub('LibMortoizeWrathAPI-1.0');local original=lib.GetCombatLogEventInfo
            lib.GetCombatLogEventInfo=function(self,...)
                supplied=select('#',...);return original(self,...)
            end
            for _,n in ipairs({8,11,18,20})do
                event.n=n;assertSame(event,pack(emit()));assert(supplied==n)
                local status,provider=lib:CaptureCombatLogEvent(unpack(event,1,event.n))
                assert(status=='ok' and provider=='native')
            end''')

    def test_library_identity_does_not_invoke_foreign_equality(self):
        lua = self.runtime()
        lua.execute('''local a=LibStub('LibMortoizeWrathAPI-1.0')
            local mt={__eq=function()error('foreign equality trap')end}
            setmetatable(a,mt);assert(private.WrathAPI:HasNativeCombatLog())
            local b=setmetatable({},mt);for k,v in pairs(a)do b[k]=v end
            LibStub={GetLibrary=function()return b,2 end}
            assert(private.WrathAPI:HasNativeCombatLog());assertSame(event,pack(emit()))''')

    def test_future_compatible_minor_and_function_style_lookup(self):
        lua = self.runtime()
        lua.execute('''local lib=LibStub('LibMortoizeWrathAPI-1.0')
            local lookupMinor=2
            LibStub=function(major,silent)assert(major=='LibMortoizeWrathAPI-1.0' and silent);return lib,lookupMinor end
            lib.GetContractVersion=function()return 1,lookupMinor end
            lib.GetCapability=function()return 'available','native',lookupMinor end
            assert(private.WrathAPI:HasNativeCombatLog());assertSame(event,pack(emit()))
            lookupMinor=3;assert(private.WrathAPI:HasNativeCombatLog());assertSame(event,pack(emit()))''')


class Lua51FacadeTests(FacadeCases, unittest.TestCase):
    engine = Lua51


class LuaJITFacadeTests(FacadeCases, unittest.TestCase):
    engine = LuaJIT


if __name__ == '__main__':
    unittest.main()
