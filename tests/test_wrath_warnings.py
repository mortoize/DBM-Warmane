"""Actual-source warning effects; execute with Lua5.1 and LuaJIT, including ZIP roots."""
import argparse
import os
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
from wrath_warnings_fixture import ROOT, runtime


class WarningCases:
    def vm(self, **kwargs):
        return runtime(self.engine, **kwargs)

    def test_native_soundkit_channel_duplicate_policy_and_file_priority(self):
        self.check('''nativeSounds={};C_Sound={PlaySound=function(...)nativeSounds[#nativeSounds+1]={n=select('#',...),...}end};DBM:PlaySound(12345,true);assert(#nativeSounds==1 and #sounds==0 and nativeSounds[1][2]=='Master'and nativeSounds[1][3]==false and nativeSounds[1][4]==false and nativeSounds[1].n==4);DBM.Options.UseSoundChannel='SFX';DBM:PlaySound(12346);assert(nativeSounds[2][2]=='SFX');DBM:PlaySound(850,true);assert(#nativeSounds==2 and #sounds==1 and sounds[1][1]=='file');assert(#events==3)''')

    def test_native_sound_fault_no_same_request_retry_late_and_recovery(self):
        self.check('''soundCalls=0;C_Sound={PlaySound=function()soundCalls=soundCalls+1;error('after possible effect')end};DBM:PlaySound(12345);assert(soundCalls==1 and #sounds==0);DBM:PlaySound(12345);assert(soundCalls==1 and #sounds==1);C_Sound.PlaySound=function()soundCalls=soundCalls+1 end;DBM:PlaySound(12345);assert(soundCalls==2 and #sounds==1);C_Sound=nil;DBM:PlaySound(12345);assert(#sounds==2);C_Sound={PlaySound=function()soundCalls=soundCalls+1;return false end};DBM:PlaySound(12345);assert(soundCalls==3 and #sounds==2)''')

    def test_partial_sound_and_existing_silent_filters(self):
        self.check('''C_Sound={PlaySound=true};DBM:PlaySound(12345);assert(#sounds==1);C_Sound.PlaySound=function()error('silent request reached native')end;DBM.Options.SilentMode=true;DBM:PlaySound(12345);assert(#sounds==1);DBM.Options.SilentMode=false;DBM:PlaySound('');DBM:PlaySound('None');assert(#sounds==1)''')

    def test_owned_border_native_solid_and_reduced_motion_lifecycle(self):
        self.check('''assert(DBM.Flash:SetStyle('border',true));local w=NewWarning();local token=Private.WrathWarnings:ShowFlash(w,0,.4,.8,1,.2,0);assert(#textures==4 and nativeColorCalls==4 and named.DBMFlash.alpha==1 and named.DBMFlash.color[4]==0);for _,t in ipairs(textures)do assert(t.shown and t.solid[1]==0 and t.solid[4]==.2)end;Tick(.5);assert(named.DBMFlash.alpha==1);Tick(.5);assert(not DBM.Flash:IsShown());assert(not DBM.Flash:HideOwned(token));DBM.Flash:Show(1,0,0,1,.2,1);Tick(1);assert(named.DBMFlash.alpha==1);Tick(1);assert(not DBM.Flash:IsShown());assert(DBM.Flash:SetStyle('fullscreen'));DBM.Flash:Show();assert(named.DBMFlash.alpha==0 and named.DBMFlash.color[4]==.3);for _,t in ipairs(textures)do assert(not t.shown)end''')

    def test_border_legacy_widget_fault_and_no_double_frame_or_timer(self):
        self.check('''DBM.Flash:SetStyle('border');DBM.Flash:Show();for _,t in ipairs(textures)do t.SetColorTexture=false end;DBM.Flash:Show(1,0,0,.4,.3,0);assert(#textures==4 and textures[1].texture=='Interface\\\\Buttons\\\\WHITE8X8'and textures[1].vertex[4]==.3);for _,t in ipairs(textures)do t.SetColorTexture=function()error('owned texture fault')end end;DBM.Flash:Show(.2,.3,.4,.4,.25);assert(textures[1].vertex[1]==.2 and textures[1].vertex[4]==.25);for _,t in ipairs(textures)do t.SetColorTexture=function(self,...)self.solid={...}end end;DBM.Flash:Show(.8,.7,.6,.4,.5);assert(textures[1].solid[1]==.8 and textures[1].solid[4]==.5);for _,v in ipairs(textures[1].vertex)do assert(v==1)end;assert(not DBM.Flash:SetStyle('unknown')and not DBM.Flash:SetStyle('border',1));DBM.Flash:Hide();assert(not DBM.Flash:IsShown())''')

    def check(self, code, **kwargs):
        lua = self.vm(**kwargs)
        lua.execute(code)
        return lua

    def test_initial_restart_and_hide_reset_alpha(self):
        self.check('''DBM.Flash:Show();assert(named.DBMFlash.alpha==0);Tick(.1);assert(named.DBMFlash.alpha==.75)
DBM.Flash:Show(0,0,1,.4,.5,0);assert(named.DBMFlash.alpha==0);Tick(.1);DBM.Flash:Hide();assert(named.DBMFlash.alpha==0)
DBM.Flash:Show();assert(named.DBMFlash.alpha==0)''')

    def test_exact_parabola_duration_and_finish_cleanup(self):
        self.check('''local w=NewWarning();local token=Private.WrathWarnings:ShowFlash(w,1,0,0,1,.3,0)
Tick(.25);assert(named.DBMFlash.alpha==.75);Tick(.25);assert(named.DBMFlash.alpha==1)
Tick(.25);assert(named.DBMFlash.alpha==.75);Tick(.25);assert(not DBM.Flash:IsShown()and named.DBMFlash.alpha==0)
assert(not DBM.Flash:HideOwned(token))''')

    def test_repeat_remains_additional_cycles(self):
        self.check('''DBM.Flash:Show(1,0,0,.4,.3,2)
Tick(.4);assert(DBM.Flash:IsShown()and named.DBMFlash.alpha==0)
Tick(.4);assert(DBM.Flash:IsShown());Tick(.4);assert(not DBM.Flash:IsShown())''')

    def test_frame_stall_preserves_discarded_overshoot(self):
        self.check('''DBM.Flash:Show(1,0,0,.4,.3,2);Tick(2);assert(DBM.Flash:IsShown()and named.DBMFlash.alpha==0)
Tick(.4);assert(DBM.Flash:IsShown());Tick(.4);assert(not DBM.Flash:IsShown())''')

    def test_public_zero_values_and_no_return_abi(self):
        self.check('''assert(select('#',DBM.Flash:Show(0,0,0,0,0,1))==0)
assert(named.DBMFlash.color[1]==0 and named.DBMFlash.color[4]==0)
Tick(0);assert(DBM.Flash:IsShown());Tick(0);assert(not DBM.Flash:IsShown())
assert(select('#',DBM.Flash:Hide())==0)''')

    def test_real_constructor_text_sound_callback_and_owned_flash(self):
        self.check('''local w=NewWarning(3);w:Show('Player')
assert(w._wrathFlashToken and w._wrathFlashToken.warning==w and w._wrathFlashToken.mod==Mod)
assert(named.DBMSpecialWarning1.text=='Danger Player'and DBM.Flash:IsShown()and named.DBMFlash.alpha==0)
assert(sounds[1][1]=='file'and sounds[1][2]=='three.wav'and sounds[1].n==1)
assert(events[1][1]=='DBM_Announce'and events[1][7]==true and events[2][1]=='DBM_PlaySound')''')

    def test_cancel_stops_only_current_warning(self):
        self.check('''local a,b=NewWarning(),NewWarning();a:Show('A');b:Show('B');a:Cancel()
assert(DBM.Flash:IsShown()and a._wrathFlashToken==nil);b:Cancel()
assert(not DBM.Flash:IsShown()and named.DBMFlash.alpha==0 and #unscheduled==2 and #sounds==2)''')

    def test_module_stop_does_not_stop_foreign_module(self):
        self.check('''local other=NewMod('Other');NewWarning(3,nil,Mod):Show('A');NewWarning(1,nil,other):Show('B')
Mod:Stop();assert(Mod.unscheduled and DBM.Flash:IsShown());other:Stop();assert(other.unscheduled and not DBM.Flash:IsShown())''')

    def test_last_writer_profile1_can_replace_profile5(self):
        self.check('''local a,b=NewWarning(5),NewWarning(1);a:Show('A');Tick(.1);b:Show('B')
assert(DBM.Flash:IsShown()and named.DBMFlash.color[1]==.2 and named.DBMFlash.alpha==0)
a:Cancel();assert(DBM.Flash:IsShown())''')

    def test_note_profile5_is_not_severity_or_different_owner(self):
        self.check('''local w=NewWarning(1);w.option='W';Mod.Options.W=true;Mod.Options.WSWNote='Player';DBM.Options.SWarnNameInNote=true
w:Show('A');assert(named.DBMFlash.color[1]==1 and w._wrathFlashToken.warning==w)
assert(named.DBMSpecialWarning1.text=='Danger A (Player)'and sounds[1][2]=='five.wav');w:Cancel();assert(not DBM.Flash:IsShown())''')

    def test_disabled_note_profile5_does_not_fall_back_to_base_profile(self):
        self.check('''local w=NewWarning(1);w.option='W';Mod.Options.W=true;Mod.Options.WSWNote='Player';DBM.Options.SWarnNameInNote=true
DBM.Options.SpecialWarningFlash5=false;w:Show('A');assert(not DBM.Flash:IsShown()and w._wrathFlashToken==nil)
assert(named.DBMSpecialWarning1.text=='Danger A (Player)'and sounds[1][2]=='five.wav')''')

    def test_same_warning_replacement_rejects_stale_token(self):
        self.check('''local w=NewWarning();w:Show('A');local old=w._wrathFlashToken;w:Show('B');local current=w._wrathFlashToken
assert(old~=current and current.generation>old.generation);assert(not DBM.Flash:HideOwned(old))
assert(DBM.Flash:IsShown());w:Cancel();assert(not DBM.Flash:IsShown())''')

    def test_nested_actual_announce_replacement_survives_old_cancel(self):
        self.check('''local a,b=NewWarning(3),NewWarning(1);local original=fireEvent;local nested=false
fireEvent=function(kind,...)original(kind,...);if kind=='DBM_Announce'and not nested then nested=true;b:Show('B');a:Cancel()end end
a:Show('A');assert(a._wrathFlashToken==nil and b._wrathFlashToken and DBM.Flash:IsShown()and named.DBMFlash.color[1]==.2)
b:Cancel();assert(not DBM.Flash:IsShown())''')

    def test_hide_callback_new_owner_is_not_cleared_after_reentrancy(self):
        self.check('''local a,b=NewWarning(3),NewWarning(1);a:Show('A');local oldHide=named.DBMFlash.Hide;local nested=false
named.DBMFlash.Hide=function(frame)oldHide(frame);if not nested then nested=true;b:Show('B');Tick(.1)end end
a:Cancel();assert(DBM.Flash:IsShown()and b._wrathFlashToken and named.DBMFlash.color[1]==.2 and named.DBMFlash.alpha==.75)
a:Cancel();assert(DBM.Flash:IsShown());b:Cancel();assert(not DBM.Flash:IsShown())''')

    def test_actual_global_disable_cleans_only_owned_active_flash(self):
        self.check('''local w=NewWarning();w:Show('A');local old=w._wrathFlashToken;Tick(.1);DBM:Disable(true)
assert(Private.dbmIsEnabled==false and #unscheduled==1 and not DBM.Flash:IsShown()and named.DBMFlash.alpha==0)
assert(not DBM.Flash:HideOwned(old))''')

    def test_actual_global_disable_keeps_unowned_public_flash(self):
        self.check('''DBM.Flash:Show();Tick(.1);DBM:Disable()
assert(Private.dbmIsEnabled==false and DBM.Flash:IsShown()and named.DBMFlash.alpha==.75)''')

    def test_actual_global_disable_partial_helper_and_recovery(self):
        self.check('''local original=Private.WrathWarnings.DisableFlash;Private.WrathWarnings.DisableFlash=false
local w=NewWarning();w:Show('A');DBM:Disable();assert(Private.dbmIsEnabled==false and DBM.Flash:IsShown())
Private.WrathWarnings.DisableFlash=original;DBM:Disable();assert(not DBM.Flash:IsShown())''')

    def test_actual_module_disable_keeps_foreign_owner(self):
        self.check('''local other=NewMod('Other');NewWarning(3,nil,other):Show('A')
Mod:DisableMod();assert(Mod.Options.Enabled==false and DBM.Flash:IsShown())
other:DisableMod();assert(other.Options.Enabled==false and not DBM.Flash:IsShown())''')

    def test_actual_global_disable_does_not_revive_owned_flash_in_hide_callback(self):
        self.check('''local a,b=NewWarning(3),NewWarning(1);a:Show('A');local oldHide=named.DBMFlash.Hide;local nested=false
named.DBMFlash.Hide=function(frame)oldHide(frame);if not nested then nested=true;b:Show('B')end end
DBM:Disable();assert(not DBM.Flash:IsShown()and b._wrathFlashToken==nil and named.DBMFlash.alpha==0)''')

    def test_actual_global_disable_keeps_reentrant_public_flash_and_alpha(self):
        self.check('''NewWarning():Show('A');local oldHide=named.DBMFlash.Hide;local nested=false
named.DBMFlash.Hide=function(frame)oldHide(frame);if not nested then nested=true;DBM.Flash:Show(0,1,0,.4,.3,0);Tick(.1)end end
DBM:Disable();assert(DBM.Flash:IsShown()and named.DBMFlash.color[2]==1 and named.DBMFlash.alpha==.75)
assert(not Private.WrathWarnings:DisableFlash()and DBM.Flash:IsShown())''')

    def test_disable_cleanup_error_does_not_latch_reentrancy_guard(self):
        self.check('''local original=DBM.Flash.HideOwnedActive;DBM.Flash.HideOwnedActive=function()error('fixture hide failure')end
assert(not pcall(DBM.Disable,DBM));DBM.Flash.HideOwnedActive=original
local w=NewWarning();w:Show('A');assert(w._wrathFlashToken and DBM.Flash:IsShown())''')

    def test_mutated_generation_is_not_an_owned_cancel(self):
        self.check('''local w=NewWarning();w:Show('A');local token=w._wrathFlashToken;token.generation=token.generation+1
assert(not DBM.Flash:HideOwned(token)and DBM.Flash:IsShown());Mod:Stop();assert(not DBM.Flash:IsShown())''')

    def test_legacy_unowned_replacement_survives_old_warning_cancel(self):
        self.check('''local w=NewWarning();w:Show('A');DBM.Flash:Show(0,1,0,.4,.2,0)
w:Cancel();Mod:Stop();assert(DBM.Flash:IsShown()and named.DBMFlash.color[2]==1)
assert(not DBM.Flash:HideOwned(nil)and not DBM.Flash:HideModule(nil));DBM.Flash:Hide();assert(not DBM.Flash:IsShown())''')

    def test_unrelated_warning_cancel_does_not_hide_unowned(self):
        self.check('''DBM.Flash:Show();NewWarning():Cancel();assert(DBM.Flash:IsShown())''')

    def test_all_disabled_and_role_filters_do_not_allocate_token(self):
        self.check('''local w=NewWarning();DBM.Options.DontPlaySpecialWarningSound=true;DBM.Options.DontShowSpecialWarningFlash=true;DBM.Options.DontShowSpecialWarningText=true
w:Show('A');assert(w._wrathFlashToken==nil and not DBM.Flash:IsShown()and #events==0)
Defaults();DBM.Options.SpamSpecRoleinterrupt=true;w.announceType='interrupt';w:Show('B')
assert(w._wrathFlashToken==nil and not DBM.Flash:IsShown()and #events==0)''')

    def test_flash_disabled_keeps_text_sound_and_no_token(self):
        self.check('''DBM.Options.DontShowSpecialWarningFlash=true;local w=NewWarning();w:Show('A')
assert(not DBM.Flash:IsShown()and w._wrathFlashToken==nil and #sounds==1 and named.DBMSpecialWarning1.text=='Danger A')''')

    def test_filtered_new_warning_does_not_modify_another_active_owner(self):
        self.check('''local a,b=NewWarning(),NewWarning();a:Show('A');Tick(.1);local token=a._wrathFlashToken
DBM.Options.SpamSpecRoleinterrupt=true;b.announceType='interrupt';b:Show('B');b:Cancel()
assert(b._wrathFlashToken==nil and a._wrathFlashToken==token and DBM.Flash:IsShown()and named.DBMFlash.alpha==.75)''')

    def test_dead_filter_retains_text_and_sound_without_flash(self):
        self.check('''dead=true;local w=NewWarning();w:Show('A');assert(not DBM.Flash:IsShown()and w._wrathFlashToken==nil)
assert(named.DBMSpecialWarning1.text=='Danger A'and #sounds==1)''')

    def test_vp_replacement_keeps_flash_callback_and_ownership(self):
        self.check('''DBM.Options.ChosenVoicePack2='Test';local w=NewWarning(3,2);w:Show('A')
assert(w._wrathFlashToken and DBM.Flash:IsShown()and #sounds==0 and events[#events][1]=='DBM_Announce')''')

    def test_repeat_profile_count_used_by_real_constructor(self):
        self.check('''DBM.Options.SpecialWarningFlashCount3=3;local w=NewWarning(3);w:Show('A')
Tick(.4);assert(DBM.Flash:IsShown());Tick(.4);assert(DBM.Flash:IsShown());Tick(.4);assert(not DBM.Flash:IsShown())''')

    def test_missing_service_keeps_original_warning_and_cancel_abi(self):
        self.check('''local w=NewWarning();w:Show('A');assert(w._wrathFlashToken==nil and DBM.Flash:IsShown())
w:Cancel();Mod:Stop();assert(DBM.Flash:IsShown()and #unscheduled==1 and Mod.unscheduled and #sounds==1)''', service=False)

    def test_partial_warning_service_keeps_original_show(self):
        self.check('''Private.WrathWarnings.ShowFlash=false;local w=NewWarning();w:Show('A')
assert(w._wrathFlashToken==nil and DBM.Flash:IsShown()and #sounds==1)''')

    def test_two_text_rows_and_existing_sound_path_are_unchanged(self):
        self.check('''NewWarning():Show('A');NewWarning():Show('B');NewWarning():Show('C')
assert(named.DBMSpecialWarning1.text=='Danger B'and named.DBMSpecialWarning2.text=='Danger C'and #fontTimers==2)
local out=DBM:PlaySoundFile('voice.ogg',true);assert(out==nil and sounds[4].n==1)
DBM.Options.SilentMode=true;DBM:PlaySoundFile('silent.ogg');assert(#sounds==4)''')

    def test_cancel_voice_does_not_cancel_its_visual_channel(self):
        self.check('''DBM.Options.ChosenVoicePack2='Test';local w=NewWarning(3,2);w:Show('A');w:CancelVoice()
assert(DBM.Flash:IsShown()and #unscheduled==1);w:Cancel();w:Cancel();assert(not DBM.Flash:IsShown()and #unscheduled==3)''')

    def test_no_new_tts_or_soundkit_output_when_apis_present(self):
        self.check('''C_VoiceChat={SpeakText=function()error('unexpected TTS')end};C_Sound={PlaySound=function()error('unexpected channel replacement')end}
local w=NewWarning();w:Show('A');assert(sounds[1][1]=='file'and sounds[1].n==1);w:Cancel();assert(not DBM.Flash:IsShown())''')

    def test_taskbar_native_first_zero_return_is_final(self):
        self.check('''now=6;nativeCalls,legacyCalls=0,0;FlashClientIcon=function(...)nativeCalls=nativeCalls+1;assert(select('#',...)==0)end
FlashWindow=function()legacyCalls=legacyCalls+1 end;assert(select('#',DBM:FlashClientIcon())==0)
assert(nativeCalls==1 and legacyCalls==0);now=12;DBM:FlashClientIcon();assert(nativeCalls==2 and legacyCalls==0)''')

    def test_taskbar_return_values_never_trigger_legacy_retry(self):
        self.check('''local legacy,native,value=0,0,nil;FlashWindow=function()legacy=legacy+1 end
FlashClientIcon=function()native=native+1;return value end
for i,v in ipairs({false,true,0,'unexpected'})do now=i*6;value=v;DBM:FlashClientIcon()end
assert(legacy==0 and native==4)''')

    def test_taskbar_briefly_is_only_forwarded_to_native(self):
        self.check('''now=6;FlashClientIcon=function(v)assert(v==false)end;DBM:FlashClientIcon(nil,false)
now=12;FlashClientIcon=nil;FlashWindow=function(...)assert(select('#',...)==0)end;DBM:FlashClientIcon(nil,true)''')

    def test_taskbar_native_error_after_effect_does_not_retry(self):
        self.check('''now=6;nativeCalls,legacyCalls=0,0;FlashClientIcon=function()nativeCalls=nativeCalls+1;error('after visible side effect')end
FlashWindow=function()legacyCalls=legacyCalls+1 end;assert(pcall(DBM.FlashClientIcon,DBM));assert(nativeCalls==1 and legacyCalls==0)''')

    def test_taskbar_partial_scalar_absent_and_late_recovery(self):
        self.check('''now=6;FlashClientIcon=true;FlashWindow=false;DBM:FlashClientIcon();assert(DBM.lastAntiSpamFLASH==nil)
legacyCalls=0;FlashWindow=function()legacyCalls=legacyCalls+1 end;DBM:FlashClientIcon();assert(legacyCalls==1)
now=12;nativeCalls=0;FlashClientIcon=function()nativeCalls=nativeCalls+1 end;DBM:FlashClientIcon();assert(nativeCalls==1 and legacyCalls==1)
now=18;FlashClientIcon=nil;DBM:FlashClientIcon();assert(legacyCalls==2)''')

    def test_taskbar_legacy_throw_and_repair_same_function_slot(self):
        self.check('''now=6;FlashWindow=function()error('legacy failure')end;assert(pcall(DBM.FlashClientIcon,DBM))
now=12;local n=0;FlashWindow=function()n=n+1 end;DBM:FlashClientIcon();assert(n==1)''')

    def test_taskbar_failed_callable_uses_later_legacy_until_explicit_reset(self):
        self.check('''local failing=true;nativeCalls,legacyCalls=0,0;FlashClientIcon=function()nativeCalls=nativeCalls+1;if failing then error('transient')end end
local original=FlashClientIcon;FlashWindow=function()legacyCalls=legacyCalls+1 end;now=6;DBM:FlashClientIcon()
assert(nativeCalls==1 and legacyCalls==0);now=7;DBM:FlashClientIcon();assert(nativeCalls==1 and legacyCalls==0)
failing=false;now=12;DBM:FlashClientIcon();assert(FlashClientIcon==original and nativeCalls==1 and legacyCalls==1)
Private.WrathWarnings:ResetTaskbarProvider();now=18;DBM:FlashClientIcon();assert(nativeCalls==2 and legacyCalls==1)''')

    def test_taskbar_new_native_reference_clears_failed_reference(self):
        self.check('''nativeCalls,legacyCalls=0,0;FlashClientIcon=function()nativeCalls=nativeCalls+1;error('bad native')end
FlashWindow=function()legacyCalls=legacyCalls+1 end;now=6;DBM:FlashClientIcon()
FlashClientIcon=function()nativeCalls=nativeCalls+1 end;now=12;DBM:FlashClientIcon();assert(nativeCalls==2 and legacyCalls==0)''')

    def test_taskbar_observed_absence_allows_same_reference_after_repair(self):
        self.check('''local failing=true;nativeCalls,legacyCalls=0,0;local provider=function()nativeCalls=nativeCalls+1;if failing then error('bad native')end end
FlashClientIcon=provider;FlashWindow=function()legacyCalls=legacyCalls+1 end;now=6;DBM:FlashClientIcon()
FlashClientIcon=nil;now=12;DBM:FlashClientIcon();assert(nativeCalls==1 and legacyCalls==1)
failing=false;FlashClientIcon=provider;now=18;DBM:FlashClientIcon();assert(nativeCalls==2 and legacyCalls==1)''')

    def test_taskbar_antispam_and_addon_cooperation_preserved(self):
        self.check('''now=6;calls=0;FlashClientIcon=function()calls=calls+1 end;DBM:FlashClientIcon();assert(calls==1)
now=11;DBM:FlashClientIcon();assert(calls==1);now=11.01;DBM:FlashClientIcon();assert(calls==2)
addonLoaded=true;now=18;DBM:FlashClientIcon(true);assert(calls==2);DBM:FlashClientIcon(false);assert(calls==3)''')

    def test_original_taskbar_focus_policy_is_not_changed(self):
        self.check('''now=6;calls=0;FlashWindow=function()calls=calls+1 end
IsWindowFocused=function()error('new focus query would alter original behavior')end;DBM:FlashClientIcon();assert(calls==1)
now=12;IsWindowFocused=function()return 1 end;DBM:FlashClientIcon();assert(calls==2)
now=18;IsWindowFocused=function()return nil end;DBM:FlashClientIcon();assert(calls==3)''')

    def test_helper_has_no_frame_timer_or_global_hook(self):
        lua = self.engine(unpack_returned_tuples=True)
        lua.execute('Private={};DBM={};function CreateFrame()error("helper frame")end;C_Timer=setmetatable({},{__index=function()error("helper timer")end});function hooksecurefunc()error("global hook")end')
        load = lua.eval('function(code)return assert(loadstring(code))("DBM-Core",Private)end')
        load((ROOT / 'DBM-Core/modules/WrathWarnings.lua').read_text('utf-8-sig'))
        lua.execute('assert(type(Private.WrathWarnings)=="table")')

    def test_selected_actual_toc_pre_core_bootstrap_works_without_dbm_global(self):
        toc = (ROOT / 'DBM-Core/DBM-Core.toc').read_text('utf-8-sig')
        entries = [v.strip().replace('\\', '/') for v in toc.splitlines() if v.strip() and not v.lstrip().startswith('#')]
        selected = ['modules/Modules.lua', 'WrathAPI.lua', 'modules/WrathWarnings.lua']
        self.assertEqual(1, entries.count('modules/WrathWarnings.lua'))
        self.assertLess(entries.index(selected[0]), entries.index(selected[1]))
        self.assertLess(entries.index(selected[1]), entries.index(selected[2]))
        self.assertLess(entries.index(selected[2]), entries.index('DBM-Core.lua'))
        lua = self.engine(unpack_returned_tuples=True)
        lua.execute('Private={};function CreateFrame()error("pre-core table allocated frame")end')
        load = lua.eval('function(code)return assert(loadstring(code))("DBM-Core",Private)end')
        for name in sorted(selected, key=entries.index):
            load((ROOT / 'DBM-Core' / name).read_text('utf-8-sig'))
        lua.execute('assert(DBM==nil and type(Private.WrathWarnings.ShowFlash)=="function"and type(Private.WrathAPI)=="table")')

    def test_present_private_method_false_return_is_not_a_fallback_request(self):
        self.check('''local calls=0;Private.WrathWarnings.ShowFlash=function()calls=calls+1;return false end
local w=NewWarning();w:Show('A');assert(calls==1 and not DBM.Flash:IsShown()and #sounds==1 and named.DBMSpecialWarning1.text=='Danger A')''')

    def test_hidden_idle_and_repeated_show_do_not_create_ui_objects(self):
        self.check('''local w=NewWarning();local n=#frames;for i=1,200 do w:Show('A');w:Cancel()end
assert(#frames==n and w._wrathFlashToken==nil);local alphaWrites=named.DBMFlash.alphaCalls
for i=1,2000 do Tick(.01)end;assert(named.DBMFlash.alphaCalls==alphaWrites)''')

    def test_red_control_missing_show_reset_is_detected(self):
        def mutate(source):
            old = '\tframe:SetAlpha(reducedMotion and 1 or 0)\n\tframe:Show()'
            self.assertIn(old, source)
            return source.replace(old, '\tframe:Show()', 1)
        with self.assertRaisesRegex(Exception, 'assertion failed'):
            self.check('DBM.Flash:Show();Tick(.1);DBM.Flash:Show();assert(named.DBMFlash.alpha==0)', flash_transform=mutate)

    def test_red_control_missing_generation_guard_is_detected(self):
        def mutate(source):
            old = 'owner.generation ~= activeGeneration'
            self.assertIn(old, source)
            return source.replace(old, 'false', 1)
        with self.assertRaisesRegex(Exception, 'assertion failed'):
            self.check('local w=NewWarning();w:Show("A");local t=w._wrathFlashToken;t.generation=t.generation+1;assert(not DBM.Flash:HideOwned(t))', flash_transform=mutate)

    def test_red_control_foreign_owner_cancel_is_detected(self):
        def mutate(source):
            self.assertIn('owner ~= activeOwner', source)
            return source.replace('owner ~= activeOwner', 'false', 1).replace('owner.generation ~= activeGeneration', 'false', 1)
        with self.assertRaisesRegex(Exception, 'assertion failed'):
            self.check('local a,b=NewWarning(),NewWarning();a:Show("A");b:Show("B");a:Cancel();assert(DBM.Flash:IsShown())', flash_transform=mutate)

    def test_red_control_native_retry_after_error_is_detected(self):
        def mutate(source):
            old = '\t\t\tok = pcall(native)'
            self.assertIn(old, source)
            return source.replace(old, '\t\t\tok=pcall(native);if not ok and type(legacy)=="function"then pcall(legacy)end', 1)
        with self.assertRaisesRegex(Exception, 'assertion failed'):
            self.check('now=6;local n=0;FlashClientIcon=function()error("after effect")end;FlashWindow=function()n=n+1 end;DBM:FlashClientIcon();assert(n==0)', service_transform=mutate)

    def test_red_control_missing_native_quarantine_is_detected(self):
        def mutate(source):
            old = 'if not ok then failedNative = native end'
            self.assertIn(old, source)
            return source.replace(old, '', 1)
        with self.assertRaisesRegex(Exception, 'assertion failed'):
            self.check('''local calls=0;FlashClientIcon=function()error('bad native')end;FlashWindow=function()calls=calls+1 end
now=6;DBM:FlashClientIcon();now=12;DBM:FlashClientIcon();assert(calls==1)''', service_transform=mutate)

    def test_red_control_old_hide_overwriting_reentrant_alpha_is_detected(self):
        def mutate(source):
            old = 'if not frame:IsShown() then\n\t\tframe:SetAlpha(0)'
            self.assertIn(old, source)
            return source.replace(old, 'if true then\n\t\tframe:SetAlpha(0)', 1)
        with self.assertRaisesRegex(Exception, 'assertion failed'):
            self.check('''local a,b=NewWarning(),NewWarning();a:Show('A');local old=named.DBMFlash.Hide;local nested=false
named.DBMFlash.Hide=function(frame)old(frame);if not nested then nested=true;b:Show('B');Tick(.1)end end
a:Cancel();assert(DBM.Flash:IsShown()and named.DBMFlash.alpha==.75)''', flash_transform=mutate)


class Lua51Warnings(WarningCases, unittest.TestCase):
    engine = Lua51


class LuaJITWarnings(WarningCases, unittest.TestCase):
    engine = LuaJIT


if __name__ == '__main__':
    unittest.main()
