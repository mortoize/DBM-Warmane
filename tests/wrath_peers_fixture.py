"""Explicit host for actual DBM peers, actual shared helper and private facade.

No private/external fixture or installed game is needed. Runtime roots can point
at an extracted installer; this module stays in the source checkout's tests.
"""
from pathlib import Path
import os,re
from lupa.lua51 import LuaRuntime as Lua51
from lupa.luajit21 import LuaRuntime as LuaJIT

ROOT=Path(os.environ.get('DBM_TEST_ROOT',Path(__file__).resolve().parents[1]))
ABSORB='DBM-Core/Libs/SpecializedAbsorbs-1.0/SpecializedAbsorbs-1.0.lua'

def read(path):return (ROOT/path).read_text('utf-8-sig')

HOST=r'''
function pack(...)return {n=select('#',...),...}end
strmatch=string.match
function wipe(t)for k in pairs(t)do t[k]=nil end return t end;table.wipe=wipe
function tContains(t,v)for _,x in pairs(t)do if x==v then return true end end return false end
frames={};nativeCalls=0;sharedCalls=0;facadeCalls=0;barCalls={};messages={};cancelled={};effects={};timers={};comms={}
UIParent={};UNKNOWNOBJECT='Unknown unit';private={};DBM={};DBT={};inRaid=true;inPvp=false;mode='valid';faction='Horde'
SOURCE='0x0000000000000001';DEST='0x0000000000000002';sourceFlags=0x511;destFlags=0x512
function UnitGUID(u)if u=='player'or u=='Caster'then return SOURCE elseif u=='target'or u=='Target'then return DEST end end
function UnitExists(u)return UnitGUID(u)~=nil end
healthCalls=0;function UnitHealthMax()healthCalls=healthCalls+1;return maxHealth or 10000 end
function UnitClass()return 'Warrior','WARRIOR'end
function UnitName()return 'Caster'end
function UnitFactionGroup()return faction end
function IsInInstance()return true,inPvp and 'pvp'or'raid'end
function GetSpellInfo()return apiName or 'Divine Sacrifice',nil,'spell-icon'end
function DBM:GetSpellInfo(id)return 'Spell'..id end
function DBM:RegisterOnGuiLoadCallback()end
function DBM:IsInRaid()return inRaid end
function DBM:GetRaidUnitId(n)if n=='Caster'then return 'raid1'end end
function DBM:AddMsg(s)messages[#messages+1]=s end
function DBT:CreateBar(...)local p=pack(...);barCalls[#barCalls+1]=p;return p end
function DBT:CancelBar(id)cancelled[#cancelled+1]=id end
function CreateFrame(_,name)
 local f={events={}};frames[#frames+1]=f;if name then frames[name]=f end
 function f:RegisterEvent(e)self.events[e]=true end
 function f:UnregisterEvent(e)self.events[e]=nil end
 function f:UnregisterAllEvents()wipe(self.events)end
 function f:SetScript(k,v)self[k]=v end
 return f
end
function setEvent(kind,...)
 current=pack(123,kind,SOURCE,'Caster',sourceFlags,DEST,'Target',destFlags,...)
end
function emit(frame,kind,...)
 setEvent(kind,...);frame.OnEvent(frame,'COMBAT_LOG_EVENT_UNFILTERED',unpack(current,1,current.n))
end
function installNative()
 CombatLogGetCurrentEventInfo=function()
  nativeCalls=nativeCalls+1
  if mode=='throw'then error('native failure')end
  if mode=='empty'then return end
  if mode=='scalar'then return false end
  local c={n=current.n};for i=1,c.n do c[i]=current[i]end
  if mode=='stale'then c[1]=c[1]+1 end
  if mode=='tail'then c[c.n]=99 end
  if mode=='wrong-dest'then c[6]='0x0000000000000003'end
  if mode=='malformed'then return c[1],c[2],'not-boolean',c[3],c[4],c[5],0,c[6],c[7],c[8],0,unpack(c,9,c.n)end
  if mode=='partial'then return c[1],c[2],false,c[3],c[4],c[5]end
  return c[1],c[2],false,c[3],c[4],c[5],0,c[6],c[7],c[8],0,unpack(c,9,c.n)
 end
end
function emitShort(frame)frame.OnEvent(frame,'COMBAT_LOG_EVENT_UNFILTERED',123,'SPELL_MISSED')end
'''

def runtime(engine):
    lua=engine(unpack_returned_tuples=True);lua.execute(HOST)
    lua.execute(read('DBM-Core/Libs/Ace3/LibStub/LibStub.lua'))
    return lua

def provider(lua):
    """Load actual vendored API1 helper, private provider, and actual DBM methods."""
    lua.execute(read('DBM-Core/Libs/LibMortoizeWrathAPI-1.0/LibMortoizeWrathAPI-1.0.lua'))
    lua.execute(read('DBM-Core/WrathAPI.lua'),'DBM-Core',lua.globals().private)
    core=read('DBM-Core/DBM-Core.lua')
    for name in ['GetCombatLogEventInfo','HasNativeCombatLog']:
        match=re.search(r'function DBM:'+name+r'\([^\n]*\).*?\nend',core,re.S)
        assert match,'Missing actual DBM wrapper '+name
        lua.execute('local private=private\n'+match.group(),name='@actual-DBM-wrapper/'+name)
    lua.execute('''
helper=LibStub('LibMortoizeWrathAPI-1.0');realSharedGet=helper.GetCombatLogEventInfo
helper.GetCombatLogEventInfo=function(self,...)
 sharedCalls=sharedCalls+1;sharedInput=pack(...);return realSharedGet(self,...)
end
local realFacade=DBM.GetCombatLogEventInfo
DBM.GetCombatLogEventInfo=function(self,...)
 facadeCalls=facadeCalls+1;facadeInput=pack(...);return realFacade(self,...)
end
''')

def spell(lua):
    lua.execute(read('DBM-SpellTimers/localization.en.lua'))
    lua.execute(read('DBM-SpellTimers/SpellTimers.lua'),name='@DBM-SpellTimers/SpellTimers.lua')
    lua.execute('''
DBM_SpellTimers_Settings={enabled=true,showlocal=true,only_from_raid=true,active_in_pvp=true,show_portal=true,
spells={{spell=64205,enabled=true,bartext='%spell: %player -> %target',cooldown=10}},
portal_horde={{spell=53142,bartext='%spell: %player -> %target',cooldown=60}},
portal_alliance={{spell=10059,bartext='%spell: %player -> %target',cooldown=60}}}
peerFrame=frames.DBM_SpellTimers
peerFrame.OnEvent(peerFrame,'ADDON_LOADED','DBM-SpellTimers')
''')

MODHOST=r'''
DBM_COMMON_L={INTERRUPT_ICON='',DEADLY_ICON=''}
local actionMethods={};for _,n in ipairs({'Start','Stop','Cancel','Schedule','Show','Play','CombinedShow'})do actionMethods[n]=function()end end
local modMethods={}
function modMethods:GetLocalizedStrings()return setmetatable({},{__index=function(_,k)return k end})end
function modMethods:Schedule(...)timers[#timers+1]=pack(...)end
function modMethods:Unschedule()end
function modMethods:IsHeroic()return false end
function DBM:NewMod(name)
 mod=setmetatable({Options={},vb={phase=1}}, {__index=function(t,k)
  if modMethods[k]then return modMethods[k]end
  if k:match('^New')then return function()return setmetatable({},{__index=actionMethods})end end
  if k:match('^Set')or k:match('^Add')or k:match('^Register')then return function()end end
  error('Unhosted mod method '..k)
 end});return mod
end
DBM.BossHealth={}
function DBM.BossHealth:AddBoss(fn,name)hpGetter=fn;hpName=name end
function DBM.BossHealth:RemoveBoss()hpRemoved=true end
DBM.InfoFrame={}
function DBM.InfoFrame:SetHeader(v)infoHeader=v end
function DBM.InfoFrame:Show(_,_,fn)infoGetter=fn end
function DBM.InfoFrame:Hide()infoHidden=true end
function shieldArgs(id,guid)
 local a={spellId=id,spellName='Shield',destGUID=guid or DEST,destName='Boss'}
 function a:IsPlayer()return false end
 function a:IsSpellID(...)for i=1,select('#',...)do if self.spellId==select(i,...)then return true end end return false end
 return a
end
'''
def shield(lua,path):
    lua.execute(MODHOST);lua.execute(read(path),name='@'+path)
    lua.execute("peerFrame=frames[#frames];mod:SPELL_AURA_APPLIED(shieldArgs("+('65874'if'Twins'in path else'36815')+"));assert(hpGetter()==100)")

ABSORBHOST=r'''
SCHOOL_MASK_PHYSICAL=1;SCHOOL_MASK_HOLY=2;SCHOOL_MASK_FIRE=4;SCHOOL_MASK_NATURE=8;SCHOOL_MASK_FROST=16;SCHOOL_MASK_SHADOW=32;SCHOOL_MASK_ARCANE=64
COMBATLOG_OBJECT_AFFILIATION_MINE=1;COMBATLOG_OBJECT_AFFILIATION_PARTY=2;COMBATLOG_OBJECT_AFFILIATION_RAID=4
bit=bit or {};bit.band=function(a,b)local v,p=0,1;while a>0 and b>0 do if a%2==1 and b%2==1 then v=v+p end;a=math.floor(a/2);b=math.floor(b/2);p=p*2 end return v end
function UnitAttackPower()return 0,0,0 end
function GetSpellBonusHealing()return 0 end
function UnitInBattleground()return false end
function IsActiveBattlefieldArena()return false end
function GetCurrentMapAreaID()return 0 end
function GetNumRaidMembers()return 0 end;function GetNumPartyMembers()return 0 end
local cb=LibStub:NewLibrary('CallbackHandler-1.0',999)
function cb:New(lib)
 lib.RegisterCallback=function()end
 return {Fire=function(_,...)effects[#effects+1]=pack(...)end}
end
for _,name in ipairs({'AceComm-3.0','AceTimer-3.0','AceSerializer-3.0'})do
 local l=LibStub:NewLibrary(name,999)
 function l:Embed(core)
  function core:RegisterComm(...)comms[#comms+1]=pack(...)end
  function core:SendCommMessage()error('No communication expected')end
  function core:ScheduleTimer(...)timers[#timers+1]=pack(...);return #timers end
  core.ScheduleRepeatingTimer=core.ScheduleTimer
  function core:CancelTimer()end
 end
end
'''
def absorbs(lua):
    lua.execute(ABSORBHOST);lua.execute(read(ABSORB),name='@'+ABSORB)
    lua.execute('''absorbs=LibStub('SpecializedAbsorbs-1.0');absorbs.Core.Silent=true;absorbs.Core.Enable();peerFrame=frames.SpecializedAbsorbs_Events
function ledger()return absorbs.UnitTotal(DEST),absorbs.UnitEffect(DEST,4077)end
function seedLedger()emit(peerFrame,'SPELL_AURA_APPLIED',4077,'Ice Deflector',1,'BUFF');assert(absorbs.UnitTotal(DEST)==300)end
''')

def dbt_consumer(lua):
    """Actual CreateBar/GetBar/Update/Cancel; explicit stable UI sinks, not pixels."""
    source=read('DBM-StatusBarTimers/DBT.lua')
    def method(name):
        start=source.index('function '+name+'(');end=source.find('\nfunction ',start+1)
        return source[start:end if end>=0 else None]
    defaults=source[source.index('DBT.DefaultOptions = {'):source.index('\nlocal barPrototype,')]
    update=source[source.index('local colorVariables = {'):source.index('\nfunction barPrototype:RemoveFromList')]
    creation=source[source.index('\tlocal mt = {__index = barPrototype}'):source.index('\ndo\n\tlocal gsub = string.gsub')]
    anchor=source[source.index('local function anchorBar('):source.index('function DBT:UpdateBars(')]if'local function anchorBar('in source else''
    methods=anchor+'\n'+'\n'.join(method(n)for n in ['DBT:GetBarIterator','DBT:GetBar','DBT:CancelBar','DBT:UpdateBars','barPrototype:SetTimer','barPrototype:Pause','barPrototype:Resume','barPrototype:ResetAnimations','barPrototype:SetElapsed','barPrototype:SetText','barPrototype:SetIcon','barPrototype:RemoveFromList','barPrototype:Cancel','barPrototype:MoveToNextPosition'])
    host=r'''
DBT.bars={};DBT.numBars=0
local barPrototype,unusedBarObjects={},{};local smallBars,largeBars={},{};local smallBarsAnchor,largeBarsAnchor={},{};local barIsAnimating=false
local tsort,tinsert=table.sort,table.insert
function tDeleteItem(t,item)for i=#t,1,-1 do if t[i]==item then table.remove(t,i)end end end
function GetTime()return 100 end
local serial=0
local function widget(name)
 local w={name=name,value=0,width=200,color={1,.7,0,1}}
 function w:GetName()return self.name end;function w:Hide()self.hidden=true end
 function w:GetRight()return(self.point and self.point[4]or 0)+self.width/2 end;function w:GetTop()return self.point and self.point[5]or 0 end
 function w:SetValue(v)self.value=v end;function w:GetValue()return self.value end;function w:GetWidth()return self.width end
 function w:SetText(v)self.text=v end;function w:SetTexture(v)self.texture=v end
 function w:SetStatusBarColor(...)self.color={...}end;function w:GetStatusBarColor()return unpack(self.color)end
 function w:SetAlpha(v)self.alpha=v end;function w:SetVertexColor(...)self.vertex={...}end
 function w:ClearAllPoints()end;function w:SetPoint(...)self.point=pack(...);dbtPointWrites=(dbtPointWrites or 0)+1 end;function w:SetSize(w,h)self.width=w;self.height=h end
 for _,key in ipairs({'SetFont','SetStatusBarTexture','SetTextColor','SetScale','SetTexCoord','Show','SetWidth'})do w[key]=function(self,...)self[key..'Args']=pack(...)end end
 return w
end
local function createBarFrame()
 serial=serial+1;local name='PeerDBTBar'..serial;local f=widget(name);_G[name]=f
 for _,suffix in ipairs({'Bar','BarSpark','BarTimer','BarName','BarIcon1','BarIcon2','BarVariance','BarVarianceBorder'})do _G[name..suffix]=widget(name..suffix)end
 return f
end
'''
    tail='''function barPrototype:ApplyStyle()end;function barPrototype:Enlarge()error('outside stable consumer scope')end
DBT.Options={};for k,v in pairs(DBT.DefaultOptions)do DBT.Options[k]=v end
DBT.Options.HugeBarsEnabled=false;DBT.Options.Spark=false;DBT.Options.BarStyle='NoAnim';DBT.Options.FlashBar=false
'''
    lua.execute(host+defaults+update+methods+'\ndo\n'+creation+tail,name='@actual-DBT-peer-consumer')
