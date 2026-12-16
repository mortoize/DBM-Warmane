# DBM-Warmane 2026.12.16-Mortoize-RC1

Spell Timers now handles combat-log casts and portal creation without a target name. A template without a target still creates its cooldown bar; an unavailable player/target is shown with WoW's localized `UNKNOWNOBJECT` label. An unavailable API spell name falls back to the combat-log spell name, then the spell ID. Names containing percent characters are inserted literally. Existing templates, cooldowns, group/PvP filters, local-message settings and self-cast exclusions are preserved.

The December 15 Swatter error at `SpellTimers.lua:360` is reproducible with a nil destination name on both Lua 5.1 and LuaJIT 2.1. The original event arguments were not recorded, so the exact raid spell and the client's contribution to the missing value remain unconfirmed. Both supported engines replay the full corrected event handler in the regression suite. Installer validation also compiles every Lua file and inline XML script on both engines.

Installer payloads are read from the exact committed Git blobs so Windows/Linux checkout line endings cannot change the published ZIP. Packaging requires a clean committed source tree.

FIFO scheduler with a 1024-callback fail-safe; preserved nil/cancel/countdown/error semantics, validated absorb dispatch and optional Monitor counters.

Original WoW 3.3.5a/build 12340, Interface 30300, Lua 5.1 / LuaJIT 2.1.
Upstream authors, licenses, native version numbers and saved-data ownership are preserved. X-Mortoize-Release identifies this fork package; it is separate from the native addon version.

Offline source and extracted-installer regressions and load/syntax checks are required. Native raid/combat/render acceptance remains pending; this is an RC. Install the listed addon folders only with WoW closed and preserve WTF/SavedVariables. This publication does not install or launch the game. No upstream PR is created.
