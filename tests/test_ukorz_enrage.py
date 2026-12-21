"""Exercise the shipped Ukorz handler with DBM's real legacy CLEU helpers."""
from pathlib import Path
import os
import unittest

from lupa.lua51 import LuaRuntime as Lua51
from lupa.luajit21 import LuaRuntime as LuaJIT

ROOT = Path(os.environ.get("DBM_TEST_ROOT", Path(__file__).resolve().parents[1]))


class Cases:
    def setUp(self):
        self.lua = self.kind(unpack_returned_tuples=True)
        self.lua.globals().band = lambda a, b: int(a) & int(b)
        self.lua.execute("""
            DBM = {}; warnings = {}; mod = {}
            function DBM:NewMod() return mod end
            function mod:GetLocalizedStrings() return {} end
            function mod:SetRevision() end
            function mod:SetCreatureID() end
            function mod:SetEncounterID() end
            function mod:RegisterCombat() end
            function mod:RegisterEventsInCombat() end
            function mod:NewTargetNoFilterAnnounce(id, level)
                assert(id == 8269 and level == 2)
                return {Show = function(_, name) table.insert(warnings, name) end}
            end
            COMBATLOG_OBJECT_AFFILIATION_MINE = 1
            COMBATLOG_OBJECT_TYPE_PLAYER = 0x400
            COMBATLOG_OBJECT_TYPE_NPC = 0x800
            COMBATLOG_OBJECT_TYPE_PET = 0x1000
            COMBATLOG_OBJECT_REACTION_HOSTILE = 0x40
        """)
        core = (ROOT / "DBM-Core/DBM-Core.lua").read_text("utf-8-sig")
        start = core.index("\tfunction argsMT.__index:IsSpellID(")
        end = core.index("\n\tlocal function handleEvent(", start)
        self.lua.execute("local bband=band; argsMT={__index={}};" + core[start:end])
        start = core.index("function DBM:GetCIDFromGUID(")
        end = core.index("\nfunction DBM:IsNonPlayableGUID(", start)
        self.lua.execute(core[start:end])
        module = ROOT / "DBM-Party-Classic/ZulFarrak/ChiefUkorzSandscalp.lua"
        self.lua.execute(module.read_text("utf-8-sig"))

    def event(self, flags=0xA48, guid="0xF130001C63000001", spell=8269):
        args = self.lua.table_from(dict(destFlags=flags, destGUID=guid,
                                       destName="Ukorz", spellId=spell))
        self.lua.eval("setmetatable")(args, self.lua.globals().argsMT)
        self.lua.globals().mod.SPELL_AURA_APPLIED(self.lua.globals().mod, args)
        return len(self.lua.globals().warnings)

    def test_boss_enrage_warns_once_with_destination_name(self):
        self.assertEqual(self.event(), 1)
        self.assertEqual(self.lua.globals().warnings[1], "Ukorz")

    def test_player_enrage_is_ignored(self):
        self.assertEqual(self.event(flags=0x548, guid="0x00000000001C6301"), 0)

    def test_other_hostile_npc_is_ignored(self):
        self.assertEqual(self.event(guid="0xF130001E75000001"), 0)

    def test_friendly_npc_is_ignored(self):
        self.assertEqual(self.event(flags=0xA18), 0)

    def test_pet_or_missing_guid_is_ignored(self):
        self.assertEqual(self.event(flags=0x1248), 0)
        self.assertEqual(self.event(guid=None), 0)

    def test_other_spell_is_ignored(self):
        self.assertEqual(self.event(spell=8268), 0)


class Lua51Ukorz(Cases, unittest.TestCase):
    kind = Lua51


class LuaJITUkorz(Cases, unittest.TestCase):
    kind = LuaJIT
