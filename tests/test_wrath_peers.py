"""Actual peer handlers -> DBT/BossHealth/absorb ledger, with actual API1 helper.

Run directly with --root <extracted installer>, or DBM_TEST_ROOT. No game files,
private fixtures, network, automatic benchmark or simulated native speed claim.
"""
import argparse,sys,unittest
from pathlib import Path
import wrath_peers_fixture as f

PEERS=['spell','twins','kael','absorbs']

class PeerCases:
    def runtime(self,peer,with_provider=True):
        lua=f.runtime(self.engine)
        if with_provider:f.provider(lua)
        if peer=='spell':f.spell(lua)
        elif peer=='twins':f.shield(lua,'DBM-Coliseum/Twins.lua')
        elif peer=='kael':f.shield(lua,'DBM-TheEye/KaelThas.lua')
        elif peer=='absorbs':f.absorbs(lua);lua.execute('seedLedger()')
        lua.execute('nativeCalls=0;sharedCalls=0;facadeCalls=0')
        return lua

    def event(self,lua,peer):
        if peer=='spell':lua.execute("emit(peerFrame,'SPELL_CAST_SUCCESS',64205,'Event spell',2,nil,nil)")
        else:lua.execute("emit(peerFrame,'SWING_MISSED','ABSORB',80,nil,nil)")

    def assert_output(self,lua,peer):
        if peer=='spell':
            lua.execute("assert(#barCalls==1 and barCalls[1].n==5 and barCalls[1][1]==10 and barCalls[1][2]=='Divine Sacrifice: Caster -> Target' and barCalls[1][3]=='spell-icon' and barCalls[1][4]==nil and barCalls[1][5]==true and #messages==1)")
        elif peer=='twins':lua.execute("assert(hpGetter()==99);local lines=infoGetter();assert(lines.Boss=='99%')")
        elif peer=='kael':lua.execute('assert(hpGetter()==99)')
        elif peer=='absorbs':lua.execute('local total,effect=ledger();assert(total==220 and effect==220)')

    def test_complete_legacy_route_without_native_or_facade(self):
        for peer in PEERS:
            for provider in [False,True]:
                with self.subTest(peer=peer,provider=provider):
                    lua=self.runtime(peer,provider);self.event(lua,peer);self.assert_output(lua,peer)
                    lua.execute('assert(nativeCalls==0 and sharedCalls==0 and facadeCalls==0)')

    def test_valid_native_actual_helper_acceptance_and_trailing_nil(self):
        for peer in PEERS:
            with self.subTest(peer=peer):
                lua=self.runtime(peer);lua.execute('installNative()')
                self.event(lua,peer);self.assert_output(lua,peer)
                lua.execute("assert(nativeCalls==1 and sharedCalls==1 and facadeCalls==1);assert(facadeInput.n==current.n and sharedInput.n==current.n and current[current.n]==nil);local status,provider,record=helper:CaptureCombatLogEvent(unpack(current,1,current.n));assert(status=='ok' and provider=='native' and record.n==current.n)")

    def test_wrong_native_current_packet_fault_and_recovery_keep_raw_consumer(self):
        for peer in PEERS:
            for mode in ['throw','empty','scalar','stale','tail','wrong-dest','malformed','partial']:
                with self.subTest(peer=peer,mode=mode):
                    lua=self.runtime(peer);lua.globals().mode=mode;lua.execute('installNative()')
                    self.event(lua,peer);self.assert_output(lua,peer)
                    lua.execute('assert(nativeCalls==1 and facadeCalls==1 and sharedCalls==1)')

    def test_partial_or_incompatible_shared_metadata_is_legacy(self):
        defects=["helper.GetCombatLogEventInfo=nil","helper.GetCapability=false","helper.GetContractVersion=function()return 2 end","LibStub=nil","LibStub=setmetatable({},{__index=function()error('metadata')end})","LibStub.GetLibrary=function()error('lookup')end"]
        for peer in PEERS:
            for defect in defects:
                with self.subTest(peer=peer,defect=defect):
                    lua=self.runtime(peer);lua.execute('installNative();'+defect)
                    self.event(lua,peer);self.assert_output(lua,peer)
                    lua.execute('assert(nativeCalls==0 and facadeCalls==0)')

    def test_bad_shared_result_or_throw_falls_back_once(self):
        for peer in PEERS:
            for body in ["error('shared getter')","return false","return nil","return 1,2,3","local t=pack(...);t[6]='wrong';return unpack(t,1,t.n)"]:
                with self.subTest(peer=peer,body=body):
                    lua=self.runtime(peer);lua.execute('installNative();helper.GetCombatLogEventInfo=function(self,...) '+body+' end')
                    self.event(lua,peer);self.assert_output(lua,peer)
                    lua.execute('assert(facadeCalls==1 and nativeCalls==0)')

    def test_missing_partial_dbm_facade_keeps_independent_peers(self):
        for peer in PEERS:
            for defect in ['DBM.HasNativeCombatLog=nil','DBM.GetCombatLogEventInfo=false']:
                with self.subTest(peer=peer,defect=defect):
                    lua=self.runtime(peer);lua.execute('installNative();'+defect)
                    self.event(lua,peer);self.assert_output(lua,peer)
                    lua.execute('assert(nativeCalls==0 and facadeCalls==0)')

    def test_short_callback_never_uses_retained_latest_event(self):
        for peer in PEERS:
            with self.subTest(peer=peer):
                lua=self.runtime(peer);lua.execute("installNative();setEvent('SWING_MISSED','ABSORB',80);emitShort(peerFrame);assert(nativeCalls==0 and facadeCalls==0)")
                if peer=='spell':lua.execute('assert(#barCalls==0)')
                elif peer=='absorbs':lua.execute('assert(absorbs.UnitTotal(DEST)==300)')
                else:lua.execute('assert(hpGetter()==100)')

    def test_late_install_removal_failure_and_recovery_are_dynamic(self):
        lua=self.runtime('absorbs');lua.execute('''
emit(peerFrame,'SWING_MISSED','ABSORB',10);assert(absorbs.UnitTotal(DEST)==290 and nativeCalls==0)
installNative();emit(peerFrame,'SWING_MISSED','ABSORB',10);assert(absorbs.UnitTotal(DEST)==280 and nativeCalls==1)
mode='throw';emit(peerFrame,'SWING_MISSED','ABSORB',10);assert(absorbs.UnitTotal(DEST)==270 and nativeCalls==2)
mode='valid';emit(peerFrame,'SWING_MISSED','ABSORB',10);assert(absorbs.UnitTotal(DEST)==260 and nativeCalls==3)
CombatLogGetCurrentEventInfo=nil;emit(peerFrame,'SWING_MISSED','ABSORB',10);assert(absorbs.UnitTotal(DEST)==250 and nativeCalls==3)
installNative();emit(peerFrame,'SWING_MISSED','ABSORB',10);assert(absorbs.UnitTotal(DEST)==240 and nativeCalls==4)
''')

    def test_two_identical_callbacks_not_deduplicated(self):
        for peer in ['spell','absorbs']:
            lua=self.runtime(peer);lua.execute('installNative()');self.event(lua,peer);self.event(lua,peer)
            if peer=='spell':lua.execute('assert(#barCalls==2 and #messages==1)')
            else:lua.execute('assert(absorbs.UnitTotal(DEST)==140)')
            lua.execute('assert(nativeCalls==2 and sharedCalls==2)')

    def test_spell_cheap_filters_do_not_query_native(self):
        filters=["DBM_SpellTimers_Settings.enabled=false","inRaid=false","inPvp=true;DBM_SpellTimers_Settings.active_in_pvp=false","DBM.GetRaidUnitId=function()return nil end","DBM_SpellTimers_Settings.spells[1].enabled=false"]
        for setting in filters:
            lua=self.runtime('spell');lua.execute('installNative();'+setting);self.event(lua,'spell')
            lua.execute('assert(nativeCalls==0 and facadeCalls==0 and #barCalls==0)')
        lua=self.runtime('spell');lua.execute("installNative();emit(peerFrame,'SPELL_DAMAGE',64205,'Name',2,1);emit(peerFrame,'SPELL_CAST_SUCCESS',999,'Name',2);assert(nativeCalls==0 and #barCalls==0)")

    def test_spell_self_cast_and_percent_names_and_bg_cleanup(self):
        lua=self.runtime('spell');lua.execute("DBM_SpellTimers_Settings.spells[1].spell=34477;DBM_SpellTimers_Settings.spells[1].enabled=true;peerFrame.OnEvent(peerFrame,'ADDON_LOADED','DBM-SpellTimers');installNative();setEvent('SPELL_CAST_SUCCESS',34477,'Name',2);current[7]='Caster';peerFrame.OnEvent(peerFrame,'COMBAT_LOG_EVENT_UNFILTERED',unpack(current,1,current.n));assert(#barCalls==0 and nativeCalls==0)")
        lua=self.runtime('spell');lua.execute("installNative();apiName='Shield 100%';emit(peerFrame,'SPELL_CAST_SUCCESS',64205,'Name',2);peerFrame.OnEvent(peerFrame,'PLAYER_ENTERING_BATTLEGROUND');assert(barCalls[1][2]=='Shield 100%: Caster -> Target' and #cancelled==1)")

    def test_portal_duplicate_entries_one_normalization_and_old_pvp_contract(self):
        lua=self.runtime('spell');lua.execute("DBM_SpellTimers_Settings.active_in_pvp=false;inPvp=true;local p=DBM_SpellTimers_Settings.portal_horde;p[2]=p[1];installNative();emit(peerFrame,'SPELL_CREATE',53142,'Portal',64,nil);assert(#barCalls==2 and #messages==2 and nativeCalls==1 and sharedCalls==1)")

    def test_shield_event_filters_and_actual_amount_offsets(self):
        for peer in ['twins','kael']:
            lua=self.runtime(peer);lua.execute("installNative();emit(peerFrame,'SPELL_DAMAGE',123,'Spell',2,10);setEvent('SWING_MISSED','ABSORB',100);current[6]=SOURCE;peerFrame.OnEvent(peerFrame,'COMBAT_LOG_EVENT_UNFILTERED',unpack(current,1,current.n));assert(nativeCalls==0 and hpGetter()==100)")
            for event in ['RANGE_MISSED','SPELL_MISSED','SPELL_PERIODIC_MISSED']:
                lua=self.runtime(peer);lua.execute("installNative();emit(peerFrame,'"+event+"',123,'Spell',2,'ABSORB',8000,nil,nil);assert(hpGetter()=="+('95'if peer=='twins'else'90')+" and nativeCalls==1)")

    def test_absorbs_group_flag_filter_and_standalone_host(self):
        lua=self.runtime('absorbs');lua.execute("installNative();sourceFlags=0;destFlags=0;emit(peerFrame,'SWING_MISSED','ABSORB',80);assert(absorbs.UnitTotal(DEST)==300 and nativeCalls==0 and facadeCalls==0)")
        lua=self.runtime('absorbs',False);lua.execute("DBM=nil;installNative();emit(peerFrame,'SWING_MISSED','ABSORB',80);assert(absorbs.UnitTotal(DEST)==220 and nativeCalls==0)")

    def test_absorbs_real_ledger_swing_spell_environment_offsets(self):
        events=[('SWING_DAMAGE','0,0,1,0,0,50'),('SPELL_DAMAGE',"123,'Spell',4,0,0,0,0,0,50"),('RANGE_DAMAGE',"123,'Spell',4,0,0,0,0,0,50"),('SPELL_PERIODIC_DAMAGE',"123,'Spell',4,0,0,0,0,0,50"),('ENVIRONMENTAL_DAMAGE',"'FIRE',0,0,0,0,0,50"),('SPELL_MISSED',"123,'Spell',4,'ABSORB',50"),('RANGE_MISSED',"123,'Spell',4,'ABSORB',50"),('SPELL_PERIODIC_MISSED',"123,'Spell',4,'ABSORB',50")]
        for native in [False,True]:
            for event,tail in events:
                with self.subTest(native=native,event=event):
                    lua=self.runtime('absorbs')
                    if native:lua.execute('installNative()')
                    lua.execute("emit(peerFrame,'"+event+"',"+tail+",nil,nil);assert(absorbs.UnitTotal(DEST)==250 and absorbs.UnitEffect(DEST,4077)==250)")

    def test_absorbs_actual_refresh_remove_heal_and_crit_consumers(self):
        lua=self.runtime('absorbs');lua.execute('''
installNative();emit(peerFrame,'SWING_MISSED','ABSORB',50);assert(absorbs.UnitTotal(DEST)==250)
emit(peerFrame,'SPELL_AURA_REFRESH',4077,'Ice Deflector',1,'BUFF');assert(absorbs.UnitTotal(DEST)==300)
emit(peerFrame,'SPELL_AURA_REMOVED',4077,'Ice Deflector',1,'BUFF');assert(absorbs.UnitTotal(DEST)==0)
absorbs.Core.CombatTriggers.OnHeal[SOURCE]=function(...)heal=pack(...)end
absorbs.Core.CombatTriggers.OnHealCrit[SOURCE]=function(...)crit=pack(...)end
emit(peerFrame,'SPELL_AURA_APPLIED',66237,'Incinerate Flesh',4,'DEBUFF')
emit(peerFrame,'SPELL_HEAL',123,'Heal',2,100,15,20,true,nil)
assert(absorbs.Core.GUIDtoAbsorbHealSpells[DEST]==29980 and heal[6]==100 and heal[7]==15 and crit[6]==100)
emit(peerFrame,'SPELL_AURA_REMOVED',66237,'Incinerate Flesh',4,'DEBUFF');assert(absorbs.Core.GUIDtoAbsorbHealSpells[DEST]==nil)
''')

    def test_existing_unitdispatch_overlay_keeps_full_ledger_guid_guard(self):
        lua=self.runtime('absorbs');lua.execute("assert(absorbs.MortoizeUnitDispatchFix.revision=='2026.12.05.1' and absorbs.MortoizeUnitDispatchFix.IsCurrent());installNative();emit(peerFrame,'SPELL_AURA_APPLIED',70845,'Stoicism',1,'BUFF');assert(healthCalls==1 and absorbs.UnitEffect(DEST,70845)==2000)")
        lua=self.runtime('absorbs');lua.execute("installNative();setEvent('SPELL_AURA_APPLIED',70845,'Stoicism',1,'BUFF');local old=DEST;DEST='0x0000000000000009';peerFrame.OnEvent(peerFrame,'COMBAT_LOG_EVENT_UNFILTERED',unpack(current,1,current.n));assert(healthCalls==0 and absorbs.UnitEffect(old,70845)==0)")

    def test_three_independent_consumers_share_library_without_sharing_event_state(self):
        lua=f.runtime(self.engine);f.provider(lua);f.shield(lua,'DBM-Coliseum/Twins.lua');lua.execute('twinsFrame=peerFrame;twinsHP=hpGetter')
        f.shield(lua,'DBM-TheEye/KaelThas.lua');lua.execute('kaelFrame=peerFrame;kaelHP=hpGetter')
        f.absorbs(lua);lua.execute("seedLedger();installNative();setEvent('SWING_MISSED','ABSORB',80,nil);for _,frame in ipairs({twinsFrame,kaelFrame,peerFrame})do frame.OnEvent(frame,'COMBAT_LOG_EVENT_UNFILTERED',unpack(current,1,current.n))end;assert(nativeCalls==3 and twinsHP()==99 and kaelHP()==99 and absorbs.UnitTotal(DEST)==220)")

    def test_spell_to_actual_dbt_creation_update_reuse_and_cancel(self):
        for mode in ['legacy','valid','throw','malformed','stale']:
            with self.subTest(mode=mode):
                lua=self.runtime('spell');f.dbt_consumer(lua)
                if mode!='legacy':lua.globals().mode=mode;lua.execute('installNative()')
                self.event(lua,'spell')
                lua.execute("local id='Divine Sacrifice: Caster -> Target';local b=DBT:GetBar(id);assert(DBT.numBars==1 and b.timer==10 and b.totalTime==10 and b.small==true and b.paused==nil);assert(PeerDBTBar1BarName.text==id and PeerDBTBar1BarIcon1.texture=='spell-icon');b:Update(2);assert(b.timer==8 and PeerDBTBar1BarTimer.text=='8.0')")
                self.event(lua,'spell')
                lua.execute("assert(DBT.numBars==1 and DBT:GetBar('Divine Sacrifice: Caster -> Target').timer==10);peerFrame.OnEvent(peerFrame,'PLAYER_ENTERING_BATTLEGROUND');assert(DBT.numBars==0 and DBT:GetBar('Divine Sacrifice: Caster -> Target')==nil and PeerDBTBar1.hidden)")

    def test_native_ingress_bypass_mutation_is_detected_by_same_consumers(self):
        # A detached adapter can leave legacy output correct, so native acceptance
        # must independently require an actual facade/shared/getter traversal.
        for peer in PEERS:
            lua=self.runtime(peer);lua.execute('installNative();DBM.HasNativeCombatLog=function()return false end')
            self.event(lua,peer);self.assert_output(lua,peer)
            with self.assertRaises(Exception):lua.execute('assert(nativeCalls==1 and sharedCalls==1 and facadeCalls==1)')


class Lua51Peers(PeerCases,unittest.TestCase):engine=f.Lua51
class LuaJITPeers(PeerCases,unittest.TestCase):engine=f.LuaJIT

if __name__=='__main__':
    parser=argparse.ArgumentParser(add_help=False);parser.add_argument('--root',type=Path)
    options,remaining=parser.parse_known_args()
    if options.root:f.ROOT=options.root.resolve()
    unittest.main(argv=[sys.argv[0]]+remaining)
