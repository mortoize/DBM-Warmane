"""Execute real Core dispatch/registration and a real boss consumer on both VMs.

Host frames/output factories are modeled; native C cost/rendering is not tested.
DBM_TEST_ROOT / --root selects an extracted runtime ZIP without Git dependencies.
"""
import importlib
import os
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(os.environ.get('DBM_TEST_ROOT', Path(__file__).resolve().parents[1]))
if '--root' in sys.argv:
    position = sys.argv.index('--root')
    ROOT = Path(sys.argv[position + 1])
    del sys.argv[position:position + 2]

PRELUDE = r'''
Private={}; local private=Private
strmatch=string.match
function strsplit(sep,s)local t={};for x in(s..sep):gmatch('(.-)'..sep)do t[#t+1]=x end;return unpack(t)end
function table.wipe(t)for k in pairs(t)do t[k]=nil end;return t end
function checkEntry(t,x)for _,v in ipairs(t)do if v==x then return true end end;return false end
function CreateFrame()
 local f={events={},scripts={},registers={},unregisters={}}
 function f:RegisterEvent(event)self.events[event]=true;self.registers[event]=(self.registers[event]or 0)+1 end
 function f:UnregisterEvent(event)self.events[event]=nil;self.unregisters[event]=(self.unregisters[event]or 0)+1 end
 function f:SetScript(key,value)self.scripts[key]=value end
 return f
end
local mainFrame,unitMainFrame=CreateFrame(),CreateFrame()
MainFrame,UnitFrame=mainFrame,unitMainFrame
local dbmIsEnabled=true
local LastInstanceMapID,LastInstanceZoneName=1,'TestZone'
local inCombat={}
local tinsert,tremove,twipe=table.insert,table.remove,table.wipe
local function bband(a,b)local out,bit=0,1;while a>0 and b>0 do if a%2==1 and b%2==1 then out=out+bit end;a=math.floor(a/2);b=math.floor(b/2);bit=bit*2 end;return out end
COMBATLOG_OBJECT_AFFILIATION_MINE=1;COMBATLOG_OBJECT_TYPE_PLAYER=0x400;COMBATLOG_OBJECT_TYPE_NPC=0x800;COMBATLOG_OBJECT_TYPE_PET=0x1000;COMBATLOG_OBJECT_REACTION_HOSTILE=0x40
DBM={messages={}}
function DBM:Debug()end
function DBM:GetSpellInfo(id)return type(id)=='number'and'Spell'..id end
function DBM:tIndexOf(t,x)for i,v in ipairs(t)do if v==x then return i end end end
function DBM:GetCIDFromGUID(g)return tonumber((g or''):sub(7,12),16)or 0 end
function DBM:AddMsg(s)self.messages[#self.messages+1]=s end
function SetEnabled(v)dbmIsEnabled=v end
function SetZone(id,name)LastInstanceMapID,LastInstanceZoneName=id,name end
function Pack(...)return{n=select('#',...),...}end
function Copy(t)local c={};for k,v in pairs(t)do c[k]=v end;return setmetatable(c,getmetatable(t))end
function Canon(v)
 if type(v)=='table'then local t={};for k,x in pairs(v)do t[#t+1]=Canon(k)..'='..Canon(x)end;table.sort(t);return'{'..table.concat(t,';')..'}'end
 return type(v)..':'..tostring(v)
end
function Mod(id)
 return{id=id,Options={Enabled=true},calls={},RegisterEvents=DBM.RegisterEvents,RegisterShortTermEvents=DBM.RegisterShortTermEvents,UnregisterShortTermEvents=DBM.UnregisterShortTermEvents,UnregisterInCombatEvents=DBM.UnregisterInCombatEvents}
end
function Spy(m,event)
 m[event]=function(self,...)
  local a=Pack(...)
  if type(a[1])=='table'then self.borrowed=a[1];a[1]=Copy(a[1])end
  self.calls[#self.calls+1]=a
 end
end
function Packet(event,spell,...)
 return Pack(100,event,'0xF130000001000001','Source',0x511,'0x0000000000000001','Dest',0x512,spell,'Spell',4,...)
end
function Emit(a)MainFrame.scripts.OnEvent(MainFrame,'COMBAT_LOG_EVENT_UNFILTERED',unpack(a,1,a.n))end
function EmitUnit(unit,...)UnitFrame.scripts.OnEvent(UnitFrame,'UNIT_HEALTH',unit,...)end
function Native(a)
 local t={a[1],a[2],false,a[3],a[4],a[5],1,a[6],a[7],a[8],2,n=a.n+3}
 for i=9,a.n do t[i+3]=a[i]end;return t
end
GetterCalls=0
function Provider(profile,a)
 GetterCalls=0;CurrentNative=Native(a)
 if profile=='absent'then CombatLogGetCurrentEventInfo=nil;C_CombatLog=nil;return end
 CombatLogGetCurrentEventInfo=function()
  GetterCalls=GetterCalls+1
  if profile=='throw'then error('native fixture exception')end
  if profile=='empty'then return end
  local n=CurrentNative
  if profile=='stale'then n[1]=a[1]+1 end
  if profile=='stale-payload'then n[12]=134 end
  if profile=='partial'then return unpack(n,1,n.n-1)end
  if profile=='malformed'then n[3]='bad'end
  return unpack(n,1,n.n)
 end
end
'''

CONSUMER = r'''
Actions={};DBM_COMMON_L={DAMAGE_ICON='damage',MYTHIC_ICON='mythic'}
function DBM:GetMyPlayerInfo()return'Player','Mage','Icecrown'end
function UnitGUID()return'0x0000000000000001'end
function DBM:NewMod(id)
 local m=Mod(id);m.vb={};m.Options.SetIconOnImpale=true;Boss=m
 local function action(factory,id,method,...)
  Actions[#Actions+1]={factory=factory,id=id,method=method,args=Pack(...)}
 end
 setmetatable(m,{__index=function(_,k)
  if k:match('^New')then return function(_,id)
   return setmetatable({},{__index=function(_,method)return function(_,...)action(k,id,method,...)end end})
  end end
  if k=='GetLocalizedStrings'then return function()return{}end end
  if k=='IsHeroic'then return function()return false end end
  if k=='IsNormal'or k=='AntiSpam'then return function()return true end end
  if k=='RegisterEventsInCombat'then return function(self,...)self.inCombatOnlyEvents={...}end end
  if k=='SetIcon'then return function(_,...)action('Icon',0,'Set',...)end end
  if k:match('^[A-Z]')then return function()end end
 end})
 return m
end
'''


def source():
    return (ROOT / 'DBM-Core/DBM-Core.lua').read_text('utf-8-sig')


def sections(text):
    start = text.index('do\n\tlocal registeredEvents = {}')
    end = text.index('\n--------------\n--  OnLoad', start)
    cb = text.index('do\n\tlocal callbacks = {}')
    cbend = text.index('\nend', text.index('function DBM:UnregisterCallback', cb)) + 4
    begin = text.index('function DBM:HasNativeCombatLog()')
    finish = text.index('\nlocal fakeBWVersion', begin)
    return text[start:end], text[cb:cbend], text[begin:finish]


def runtime(engine, mutation=None, baseline=False):
    lua = importlib.import_module('lupa.' + engine).LuaRuntime(unpack_returned_tuples=True)
    text = source()
    if mutation == 'union':
        text = text.replace('and not unfilteredCLEUEvents[event] and registeredSpellIds[event]', 'and registeredSpellIds[event]')
    elif mutation == 'shared-depth':
        text = text.replace('local args = argsPool[argsDepth]', 'local args = argsPool[1]').replace('argsPool[argsDepth] = args', 'argsPool[1] = args')
    elif mutation == 'args-method':
        text = text.replace('self.spellId) ~= nil', '0) ~= nil', 1)
    elif mutation == 'unit-refcount':
        text = text.replace('local refs = registeredUnitEventIds[event] - 1', 'local refs = registeredUnitEventIds[event] - math.max(1, #units)')
    elif mutation == 'callback-live-list':
        text = text.replace('for _, v in ipairs(listeners) do', 'for _, v in ipairs(callbacks[event]) do')
    elif mutation == 'swallowed-error':
        text = text.replace('if not ok then error(err, 0) end', 'if not ok then return end')
    elif mutation == 'before-filter':
        marker = '\t\tlocal event, spellId = select(2, ...), select(9, ...)'
        text = text.replace(marker, '\t\tif private.WrathAPI and private.WrathAPI:HasNativeCombatLog() then private.WrathAPI:GetCombatLogEventInfo(...) end\n' + marker)
    elif mutation == 'fixed20':
        params = re.search(r'local function processCombatLogEvent\(([^\n]+)\)', text)[1]
        text = text.replace('function DBM:COMBAT_LOG_EVENT_UNFILTERED(...)', 'function DBM:COMBAT_LOG_EVENT_UNFILTERED(' + params + ', ...)')
        text = text.replace('if select("#", ...) < 8 then return end', '', 1)
        text = text.replace('local event, spellId = select(2, ...), select(9, ...)', 'local spellId = extraArg1')
        text = text.replace('provider:GetCombatLogEventInfo(...)', 'provider:GetCombatLogEventInfo(' + params + ')')
        text = text.replace('return processCombatLogEvent(...)', 'return processCombatLogEvent(' + params + ')')
    block, callbacks, wrappers = sections(text)
    if baseline:
        # Frozen original producer/normalizer, independent of the candidate.
        block=(Path(__file__).parent/'fixtures/wrath_core_baseline.txt').read_text('utf-8-sig')
        callbacks=''
    lua.execute(PRELUDE + wrappers + block + callbacks, name='@actual-Core-event-and-callback-blocks')
    provider = (ROOT / 'DBM-Core/WrathAPI.lua').read_text('utf-8-sig')
    lua.execute('return function(...)\n' + provider + '\nend', name='@DBM-Core/WrathAPI.lua')('DBM-Core', lua.globals().Private)
    libdir = ROOT / 'DBM-Core/Libs/LibMortoizeWrathAPI-1.0'
    lua.execute((libdir / 'LibStub/LibStub.lua').read_text('utf-8-sig'), name='@LibStub.lua')
    lua.execute((libdir / 'LibMortoizeWrathAPI-1.0.lua').read_text('utf-8-sig'), name='@LibMortoizeWrathAPI-1.0.lua')
    lua.execute('''
        API=Private.WrathAPI;ApiCalls,CapCalls=0,0
        local oldGet,oldCap=API.GetCombatLogEventInfo,API.HasNativeCombatLog
        function API:GetCombatLogEventInfo(...)ApiCalls=ApiCalls+1;ApiArity=select('#',...);return oldGet(self,...)end
        function API:HasNativeCombatLog()CapCalls=CapCalls+1;return oldCap(self)end
        DBM:RegisterEvents('COMBAT_LOG_EVENT_UNFILTERED')
    ''')
    return lua


class CoreCases:
    def vm(self, mutation=None):
        return runtime(self.engine, mutation)

    def profiles(self, code, profiles=('absent', 'native')):
        for profile in profiles:
            with self.subTest(profile=profile):
                lua = self.vm()
                lua.globals().Profile = profile
                lua.execute(code)

    def test_filtered_unfiltered_union_and_unsubscribe(self):
        self.profiles('''
            local a,b=Mod('all'),Mod('filtered');Spy(a,'SPELL_CAST_START');Spy(b,'SPELL_CAST_START')
            a:RegisterShortTermEvents('SPELL_CAST_START');b:RegisterEvents('SPELL_CAST_START 133')
            local p=Packet('SPELL_CAST_START',134);Provider(Profile,p);Emit(p)
            assert(#a.calls==1 and #b.calls==1) -- original global union, not new per-mod filtering
            a:UnregisterShortTermEvents();Emit(p);assert(#b.calls==1)
            p=Packet('SPELL_CAST_START',133);Provider(Profile,p);Emit(p);assert(#b.calls==2)
        ''')

    def test_noarg_and_table_payload_parity_for_supported_families(self):
        events = ('SPELL_CAST_START','SPELL_CAST_SUCCESS','SPELL_AURA_APPLIED','SPELL_AURA_REFRESH',
                  'SPELL_AURA_APPLIED_DOSE','SPELL_AURA_REMOVED_DOSE','SPELL_AURA_REMOVED',
                  'SPELL_AURA_BROKEN','SPELL_AURA_BROKEN_SPELL','SPELL_INTERRUPT','SPELL_DISPEL_FAILED',
                  'SPELL_DISPEL','SPELL_STOLEN','SPELL_SUMMON','SPELL_CREATE','SPELL_EXTRA_ATTACKS',
                  'SPELL_HEAL','SPELL_PERIODIC_DAMAGE','SPELL_MISSED','SPELL_ABSORBED','RANGE_DAMAGE',
                  'RANGE_MISSED','SWING_DAMAGE','SWING_MISSED','UNIT_DIED','UNIT_DESTROYED','PARTY_KILL',
                  'ENVIRONMENTAL_DAMAGE','DAMAGE_SHIELD','DAMAGE_SPLIT','DAMAGE_SHIELD_MISSED',
                  'ENCHANT_APPLIED','ENCHANT_REMOVED','SPELL_BUILDING_DAMAGE','SPELL_ENERGIZE',
                  'SPELL_PERIODIC_ENERGIZE','SPELL_PERIODIC_MISSED','SPELL_PERIODIC_DRAIN',
                  'SPELL_PERIODIC_LEECH','SPELL_DRAIN','SPELL_LEECH','SPELL_CAST_FAILED')
        for event in events:
            states = []
            reference=runtime(self.engine,baseline=True)
            reference.globals().Kind=event
            reference.execute('''
                m=Mod('sink');Spy(m,Kind);m:RegisterEvents(Kind)
                local p=Packet(Kind,133,'Payload',4,'DEBUFF',5,nil,0,9,false,nil,nil)
                Emit(p);assert(#m.calls==1);State=Canon(m.calls)
            ''')
            states.append(reference.globals().State)
            for profile in ('absent','native','stale','throw','empty','partial','malformed'):
                lua = self.vm();lua.globals().Kind=event;lua.globals().Profile=profile
                lua.execute('''
                    m=Mod('sink');Spy(m,Kind);m:RegisterEvents(Kind)
                    local p=Packet(Kind,133,'Payload',4,'DEBUFF',5,nil,0,9,false,nil,nil)
                    Provider(Profile,p);Emit(p);assert(#m.calls==1);State=Canon(m.calls)
                ''')
                states.append(lua.globals().State)
            self.assertEqual(1, len(set(states)), event)

    def test_raw_arity8_11_18_and_internal_trailing_nils(self):
        lua=self.vm()
        lua.execute('''
            m=Mod('sink');for _,event in ipairs({'UNIT_DIED','SPELL_CAST_START','SPELL_DAMAGE'})do Spy(m,event);m:RegisterEvents(event)end
            local packets={Pack(100,'UNIT_DIED','S',nil,0,'D',nil,0),Packet('SPELL_CAST_START',133),Packet('SPELL_DAMAGE',133,10,nil,4,0,false,nil,nil)}
            for i,p in ipairs(packets)do
                Provider('native',p)
                local _,provider=LibStub('LibMortoizeWrathAPI-1.0'):CaptureCombatLogEvent(unpack(p,1,p.n));assert(provider=='native')
                GetterCalls=0;Emit(p);assert(ApiArity==p.n and GetterCalls==1)
            end
            assert(packets[1].n==8 and packets[2].n==11 and packets[3].n==18)
            local damage=m.calls[3];assert(damage.n==18 and damage[10]==10 and damage[11]==nil and damage[14]==false and damage[18]==nil)
            -- The same real11 callback padded by a fixed20 function is legacy,
            -- despite yielding an indistinguishable DBM consumer output.
            local p=packets[2];Provider('native',p)
            local _,provider,record=LibStub('LibMortoizeWrathAPI-1.0'):CaptureCombatLogEvent(unpack(p,1,20))
            assert(provider=='legacy' and record.n==20)
        ''')

    def test_ignored_callbacks_have_zero_provider_work(self):
        for count in (200,2000,10000):
            lua=self.vm();lua.globals().N=count
            lua.execute('''
                m=Mod('sink');Spy(m,'SPELL_DAMAGE');m:RegisterEvents('SPELL_DAMAGE 133')
                local a,b=Packet('SPELL_HEAL',133),Packet('SPELL_DAMAGE',134)
                Provider('native',a);for i=1,N do Emit(a);Emit(b)end
                assert(#m.calls==0 and GetterCalls==0 and ApiCalls==0 and CapCalls==0)
                local p=Packet('SPELL_DAMAGE',133,10);Provider('native',p)
                for i=1,N do Emit(p)end;assert(#m.calls==N and GetterCalls==N and ApiCalls==N)
            ''')

    def test_long_raw_tail_kept_until_existing_fixed_consumer_abi(self):
        outputs=[]
        for baseline,profile in ((True,'absent'),(False,'absent'),(False,'native')):
            lua=runtime(self.engine,baseline=baseline);lua.globals().Profile=profile
            lua.execute('''
                m=Mod('sink');Spy(m,'SPELL_DAMAGE');m:RegisterEvents('SPELL_DAMAGE 133')
                local p=Packet('SPELL_DAMAGE',133);for i=12,24 do p[i]=i end;p.n=25;p[13]=nil;p[20]=false
                Provider(Profile,p);Emit(p);assert(#m.calls==1 and m.calls[1].n==18 and m.calls[1][11]==nil and m.calls[1][18]==false)
                if Profile=='native'then assert(ApiArity==25 and GetterCalls==1)end
                State=Canon(m.calls)
            ''')
            outputs.append(lua.globals().State)
        self.assertEqual(1,len(set(outputs)))

    def test_empty_short_and_invalid_event_ingress_never_replay(self):
        lua=self.vm();lua.execute('''
            m=Mod('sink');Spy(m,'UNIT_DIED');m:RegisterEvents('UNIT_DIED');Provider('native',Packet('UNIT_DIED',133))
            for n=0,7 do local p=Packet('UNIT_DIED',133);p.n=n;Emit(p)end
            local p=Packet('UNIT_DIED',133);p[2]=false;Emit(p)
            assert(#m.calls==0 and GetterCalls==0 and ApiCalls==0 and CapCalls==0)
        ''')

    def test_dynamic_provider_recovery_and_public_bridge(self):
        lua=self.vm();lua.execute('''
            m=Mod('sink');Spy(m,'SPELL_CAST_START');m:RegisterEvents('SPELL_CAST_START 133')
            local p=Packet('SPELL_CAST_START',133)
            Provider('absent',p);Emit(p);assert(ApiCalls==0 and GetterCalls==0 and not DBM:HasNativeCombatLog())
            Provider('native',p);Emit(p);assert(ApiCalls==1 and GetterCalls==1 and DBM:HasNativeCombatLog())
            local raw=Pack(DBM:GetCombatLogEventInfo(unpack(p,1,p.n)));assert(raw.n==11 and raw[9]==133)
            Provider('absent',p);Emit(p);assert(#m.calls==3 and GetterCalls==0)
            Private.WrathAPI=nil;Emit(p);assert(#m.calls==4 and not DBM:HasNativeCombatLog())
            raw=Pack(DBM:GetCombatLogEventInfo(unpack(p,1,p.n)));assert(raw.n==11 and raw[9]==133)
            assert(Pack(DBM:GetCombatLogEventInfo()).n==0)
            Private.WrathAPI={};Emit(p);assert(#m.calls==5 and not DBM:HasNativeCombatLog())
            Private.WrathAPI=API;Provider('native',p);Emit(p);assert(#m.calls==6 and GetterCalls==1)
        ''')

    def test_preentry_stale_payload_and_identical_events(self):
        self.profiles('''
            m=Mod('sink');Spy(m,'SPELL_CAST_START');m:RegisterEvents('SPELL_CAST_START')
            local p=Packet('SPELL_CAST_START',133);Provider('stale-payload',p);Emit(p);Emit(p)
            assert(#m.calls==2 and m.calls[1][1].spellId==133 and m.calls[2][1].spellId==133)
        ''')

    def test_nested_args_and_self_methods_keep_outer_payload(self):
        self.profiles('''
            local a,b=Mod('first'),Mod('second');local seen={};local depth=0
            a.SPELL_AURA_APPLIED=function(self,args)
                local original=args.spellId;local copy=Copy(args)
                if depth<2 then depth=depth+1;local p=Packet('SPELL_AURA_APPLIED',133+depth,'BUFF');Provider(Profile,p);Emit(p);depth=depth-1 end
                assert(args.spellId==original and args:IsSpellID(original) and copy:IsSpellID(original))
                assert(not args:IsPlayer() and args:IsPlayerSource() and args:IsDestTypePlayer())
            end
            b.SPELL_AURA_APPLIED=function(self,args)seen[#seen+1]=args.spellId end
            a:RegisterEvents('SPELL_AURA_APPLIED');b:RegisterEvents('SPELL_AURA_APPLIED')
            local p=Packet('SPELL_AURA_APPLIED',133,'BUFF');Provider(Profile,p);Emit(p)
            assert(#seen==3 and seen[1]==135 and seen[2]==134 and seen[3]==133)
        ''')

    def test_nested_error_propagates_and_pool_depth_recovers(self):
        self.profiles('''
            m=Mod('sink');local first,second,fail=nil,nil,true
            m.SPELL_AURA_APPLIED=function(self,args)
                if not first then first=args end
                if fail then error('original-handler-error')end
                second=args
            end
            m:RegisterEvents('SPELL_AURA_APPLIED');local p=Packet('SPELL_AURA_APPLIED',133,'BUFF');Provider(Profile,p)
            local ok,err=pcall(Emit,p);assert(not ok and tostring(err):find('original-handler-error',1,true))
            fail=false;Emit(p);assert(first==second and second.spellId==133)
            -- A normalizer error must release depth too, before any consumer.
            m:RegisterEvents('ENVIRONMENTAL_DAMAGE');local bad=Pack(100,'ENVIRONMENTAL_DAMAGE','S','S',0,'D','D',0)
            Provider(Profile,bad);ok=pcall(Emit,bad);assert(not ok)
            Provider(Profile,p);Emit(p);assert(first==second)
        ''')

    def test_multiunit_unregister_keeps_other_consumer(self):
        lua=self.vm();lua.execute('''
            local a,b=Mod('a'),Mod('b');Spy(a,'UNIT_HEALTH');Spy(b,'UNIT_HEALTH')
            a.inCombatOnlyEvents={'UNIT_HEALTH boss1 boss2'};b.inCombatOnlyEvents={'UNIT_HEALTH boss3'}
            a:RegisterEvents(unpack(a.inCombatOnlyEvents));b:RegisterEvents(unpack(b.inCombatOnlyEvents))
            EmitUnit('boss1');EmitUnit('boss3');assert(#a.calls==1 and #b.calls==1)
            a:UnregisterInCombatEvents();assert(UnitFrame.events.UNIT_HEALTH)
            EmitUnit('boss3',nil,false,nil);assert(#b.calls==2 and b.calls[2].n==4)
            b:UnregisterInCombatEvents();assert(not UnitFrame.events.UNIT_HEALTH)
        ''')

    def test_unit_same_mod_union_and_scope_removal(self):
        lua=self.vm();lua.execute('''
            m=Mod('sink');Spy(m,'UNIT_HEALTH');m.inCombatOnlyEvents={'UNIT_HEALTH boss1 boss2'}
            m:RegisterEvents(unpack(m.inCombatOnlyEvents));m:RegisterShortTermEvents('UNIT_HEALTH boss2 boss3')
            EmitUnit('boss1');EmitUnit('boss2');EmitUnit('boss3');assert(#m.calls==3)
            m:UnregisterInCombatEvents();EmitUnit('boss1');EmitUnit('boss2');assert(#m.calls==4 and UnitFrame.events.UNIT_HEALTH)
            m:UnregisterShortTermEvents();assert(not UnitFrame.events.UNIT_HEALTH and not m.registeredUnitEvents)
        ''')

    def test_unit_unfiltered_scope_and_many_units(self):
        lua=self.vm();lua.execute('''
            m=Mod('sink');Spy(m,'UNIT_HEALTH');m.inCombatOnlyEvents={'UNIT_HEALTH boss1 boss2 boss3 boss4 boss5 raid1 raid2 raid3 raid4 raid5'}
            m:RegisterEvents(unpack(m.inCombatOnlyEvents));m:RegisterShortTermEvents('UNIT_HEALTH')
            EmitUnit('raid40');assert(#m.calls==1)
            m:UnregisterShortTermEvents();EmitUnit('raid40');EmitUnit('raid5');assert(#m.calls==2)
            m:UnregisterInCombatEvents();assert(not UnitFrame.events.UNIT_HEALTH)
        ''')

    def test_unit_duplicate_shortterm_does_not_leak(self):
        lua=self.vm();lua.execute('''
            m=Mod('sink');Spy(m,'UNIT_HEALTH')
            m:RegisterShortTermEvents('UNIT_HEALTH boss1');m:RegisterShortTermEvents('UNIT_HEALTH boss1')
            EmitUnit('boss1');assert(#m.calls==1)
            m:UnregisterShortTermEvents();m:UnregisterShortTermEvents();assert(not UnitFrame.events.UNIT_HEALTH)
        ''')

    def test_unit_same_call_duplicate_unregister_does_not_dispatch_or_leak(self):
        lua=self.vm();lua.execute('''
            m=Mod('sink');Spy(m,'UNIT_HEALTH')
            m:RegisterShortTermEvents('UNIT_HEALTH boss1','UNIT_HEALTH boss1')
            EmitUnit('boss1');assert(#m.calls==1)
            m:UnregisterShortTermEvents();EmitUnit('boss1')
            assert(#m.calls==1 and not UnitFrame.events.UNIT_HEALTH and not m.registeredUnitEvents)
            local b=Mod('other');Spy(b,'UNIT_HEALTH');b:RegisterShortTermEvents('UNIT_HEALTH boss2')
            m:RegisterShortTermEvents('UNIT_HEALTH boss1','UNIT_HEALTH boss1')
            m:UnregisterShortTermEvents();EmitUnit('boss1');EmitUnit('boss2')
            assert(#m.calls==1 and #b.calls==1 and UnitFrame.events.UNIT_HEALTH)
            b:UnregisterShortTermEvents();assert(not UnitFrame.events.UNIT_HEALTH)
        ''')

    def test_identical_unit_combat_and_shortterm_scopes(self):
        lua=self.vm();lua.execute('''
            m=Mod('sink');Spy(m,'UNIT_HEALTH');m.inCombatOnlyEvents={'UNIT_HEALTH boss1'}
            m:RegisterEvents(unpack(m.inCombatOnlyEvents));m:RegisterShortTermEvents('UNIT_HEALTH boss1')
            m:UnregisterShortTermEvents();EmitUnit('boss1');assert(#m.calls==1 and UnitFrame.events.UNIT_HEALTH)
            m:UnregisterInCombatEvents();assert(not UnitFrame.events.UNIT_HEALTH)
        ''')

    def test_unfiltered_mainframe_refcounts(self):
        lua=self.vm();lua.execute('''
            local a,b=Mod('a'),Mod('b');Spy(a,'UNIT_TARGET_UNFILTERED');Spy(b,'UNIT_TARGET_UNFILTERED')
            a:RegisterShortTermEvents('UNIT_TARGET_UNFILTERED');b:RegisterShortTermEvents('UNIT_TARGET_UNFILTERED')
            a:UnregisterShortTermEvents();assert(MainFrame.events.UNIT_TARGET)
            MainFrame.scripts.OnEvent(MainFrame,'UNIT_TARGET','raid10');assert(#a.calls==0 and #b.calls==1)
            b:UnregisterShortTermEvents();assert(not MainFrame.events.UNIT_TARGET)
        ''')

    def test_callbacks_snapshot_self_remove_add_and_nested(self):
        lua=self.vm();lua.execute('''
            local trace={};local a,b,c;local nested=false
            c=function()trace[#trace+1]='c'end
            a=function()trace[#trace+1]='a';DBM:UnregisterCallback('X',a);DBM:RegisterCallback('X',c);if not nested then nested=true;DBM:FireEvent('X')end end
            b=function()trace[#trace+1]='b'end
            DBM:RegisterCallback('X',a);DBM:RegisterCallback('X',b);DBM:FireEvent('X')
            assert(table.concat(trace,',')=='a,b,c,b')
            trace={};DBM:FireEvent('X');assert(table.concat(trace,',')=='b,c')
        ''')

    def test_callbacks_remove_peer_unregister_all_and_duplicate(self):
        lua=self.vm();lua.execute('''
            local trace={};local b=function()trace[#trace+1]='b'end
            local a=function()trace[#trace+1]='a';DBM:UnregisterCallback('X',b)end
            DBM:RegisterCallback('X',a);DBM:RegisterCallback('X',b);DBM:RegisterCallback('X',b);DBM:FireEvent('X')
            assert(table.concat(trace,',')=='a,b,b' and not DBM:IsCallbackRegistered('X',b))
            trace={};DBM:FireEvent('X');assert(table.concat(trace,',')=='a')
            DBM:UnregisterCallback('X');assert(not DBM:IsCallbackRegistered('X',a))
            DBM:FireEvent('X');assert(#trace==1)
        ''')

    def test_callback_error_isolation_and_full_arity(self):
        lua=self.vm();lua.execute('''
            local seen;DBM:RegisterCallback('DBM_Pull',function()error('fixture callback failure')end)
            DBM:RegisterCallback('DBM_Pull',function(...)seen=Pack(...)end)
            DBM:FireEvent('DBM_Pull','mod',0,false,nil)
            assert(seen.n==5 and seen[1]=='DBM_Pull'and seen[4]==false and seen[5]==nil and #DBM.messages==1)
        ''')

    def test_real_marrowgar_core_to_warning_timer_sound_and_icon(self):
        outputs=[]
        for profile in ('absent','native','stale','throw','partial','malformed'):
            lua=self.vm();lua.execute(CONSUMER)
            lua.execute((ROOT/'DBM-Icecrown/TheLowerSpire/LordMarrowgar.lua').read_text('utf-8-sig'),name='@actual-LordMarrowgar.lua')
            lua.globals().Profile=profile
            lua.execute('''
                Boss:RegisterEvents(unpack(Boss.inCombatOnlyEvents));Boss:OnCombatStart(0);Actions={}
                local packets={Packet('SPELL_CAST_START',69057),Packet('SPELL_AURA_APPLIED',69076,'BUFF'),Packet('SPELL_AURA_REMOVED',69076,'BUFF'),Packet('SPELL_SUMMON',69062),Packet('SPELL_PERIODIC_DAMAGE',69146,25)}
                for _,p in ipairs(packets)do Provider(Profile,p);Emit(p)end
                assert(Boss.vb.impaleIcon==7)
                local counts={};for _,a in ipairs(Actions)do counts[a.factory]=(counts[a.factory]or 0)+1 end
                assert(counts.NewCastAnnounce==1 and counts.NewSpecialWarningRun==2 and counts.NewSpecialWarningGTFO==2 and counts.Icon==1)
                assert(counts.NewVarTimer==3 and counts.NewAchievementTimer==1)
                State=Canon(Actions)
            ''')
            outputs.append(lua.globals().State)
        self.assertEqual(1,len(set(outputs)))

    def test_mutation_controls_detect_boundary_and_correctness_regressions(self):
        probes={
            'union':"local a,b=Mod('a'),Mod('b');Spy(a,'SPELL_CAST_START');a:RegisterEvents('SPELL_CAST_START');b:RegisterEvents('SPELL_CAST_START 133');Emit(Packet('SPELL_CAST_START',134));assert(#a.calls==1)",
            'shared-depth':"local a,b=Mod('a'),Mod('b');local inside=false;local seen={};a.SPELL_AURA_APPLIED=function()if not inside then inside=true;Emit(Packet('SPELL_AURA_APPLIED',134,'BUFF'));inside=false end end;b.SPELL_AURA_APPLIED=function(_,args)seen[#seen+1]=args.spellId end;a:RegisterEvents('SPELL_AURA_APPLIED');b:RegisterEvents('SPELL_AURA_APPLIED');Emit(Packet('SPELL_AURA_APPLIED',133,'BUFF'));assert(seen[2]==133)",
            'args-method':"m=Mod('x');m.SPELL_CAST_START=function(_,a)assert(a:IsSpellID(133))end;m:RegisterEvents('SPELL_CAST_START');Emit(Packet('SPELL_CAST_START',133))",
            'unit-refcount':"local a,b=Mod('a'),Mod('b');a.inCombatOnlyEvents={'UNIT_HEALTH boss1 boss2'};b.inCombatOnlyEvents={'UNIT_HEALTH boss3'};a:RegisterEvents(unpack(a.inCombatOnlyEvents));b:RegisterEvents(unpack(b.inCombatOnlyEvents));a:UnregisterInCombatEvents();assert(UnitFrame.events.UNIT_HEALTH)",
            'callback-live-list':"local n=0;local a;a=function()DBM:UnregisterCallback('X',a)end;DBM:RegisterCallback('X',a);DBM:RegisterCallback('X',function()n=n+1 end);DBM:FireEvent('X');assert(n==1)",
            'swallowed-error':"m=Mod('x');m.SPELL_CAST_START=function()error('must propagate')end;m:RegisterEvents('SPELL_CAST_START');local ok=pcall(Emit,Packet('SPELL_CAST_START',133));assert(not ok)",
            'before-filter':"m=Mod('x');m:RegisterEvents('SPELL_CAST_START 133');local p=Packet('SPELL_CAST_START',134);Provider('native',p);Emit(p);assert(GetterCalls==0)",
            'fixed20':"m=Mod('x');Spy(m,'SPELL_CAST_START');m:RegisterEvents('SPELL_CAST_START 133');local p=Packet('SPELL_CAST_START',133);Provider('native',p);Emit(p);assert(#m.calls==1 and ApiArity==11)",
        }
        for mutation,probe in probes.items():
            with self.subTest(mutation=mutation):
                # Positive control executes the identical consumer probe first.
                self.vm().execute(probe)
                with self.assertRaises(Exception):
                    self.vm(mutation).execute(probe)

    def test_original_core_reproduces_the_four_fixed_correctness_failures(self):
        probes=(
            "local a,b=Mod('a'),Mod('b');Spy(a,'SPELL_CAST_START');a:RegisterEvents('SPELL_CAST_START');b:RegisterEvents('SPELL_CAST_START 133');Emit(Packet('SPELL_CAST_START',134));assert(#a.calls==1)",
            "local a,b=Mod('a'),Mod('b');local inside=false;local seen={};a.SPELL_AURA_APPLIED=function()if not inside then inside=true;Emit(Packet('SPELL_AURA_APPLIED',134,'BUFF'));inside=false end end;b.SPELL_AURA_APPLIED=function(_,args)seen[#seen+1]=args.spellId end;a:RegisterEvents('SPELL_AURA_APPLIED');b:RegisterEvents('SPELL_AURA_APPLIED');Emit(Packet('SPELL_AURA_APPLIED',133,'BUFF'));assert(seen[2]==133)",
            "local a,b=Mod('a'),Mod('b');a.inCombatOnlyEvents={'UNIT_HEALTH boss1 boss2'};b.inCombatOnlyEvents={'UNIT_HEALTH boss3'};a:RegisterEvents(unpack(a.inCombatOnlyEvents));b:RegisterEvents(unpack(b.inCombatOnlyEvents));a:UnregisterInCombatEvents();assert(UnitFrame.events.UNIT_HEALTH)",
            "local n=0;local a;a=function()DBM:UnregisterCallback('X',a)end;DBM:RegisterCallback('X',a);DBM:RegisterCallback('X',function()n=n+1 end);DBM:FireEvent('X');assert(n==1)",
        )
        for index,probe in enumerate(probes):
            with self.subTest(original_counterexample=index):
                self.vm().execute(probe)
                with self.assertRaises(Exception):
                    runtime(self.engine,baseline=True).execute(probe)


class Lua51Core(CoreCases,unittest.TestCase):
    engine='lua51'


class LuaJITCore(CoreCases,unittest.TestCase):
    engine='luajit21'


if __name__=='__main__':
    unittest.main()
