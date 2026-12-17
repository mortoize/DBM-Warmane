"""Actual bounded passive-probe module; deterministic clocks, not a C/FPS benchmark."""
import argparse,os,sys,unittest
from pathlib import Path
from lupa.lua51 import LuaRuntime as Lua51
from lupa.luajit21 import LuaRuntime as LuaJIT

ROOT=Path(os.environ.get('DBM_TEST_ROOT',Path(__file__).resolve().parents[1]))
HOST=r'''
private={};now=100;ms=1000;timeCalls=0;profileCalls=0;callbackCalls=0
function GetTime()timeCalls=timeCalls+1;if timeError then error('time')end;return now end
function debugprofilestop()profileCalls=profileCalls+1;if profileError then error('profile')end;return ms end
function CreateFrame()error('must not create frame')end
function SendAddonMessage()error('must not send')end
C_Timer=setmetatable({},{__index=function()error('must not schedule')end})
function callback(r)callbackCalls=callbackCalls+1;callbackReport=r end
function finite(v)return type(v)=='number'and v==v and v>-math.huge and v<math.huge end
function noSamples(r)
 assert(r.rawSamples==nil and r.samples==nil and r.coordinates==nil and r.names==nil)
 for _,p in ipairs({r.legacy,r.native})do
  for _,v in pairs(p)do assert(type(v)=='number'and finite(v))end
 end
end
'''
TAIL=r'''
P=private.RangeGeometryProbe
function tick(cost,eligible,accepted)
 local mode,start,token=P:Before();if not mode then return nil end
 ms=ms+cost;now=now+.05
 return mode,P:After(mode,start,eligible,mode=='native'and accepted or 0,token)
end
function privateState()
 for i=1,30 do local name,value=debug.getupvalue(P.Before,i);if name=='state'then return value end end
 error('state upvalue missing')
end
'''

class ProbeCases:
    def vm(self,mutation=None):
        source=(ROOT/'DBM-Core/modules/RangeGeometryProbe.lua').read_text('utf-8-sig')
        replacements={
            'no-cap':('if s.updates >= 600 then','if s.updates >= 601 then'),
            'no-alternate':('s.nextMode = mode == "legacy" and "native" or "legacy"','s.nextMode = "legacy"'),
            'clock-swap':('rawget(globals, "GetTime") ~= s.time','false'),
            'foreign-token':('not rawequal(token, s.pendingToken)','false'),
            'native-count':('s.accepted = s.accepted + nativeAcceptedUnits','s.accepted = s.accepted + eligibleUnits'),
            'raw-samples':('local callback = s.callback','report.rawSamples = s.legacy\n\tlocal callback = s.callback'),
            'late-cleanup':('state, Probe.active = nil, false','-- intentionally late cleanup'),
        }
        if mutation:
            old,new=replacements[mutation];self.assertIn(old,source);source=source.replace(old,new)
            if mutation=='late-cleanup':source=source.replace('if callback then pcall(callback, copy(report)) end','if callback then pcall(callback, copy(report)) end\n\tstate, Probe.active = nil, false')
        lua=self.engine(unpack_returned_tuples=True);lua.execute(HOST)
        lua.execute(source,'DBM-Core',lua.globals().private);lua.execute(TAIL)
        return lua

    def test_idle_has_no_clock_or_runtime_side_effects(self):
        self.vm().execute("assert(P.active==false and P.lastReport==nil);assert(P:Before()==nil and P:After('native',0,1,1,{})==nil and P:Stop('late')==nil);assert(timeCalls==0 and profileCalls==0)")

    def test_start_validates_once_and_refuses_active_restart(self):
        self.vm().execute("assert(P:Start(callback));assert(P.active and timeCalls==1 and profileCalls==1);local ok,why=P:Start(callback);assert(not ok and why=='already-active'and timeCalls==1);P:Stop('stopped');assert(not P.active and callbackCalls==1)")

    def test_missing_and_invalid_start_inputs_are_rejected(self):
        for change in ['GetTime=nil','debugprofilestop=false','GetTime={}']:
            with self.subTest(change=change):self.vm().execute(change+";local ok,why=P:Start(callback);assert(not ok and why=='unavailable'and not P.active and callbackCalls==0)")
        self.vm().execute("local ok,why=P:Start({});assert(not ok and why=='invalid-callback'and timeCalls==0 and profileCalls==0)")

    def test_start_clock_faults_and_nonfinite_results_are_protected(self):
        for change in ['timeError=true','profileError=true','now=0/0','now=math.huge','now=-math.huge',"now='bad'",'now=nil','ms=0/0','ms=math.huge','ms=nil','ms=false']:
            with self.subTest(change=change):self.vm().execute(change+";local ok,why=P:Start(callback);assert(not ok and why=='invalid-clock'and not P.active and callbackCalls==0 and P.lastReport==nil)")

    def test_alternation_counts_empty_and_input_variation(self):
        self.vm().execute("assert(P:Start(callback));assert(tick(2,2,0)=='legacy');assert(tick(4,3,2)=='native');assert(tick(1,0,0)=='legacy');assert(tick(6,1,0)=='native');local r=P:Stop('stopped');assert(r.valid and r.updates==4 and r.emptyUpdates==1);assert(r.legacy.samples==2 and r.legacy.eligibleUnits==2 and r.legacy.minEligibleUnits==0 and r.legacy.maxEligibleUnits==2);assert(r.native.samples==2 and r.native.eligibleUnits==4 and r.native.acceptedUnits==2 and r.native.unknownUnits==2 and r.native.fallbackUpdates==2 and r.native.minEligibleUnits==1 and r.native.maxEligibleUnits==3);assert(r.legacy.p50==1 and r.legacy.p95==2 and r.native.p50==4 and r.native.max==6);noSamples(r)")

    def test_quantiles_are_sorted_nearest_rank_on_owned_copy(self):
        self.vm().execute("assert(P:Start());for i=20,1,-1 do tick(i,1,0);tick(i*2,2,1)end;local raw=privateState().legacy;assert(raw[1]==20 and raw[20]==1);local r=P:Stop('stopped');assert(r.legacy.samples==20 and r.legacy.p50==10 and r.legacy.p95==19 and r.legacy.max==20);assert(r.native.p50==20 and r.native.p95==38 and r.native.max==40);assert(raw[1]==20 and raw[20]==1)")

    def test_six_hundred_updates_complete_and_release_state(self):
        self.vm().execute("assert(P:Start(callback));for i=1,600 do tick(1,2,2)end;assert(not P.active and callbackCalls==1);local r=P.lastReport;assert(r.reason=='complete'and r.valid and r.updates==600 and r.legacy.samples==300 and r.native.samples==300 and r.native.acceptedUnits==600);local t,p=timeCalls,profileCalls;assert(P:Before()==nil);P:After('native',0,2,2,{});P:Stop('late');assert(timeCalls==t and profileCalls==p and callbackCalls==1 and privateState()==nil)")

    def test_timeout_before_returns_nil_for_default_legacy_update(self):
        self.vm().execute("assert(P:Start(callback));now=160;local mode=P:Before();assert(mode==nil and not P.active and callbackCalls==1);assert(P.lastReport.reason=='timeout'and P.lastReport.valid and P.lastReport.updates==0 and P.lastReport.elapsedSeconds==60)")

    def test_timeout_during_update_omits_incomplete_sample(self):
        self.vm().execute("assert(P:Start(callback));local m,s,t=P:Before();now=161;ms=ms+1;local r=P:After(m,s,1,0,t);assert(r.reason=='timeout'and r.valid and r.updates==0 and r.legacy.samples==0 and not P.active)")

    def test_zero_native_and_empty_samples_are_never_acceptance(self):
        self.vm().execute("assert(P:Start());tick(0,0,0);tick(0,0,0);local r=P:Stop('stopped');assert(r.valid and r.emptyUpdates==2 and r.native.acceptedUnits==0 and r.native.eligibleUnits==0 and r.native.p50==0 and r.native.minEligibleUnits==0 and r.native.maxEligibleUnits==0);assert(r.pass==nil and r.enableNative==nil)")
        self.vm().execute("assert(P:Start());local r=P:Stop('hidden');assert(r.legacy.samples==0 and r.native.samples==0 and r.native.p50==nil and r.native.p95==nil and r.native.max==nil and r.native.minEligibleUnits==nil)")

    def test_stop_is_idempotent_and_reports_are_isolated(self):
        self.vm().execute("assert(P:Start(callback));tick(1,2,0);local r=P:Stop('hidden');assert(callbackCalls==1 and not P.active);callbackReport.legacy.samples=999;r.legacy.samples=888;P.lastReport.legacy.samples=777;GetTime=function()error('stopped')end;debugprofilestop=GetTime;local again=P:Stop('late');assert(again.reason=='hidden'and again.legacy.samples==1 and callbackCalls==1)")

    def test_callback_fault_is_protected_after_cleanup(self):
        self.vm().execute("local seen;assert(P:Start(function(r)callbackCalls=callbackCalls+1;seen=not P.active and privateState()==nil;error('callback failure')end));tick(1,1,0);local r=P:Stop('stopped');assert(seen and callbackCalls==1 and r.updates==1 and P.lastReport.updates==1)")

    def test_reentrant_start_and_equal_clock_stale_after_token(self):
        self.vm().execute("local newMode,newStart,newToken;assert(P:Start(function()callbackCalls=callbackCalls+1;assert(not P.active and privateState()==nil);assert(P:Start(callback));newMode,newStart,newToken=P:Before()end));local oldMode,oldStart,oldToken=P:Before();local r=P:Stop('hidden');assert(r.reason=='hidden'and P.active and oldStart==newStart and oldMode==newMode and oldToken~=newToken);local a,b=timeCalls,profileCalls;assert(P:After(oldMode,oldStart,2,0,oldToken)==nil and P.active and timeCalls==a and profileCalls==b);P:After(newMode,newStart,1,0,newToken);local next=P:Stop('stopped');assert(next.updates==1 and next.legacy.eligibleUnits==1 and callbackCalls==2)")

    def test_complete_after_callback_restart_survives_old_continuation(self):
        self.vm().execute("local restarted;assert(P:Start(function()restarted=P:Start(callback)end));for i=1,600 do tick(0,1,1)end;assert(restarted and P.active);local m,s,t=P:Before();assert(m=='legacy');P:After(m,s,1,0,t);assert(P:Stop('stopped').updates==1 and callbackCalls==1)")

    def test_stale_missing_foreign_and_metatable_tokens_are_ignored(self):
        self.vm().execute("assert(P:Start());local m,s,t=P:Before();local a,b=timeCalls,profileCalls;P:After(m,s,1,0);P:After(m,s,1,0,setmetatable({},{__eq=function()return true end}));assert(P.active and timeCalls==a and profileCalls==b);P:After(m,s,1,0,t);P:After(m,s,1,0,t);assert(P.active and P:Stop('stopped').updates==1)")

    def test_invalid_matched_mode_start_and_counts_stop_without_sample(self):
        cases=["'wrong',s,1,0",'m,s+1,1,0','m,0/0,1,0','m,s,-1,0','m,s,.5,0','m,s,true,0','m,s,nil,0','m,s,math.huge,0','m,s,1,2','m,s,1,-1','m,s,1,false','m,s,1,0/0','m,s,1,1']
        for args in cases:
            with self.subTest(args=args):self.vm().execute("assert(P:Start(callback));local m,s,t=P:Before();local r=P:After("+args+",t);assert(not P.active and not r.valid and r.reason=='invalid'and r.updates==0 and callbackCalls==1)")

    def test_unpaired_before_stops_invalid_but_no_after_is_no_clock_work(self):
        self.vm().execute("assert(P:Start(callback));P:Before();assert(P:Before()==nil and not P.active and callbackCalls==1 and not P.lastReport.valid)")

    def test_clock_swaps_before_after_and_stop_are_invalid_without_calling_new_clock(self):
        for where in ['before','after','stop']:
            with self.subTest(where=where):
                lua=self.vm();lua.globals().where=where;lua.execute("assert(P:Start(callback));local m,s,t;if where=='after'then m,s,t=P:Before()end;newCalls=0;GetTime=function()newCalls=newCalls+1;return now end;if where=='before'then P:Before()elseif where=='after'then P:After(m,s,1,0,t)else P:Stop('hidden')end;assert(not P.active and not P.lastReport.valid and P.lastReport.reason=='invalid'and newCalls==0 and callbackCalls==1)")

    def test_clock_error_backward_and_nonfinite_mid_session_stop_once(self):
        for change in ['timeError=true','profileError=true','now=99','ms=999','now=0/0','ms=math.huge','ms=nil']:
            with self.subTest(change=change):self.vm().execute("assert(P:Start(callback));local m,s,t=P:Before();"+change+";P:After(m,s,1,0,t);assert(not P.active and not P.lastReport.valid and callbackCalls==1);local a,b=timeCalls,profileCalls;P:Stop('late');P:Before();assert(timeCalls==a and profileCalls==b)")

    def test_clock_change_during_protected_read_and_reentrant_clock_stop(self):
        self.vm().execute("assert(P:Start(callback));local old=GetTime;GetTime=old;local oldProfile=debugprofilestop;debugprofilestop=oldProfile;profileError=true;P:Before();assert(P.lastReport.reason=='invalid'and callbackCalls==1)")
        self.vm().execute("local recurse=false;GetTime=function()timeCalls=timeCalls+1;if recurse then P:Stop('hidden')end;return now end;assert(P:Start(callback));recurse=true;assert(P:Before()==nil and not P.active and callbackCalls==1 and not P.lastReport.valid)")

    def test_update_error_invalid_report_and_bounded_reason(self):
        self.vm().execute("assert(P:Start(callback));P:Before();local r=P:Stop('update_error');assert(r.reason=='update_error'and not r.valid and r.updates==0 and callbackCalls==1)")
        self.vm().execute("assert(P:Start());assert(P:Stop(string.rep('private-name',10000)).reason=='stopped')")

    def test_count_overflow_and_elapsed_overflow_cannot_make_valid_report(self):
        self.vm().execute("assert(P:Start());tick(1,1e308,0);tick(1,0,0);tick(1,1e308,0);assert(not P.active and not P.lastReport.valid and finite(P.lastReport.legacy.eligibleUnits))")
        self.vm().execute("now=-1e308;assert(P:Start());now=1e308;P:Before();assert(not P.active and not P.lastReport.valid and finite(P.lastReport.elapsedSeconds))")

    def test_raw_arrays_and_captured_state_are_released(self):
        self.vm().execute("assert(P:Start(callback));tick(1,1,0);local weak=setmetatable({[privateState()]=true},{__mode='k'});P:Stop('hidden');collectgarbage('collect');assert(next(weak)==nil);noSamples(callbackReport);noSamples(P.lastReport)")

    def test_mutation_controls_kill_same_contract_probes(self):
        cases={
            'no-cap':"assert(P:Start());for i=1,600 do tick(0,1,1)end;assert(not P.active and P.lastReport.reason=='complete')",
            'no-alternate':"assert(P:Start());assert(tick(1,1,0)=='legacy');assert(tick(1,1,1)=='native')",
            'clock-swap':"assert(P:Start());GetTime=function()return now end;P:Before();assert(not P.active and not P.lastReport.valid)",
            'foreign-token':"local nm,ns,nt;assert(P:Start(function()assert(P:Start());nm,ns,nt=P:Before()end));local m,s,t=P:Before();P:Stop('hidden');P:After(m,s,2,0,t);P:After(nm,ns,1,0,nt);assert(P:Stop('stopped').legacy.eligibleUnits==1)",
            'native-count':"assert(P:Start());tick(1,1,0);tick(1,2,1);local r=P:Stop('stopped');assert(r.native.acceptedUnits==1 and r.native.unknownUnits==1)",
            'raw-samples':"assert(P:Start());tick(1,1,0);noSamples(P:Stop('stopped'))",
            'late-cleanup':"local inactive;assert(P:Start(function()inactive=not P.active and privateState()==nil end));P:Stop('stopped');assert(inactive)",
        }
        for mutation,probe in cases.items():
            with self.subTest(mutation=mutation):
                self.vm().execute(probe)
                mutated=self.vm(mutation)
                with self.assertRaises(Exception):mutated.execute(probe)


class Lua51Probe(ProbeCases,unittest.TestCase):engine=Lua51
class LuaJITProbe(ProbeCases,unittest.TestCase):engine=LuaJIT

if __name__=='__main__':
    parser=argparse.ArgumentParser(add_help=False);parser.add_argument('--root',type=Path)
    options,remaining=parser.parse_known_args()
    if options.root:ROOT=options.root.resolve()
    unittest.main(argv=[sys.argv[0]]+remaining)
