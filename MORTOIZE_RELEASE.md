# DBM-Warmane 2026.12.17-Mortoize-RC2

DBM now embeds the reviewed stateless LibMortoizeWrathAPI-1.0 helper. Core, SpellTimers, Twins, KaelThas and SpecializedAbsorbs normalize the current callback through a DBM-owned facade when the native capability is available. The original callback is preserved exactly if the helper or native API is absent, partial, faulty or mismatched. Short callbacks cannot replay a retained native event. Core keeps its cheap event/spell filter before native work and preserves raw arity before its fixed-signature normalizer.

Core event dispatch now preserves outer aura data during nested callbacks, keeps unfiltered listeners reachable alongside spell-filtered listeners, and balances shared unit-event registration scopes. Callback dispatch uses a starting snapshot: registrations and removals affect the next dispatch; nested dispatch sees the current registry. Callback errors remain isolated. Existing positional and table-based combat-log interfaces, encounter rules and payloads are retained.

Fullscreen flash starts and ends with explicit zero alpha and supports DBM-owned warning/module cancellation and global disable cleanup. Public six-argument Show and unowned last-writer behavior remain available; reentrant replacement keeps the new effect. The taskbar wrapper prefers an available native FlashClientIcon backend and otherwise keeps FlashWindow. Existing AntiSpam and addon coexistence checks remain; a selected backend's zero return or error never causes a second flash call. A throwing native reference is quarantined for later requests, which can use FlashWindow; reference change, observed absence/return, private reset or reload can retry it. No automatic focus change or background probe is added.

The prior SpellTimers missing-name/percent-template repair, GUID-safe absorb dispatch and FIFO scheduler with a 1024-callback fail-safe remain. Scheduler, raid mechanics, saved options/profiles, voice-pack file paths, communication formats and data ownership are preserved. This increment does not implement a shared aura cache, radar rewrite, TTS channel or SoundKit-handle feature.

Actual consumer regressions run with Lua5.1 and LuaJIT2.1, including absent, native, partial, malformed and recovering providers, raw arity, nested dispatch, owner cancellation and complete SpellTimers-to-DBT/absorb-ledger paths. Native x64 render/audio/raid performance qualification remains a separate acceptance step; this is an RC candidate.

Installer payloads are read from the exact committed Git blobs so Windows/Linux checkout line endings cannot change the published ZIP. Packaging requires a clean committed source tree.

FIFO scheduler with a 1024-callback fail-safe; preserved nil/cancel/countdown/error semantics, validated absorb dispatch and optional Monitor counters.

Original WoW 3.3.5a/build 12340, Interface 30300, Lua 5.1 / LuaJIT 2.1.
Upstream authors, licenses, native version numbers and saved-data ownership are preserved. X-Mortoize-Release identifies this fork package; it is separate from the native addon version.

Offline source and extracted-installer regressions and load/syntax checks are required. Native raid/combat/render acceptance remains pending; this is an RC. Install the listed addon folders only with WoW closed and preserve WTF/SavedVariables. This publication does not install or launch the game. No upstream PR is created.
