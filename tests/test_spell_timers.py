"""Replay the complete Spell Timers event handler on both supported Lua engines."""
from pathlib import Path
import unittest

from lupa.lua51 import LuaRuntime as Lua51Runtime
from lupa.luajit21 import LuaRuntime as LuaJITRuntime


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / 'DBM-SpellTimers/SpellTimers.lua').read_text('utf-8-sig')


class SpellTimersCases:
    def runtime(self, template='%spell: %player'):
        lua = self.runtime_class(unpack_returned_tuples=True)
        lua.execute('''
            frames={}; bars={}; messages={}; cancelled={}; spellInfoCalls=0
            UIParent={}; UNKNOWNOBJECT='Unknown unit'
            inRaid=true; inPvp=false; faction='Horde'
            apiName='Divine Sacrifice'; apiIcon='spell-icon'
            DBM={}; DBT={}
            function DBM:RegisterOnGuiLoadCallback() end
            function DBM:IsInRaid() return inRaid end
            function DBM:GetRaidUnitId(name)
                if name=='Caster' then return 'raid1' end
            end
            function DBM:AddMsg(text) messages[#messages+1]=text end
            function DBT:CreateBar(cd,text,icon,huge,small)
                bars[#bars+1]={cd=cd,text=text,icon=icon,huge=huge,small=small}
                return bars[#bars]
            end
            function DBT:CancelBar(id) cancelled[#cancelled+1]=id end
            function CreateFrame(_,name)
                local frame={}; frames[name]=frame
                function frame:RegisterEvent() end
                function frame:SetScript(key,value) self[key]=value end
                return frame
            end
            function UnitFactionGroup() return faction end
            function IsInInstance() return true,inPvp and 'pvp' or 'raid' end
            function GetSpellInfo()
                spellInfoCalls=spellInfoCalls+1
                return apiName,nil,apiIcon
            end
            function emit(subevent,id,target,source,name)
                local frame=frames.DBM_SpellTimers
                frame.OnEvent(frame,'COMBAT_LOG_EVENT_UNFILTERED',
                    123,subevent,'0x0000000000000001',source,0x511,
                    '0x0000000000000002',target,0x512,id,name,2)
            end
        ''')
        lua.execute((ROOT / 'DBM-SpellTimers/localization.en.lua').read_text('utf-8-sig'))
        lua.execute(SOURCE, name='@DBM-SpellTimers/SpellTimers.lua')
        # Native load order: addon code, SavedVariables, then ADDON_LOADED.
        lua.globals().template = template
        lua.execute('''
            DBM_SpellTimers_Settings={enabled=true,showlocal=true,only_from_raid=true,
                active_in_pvp=true,show_portal=true,
                spells={{spell=64205,enabled=true,bartext=template,cooldown=10}},
                portal_horde={{spell=53142,bartext=template,cooldown=60}},
                portal_alliance={{spell=10059,bartext=template,cooldown=60}}}
            local frame=frames.DBM_SpellTimers
            frame.OnEvent(frame,'ADDON_LOADED','DBM-SpellTimers')
        ''')
        return lua

    def test_normal_spell_events_keep_bar_arguments_and_local_message(self):
        for event in ('SPELL_CAST_SUCCESS', 'SPELL_RESURRECT', 'SPELL_HEAL',
                      'SPELL_AURA_APPLIED', 'SPELL_AURA_REFRESH'):
            with self.subTest(event=event):
                lua = self.runtime('%spell: %player -> %target')
                lua.globals().emit(event, 64205, 'Target', 'Caster', 'Event name')
                bar = lua.globals().bars[1]
                self.assertEqual('Divine Sacrifice: Caster -> Target', bar.text)
                self.assertEqual(10, bar.cd)
                self.assertEqual('spell-icon', bar.icon)
                self.assertIsNone(bar.huge)
                self.assertTrue(bar.small)
                self.assertEqual('Detected cast: Divine Sacrifice: Caster -> Target',
                                 lua.globals().messages[1])

    def test_missing_target_keeps_caster_only_bars_and_saved_template(self):
        for target in (None, ''):
            for template in ('%spell: %player', 'Divine Sacrifice: %player'):
                with self.subTest(target=target, template=template):
                    lua = self.runtime(template)
                    lua.globals().emit('SPELL_CAST_SUCCESS', 64205, target, 'Caster', 'Event name')
                    self.assertEqual(1, len(lua.globals().bars))
                    self.assertEqual('Divine Sacrifice: Caster', lua.globals().bars[1].text)
                    self.assertEqual(template, lua.globals().DBM_SpellTimers_Settings.spells[1].bartext)

    def test_missing_target_is_explicitly_unknown_without_guessing_a_player(self):
        lua = self.runtime('%spell on %target by %player')
        lua.globals().UNKNOWNOBJECT = 'Unbekannt'
        lua.globals().emit('SPELL_CAST_SUCCESS', 64205, None, 'Caster', 'Event name')
        self.assertEqual('Divine Sacrifice on Unbekannt by Caster', lua.globals().bars[1].text)

    def test_missing_api_spell_name_uses_event_name_then_spell_id(self):
        for event_name, expected in (('Event spell', 'Event spell'), (None, '64205')):
            with self.subTest(event_name=event_name):
                lua = self.runtime()
                lua.globals().apiName = None
                lua.globals().apiIcon = None
                lua.globals().emit('SPELL_CAST_SUCCESS', 64205, None, 'Caster', event_name)
                self.assertEqual(expected + ': Caster', lua.globals().bars[1].text)
                self.assertIsNone(lua.globals().bars[1].icon)

    def test_missing_source_obeys_group_filter_and_unrestricted_unknown_label(self):
        lua = self.runtime()
        lua.globals().emit('SPELL_CAST_SUCCESS', 64205, None, None, 'Event spell')
        self.assertEqual(0, len(lua.globals().bars))
        self.assertEqual(0, lua.globals().spellInfoCalls)
        lua.globals().DBM_SpellTimers_Settings.only_from_raid = False
        lua.globals().emit('SPELL_CAST_SUCCESS', 64205, None, None, 'Event spell')
        self.assertEqual('Divine Sacrifice: Unknown unit', lua.globals().bars[1].text)

    def test_portals_handle_missing_names_on_both_factions(self):
        for faction, spell_id in (('Horde', 53142), ('Alliance', 10059)):
            for api_name, event_name, expected in (
                    ('API portal', 'Event portal', 'API portal'),
                    (None, 'Event portal', 'Event portal'),
                    (None, None, str(spell_id))):
                with self.subTest(faction=faction, api_name=api_name, event_name=event_name):
                    lua = self.runtime('%spell: %player -> %target')
                    lua.globals().faction = faction
                    frame = lua.globals().frames.DBM_SpellTimers
                    frame.OnEvent(frame, 'ADDON_LOADED', 'DBM-SpellTimers')
                    lua.globals().apiName = api_name
                    lua.globals().emit('SPELL_CREATE', spell_id, None, 'Caster', event_name)
                    self.assertEqual(expected + ': Caster -> Unknown unit', lua.globals().bars[1].text)
                    self.assertEqual(60, lua.globals().bars[1].cd)
                    self.assertEqual(1, len(lua.globals().messages))

    def test_disabled_pvp_raid_and_spell_filters_still_reject_events(self):
        cases = (
            "DBM_SpellTimers_Settings.enabled=false",
            "inRaid=false",
            "inPvp=true;DBM_SpellTimers_Settings.active_in_pvp=false",
            "DBM_SpellTimers_Settings.spells[1].enabled=false",
        )
        for setup in cases:
            with self.subTest(setup=setup):
                lua = self.runtime()
                lua.execute(setup)
                lua.globals().emit('SPELL_CAST_SUCCESS', 64205, None, 'Caster', 'Event name')
                self.assertEqual(0, len(lua.globals().bars))
                self.assertEqual(0, lua.globals().spellInfoCalls)
        for event, spell_id, source in (
                ('SPELL_DAMAGE', 64205, 'Caster'),
                ('SPELL_CAST_SUCCESS', 999, 'Caster'),
                ('SPELL_CAST_SUCCESS', 64205, 'Outsider')):
            with self.subTest(event=event, spell_id=spell_id, source=source):
                lua = self.runtime()
                lua.globals().emit(event, spell_id, None, source, 'Event name')
                self.assertEqual(0, len(lua.globals().bars))
        lua = self.runtime()
        lua.globals().DBM_SpellTimers_Settings.show_portal = False
        lua.globals().emit('SPELL_CREATE', 53142, None, 'Caster', 'Portal')
        self.assertEqual(0, len(lua.globals().bars))

    def test_misdirection_and_tricks_keep_self_cast_exclusion(self):
        for spell_id in (34477, 57934):
            with self.subTest(spell_id=spell_id):
                lua = self.runtime()
                lua.globals().DBM_SpellTimers_Settings.spells[1].spell = spell_id
                frame = lua.globals().frames.DBM_SpellTimers
                frame.OnEvent(frame, 'ADDON_LOADED', 'DBM-SpellTimers')
                lua.globals().emit('SPELL_CAST_SUCCESS', spell_id, 'Caster', 'Caster', 'Event name')
                self.assertEqual(0, len(lua.globals().bars))
                lua.globals().emit('SPELL_CAST_SUCCESS', spell_id, 'Target', 'Caster', 'Event name')
                self.assertEqual(1, len(lua.globals().bars))

    def test_local_message_dedup_disable_and_battleground_cleanup_are_preserved(self):
        lua = self.runtime()
        for _ in range(2):
            lua.globals().emit('SPELL_CAST_SUCCESS', 64205, None, 'Caster', 'Event name')
        self.assertEqual(2, len(lua.globals().bars))
        self.assertEqual(1, len(lua.globals().messages))
        lua.globals().DBM_SpellTimers_Settings.showlocal = False
        lua.globals().apiName = 'Another name'
        lua.globals().emit('SPELL_CAST_SUCCESS', 64205, None, 'Caster', 'Event name')
        self.assertEqual(3, len(lua.globals().bars))
        self.assertEqual(1, len(lua.globals().messages))
        frame = lua.globals().frames.DBM_SpellTimers
        frame.OnEvent(frame, 'PLAYER_ENTERING_BATTLEGROUND')
        self.assertEqual({'Divine Sacrifice: Caster', 'Another name: Caster'},
                         set(lua.globals().cancelled.values()))
        frame.OnEvent(frame, 'PLAYER_ENTERING_BATTLEGROUND')
        self.assertEqual(2, len(lua.globals().cancelled))

    def test_percent_characters_in_names_are_literal(self):
        lua = self.runtime('%spell: %player -> %target')
        lua.globals().apiName = 'Shield 100%'
        lua.globals().DBM_SpellTimers_Settings.only_from_raid = False
        lua.globals().emit('SPELL_CAST_SUCCESS', 64205, 'Target%2', 'Caster%1', 'Event name')
        self.assertEqual('Shield 100%: Caster%1 -> Target%2', lua.globals().bars[1].text)


class SpellTimersLua51Tests(SpellTimersCases, unittest.TestCase):
    runtime_class = Lua51Runtime


class SpellTimersLuaJITTests(SpellTimersCases, unittest.TestCase):
    runtime_class = LuaJITRuntime


if __name__ == '__main__':
    unittest.main()
