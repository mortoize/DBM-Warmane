"""Deterministic host for actual DBM warning/flash/Cancel/Stop source blocks.

No native pixels/audio, global JIT/GC tuning, or other addon state is simulated.
"""
from pathlib import Path
import os

ROOT = Path(os.environ.get('DBM_TEST_ROOT', Path(__file__).resolve().parents[1]))

HOST = r'''
DBM={Options={}};frames={};named={};fontTimers={};sounds={};events={};scheduled={};unscheduled={};now=0;dead=false
local methods={}
function methods:SetBackdrop(v)self.backdrop=v end
function methods:SetAllPoints(v)self.allpoints=v end
function methods:SetFrameStrata(v)self.strata=v end
function methods:SetScript(k,v)self.scripts[k]=v end
function methods:Hide()self.shown=false end
function methods:Show()self.shown=true end
function methods:IsShown()return self.shown end
function methods:SetAlpha(v)self.alpha=v;self.alphaCalls=(self.alphaCalls or 0)+1 end
function methods:GetAlpha()return self.alpha end
function methods:SetBackdropColor(r,g,b,a)self.color={r,g,b,a}end
function methods:SetWidth(v)self.width=v end
function methods:SetHeight(v)self.height=v end
function methods:SetPoint(...)self.point={...}end
function methods:SetMovable()end
function methods:SetClampedToScreen()end
function methods:SetText(v)self.text=v end
function methods:GetText()return self.text end
function methods:SetFont(...)self.font={...}end
function methods:SetTextColor(...)self.textColor={...}end
function methods:SetShadowOffset(...)self.shadow={...}end
function methods:ClearAllPoints()self.point=nil end
function methods:CreateFontString(name)local f=CreateFrame('FontString',name,self);return f end
function methods:SetTexture(v)self.texture=v end
function methods:SetVertexColor(...)self.vertex={...}end
function methods:SetColorTexture(...)self.solid={...};nativeColorCalls=(nativeColorCalls or 0)+1 end
function methods:CreateTexture()local f=CreateFrame('Texture',nil,self);textures=textures or{};textures[#textures+1]=f;return f end
function CreateFrame(kind,name,parent)
 local f=setmetatable({kind=kind,name=name,parent=parent,shown=true,alpha=1,scripts={}},{__index=methods})
 frames[#frames+1]=f;if name then named[name]=f end;return f
end
UIParent=CreateFrame('Frame','UIParent')
function GetTime()return now end
function UnitIsDeadOrGhost()return dead end
function GetSpellTexture()return 'icon'end
function GetCVarBool()return sfxEnabled~=false end
function IsAddOnLoaded()return addonLoaded or false end
function PlaySoundFile(...)sounds[#sounds+1]={'file',n=select('#',...),...};return true,777 end
function PlaySound(...)sounds[#sounds+1]={'kit',n=select('#',...),...};return true,888 end
function fireEvent(...)events[#events+1]={n=select('#',...),...}end
function pformat(...)return string.format(...)end
local tinsert,tsort,tconcat=table.insert,table.sort,table.concat
local L={BAD='Bad',GENERIC_WARNING_OTHERS='others',GENERIC_WARNING_OTHERS2='%d others',MOVE_SPECIAL_WARNING_TEXT='Warning'}
local CL={UNKNOWN='Unknown'};local playerName='Player';local SWFilterDisabled=14;local voiceSessionDisabled=false
local standardFont='font';local RAID_CLASS_COLORS={}
local dbmIsEnabled,forceDisabled=true,false
AceTimer={ScheduleRepeatingTimer=function(self,fn,interval)local t={fn=fn,interval=interval};fontTimers[#fontTimers+1]=t;return t end,CancelTimer=function(self,t)t.cancelled=true end}
DBMScheduler={Schedule=function(self,...)scheduled[#scheduled+1]={n=select('#',...),...};return {}end,
 Unschedule=function(self,...)unscheduled[#unscheduled+1]={n=select('#',...),...}end,ScheduleCountdown=function()end}
bossModPrototype={};function bossModPrototype:IsEasyDungeon()return false end
function bossModPrototype:IsTank()return true end
function bossModPrototype:Unschedule()self.unscheduled=true end
function bossModPrototype:AddSpecialWarningOption(name,default)self.Options[name]=default end
function bossModPrototype:AddMsg()end
function DBM:IsTrivial()return trivial or false end
function DBM:Debug()end
function DBM:AddMsg()end
function DBM:UnitBuff()return nil end
function DBM:GetRaidClass()return 'UNKNOWN',0 end
function DBM:GetShortServerName(v)return v end
function DBM:ValidateSound(path)return validSound~=false end
function Tick(delta)
 now=now+delta;for _,f in ipairs(frames)do if f.shown and f.scripts.OnUpdate then f.scripts.OnUpdate(f,delta)end end
end
function Defaults()
 DBM.Options={SpecialWarningDuration2=1.5,SpecialWarningFontCol={1,.7,0},SpecialWarningIcon=false,
  DontPlayTrivialSpecialWarningSound=true,RaidWarningSound='Sound\\Doodad\\Bell.wav',
  SpecialWarningSound='one.wav',SpecialWarningSound2='two.wav',SpecialWarningSound3='three.wav',SpecialWarningSound4='four.wav',SpecialWarningSound5='five.wav',
  ChosenVoicePack2='None',UseSoundChannel='Master'}
 for i=1,5 do DBM.Options['SpecialWarningFlash'..i]=true;DBM.Options['SpecialWarningFlashCol'..i]={i/5,0,1};DBM.Options['SpecialWarningFlashDura'..i]=.4;DBM.Options['SpecialWarningFlashAlph'..i]=.3;DBM.Options['SpecialWarningFlashCount'..i]=1;DBM.Options['VPReplacesSA'..i]=true end
end
Defaults()
'''


def section(source, start, end):
    first = source.index(start)
    return source[first:source.index(end, first)]


def runtime(kind, service=True, flash_transform=None, service_transform=None):
    core = (ROOT / 'DBM-Core/DBM-Core.lua').read_text('utf-8-sig')
    flash = (ROOT / 'DBM-Core/DBM-Flash.lua').read_text('utf-8-sig')
    helper = (ROOT / 'DBM-Core/modules/WrathWarnings.lua').read_text('utf-8-sig')
    lua = kind(unpack_returned_tuples=True)
    # Keep the actual warning block's local host values in the same lexical scope.
    blocks = section(core, 'do\n\tlocal frame = CreateFrame("Frame", "DBMSpecialWarning"', '--------------------\n--  Timer Object')
    blocks += '\n' + section(core, '\tlocal function playSoundFile(self,', '\n--Handle new spell name requesting')[:-4]
    blocks += '\n' + section(core, 'function bossModPrototype:Stop()', 'function bossModPrototype:SetUsedIcons')
    blocks += '\n' + section(core, 'function bossModPrototype:DisableMod()', 'function bossModPrototype:Stop()')
    blocks += '\n' + section(core, 'function DBM:Disable(forceDisable)', 'function DBM:Enable()')
    blocks += '\n' + section(core, 'function DBM:AntiSpam(time, id)', 'function DBM:InCombat()')
    blocks += '\n' + section(core, 'function DBM:GetSpellName(spellId)', 'function DBM:UnitAura(')
    blocks += '\n' + section(core, 'local FlashWindow = FlashWindow', 'do\n\t--Search Tags: iconto')
    blocks += '''
function NewMod(id)
 return setmetatable({id=id,Options={},localization={warnings=setmetatable({},{__index=function(_,k)return k end})},specwarns={},timers={}},{__index=bossModPrototype})
end
Mod=NewMod('Audit')
function NewWarning(number,voice,mod)return (mod or Mod):NewSpecialWarning('Danger %s',true,false,nil,number or 3,voice)end
'''
    prefix = 'local _, private = ...\nPrivate = private\n' + HOST
    # Load the pre-core helper as the TOC would; it must not allocate UI objects.
    lua.execute('Private = {}')
    loader = lua.eval('function(code, private) return assert(loadstring(code))("DBM-Core", private) end')
    loader((ROOT / 'DBM-Core/modules/Metadata.lua').read_text('utf-8-sig'), lua.globals().Private)
    if service:
        loader(service_transform(helper) if service_transform else helper, lua.globals().Private)
    source = prefix + '\n' + (flash_transform(flash) if flash_transform else flash) + '\n' + blocks
    loader(source, lua.globals().Private)
    return lua
