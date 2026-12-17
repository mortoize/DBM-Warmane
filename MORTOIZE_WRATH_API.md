# Optional Wrath API integration

The embedded `LibMortoizeWrathAPI-1.0` contract1/minor1 is an unchanged reviewed
snapshot. `Development/wrath-helper-pin.json` and the installer manifest identify
its source commit and all five payload hashes. MIT and public-domain notices are
preserved alongside the library. DBM remains independently installable.

The DBM-owned `private.WrathAPI` facade is stateless. It has no frame, timer,
event cache, dispatcher, background scan, SavedVariables or network traffic.
It accepts only the complete currently supplied callback. Missing, partial,
throwing or mismatched native data falls back to the original legacy tuple.
Callback arity and raw payload identity remain exact. Empty/short callbacks
cannot replay the native latest-event registry. Native-only mode stays closed.

The Core keeps its event/spell prefilter before native work and its existing
positional and table-based consumer interfaces. Independent SpellTimers, Twins,
KaelThas and SpecializedAbsorbs callbacks use their own event-local boundary.
The existing scheduler, encounter decisions, saved options and communication
formats retain their owners.

The taskbar adapter prefers the available native FlashClientIcon API and keeps
the original FlashWindow path when that capability is absent. A selected
backend's zero return or exception does not trigger a second side effect.
Only a throwing native function reference is quarantined: a later independent
AntiSpam-eligible request may use FlashWindow. A new reference, an observed
absence followed by return, explicit private reset or reload clears that fault;
no background effect is used to probe same-function recovery.
Fullscreen flash keeps the original curve and repeat timing, with explicit
alpha reset and DBM-owned cancellation. Global DisableFlash cleanup preserves
unowned callers and cannot revive an owned flash through its Hide callback.
It is not replaced by a fictional
screen-flash namespace. New TTS, SoundKit and aura-cache features are not part
of this installer.

The group range display now owns a lazy, synchronous map/player sample for each
existing 20Hz update. It does not retain coordinates across updates. A caller
filter gets a new sample after each callback because it can change the selected
map. The original public GetDistance overloads, GetDistanceAll predicate, boss
item/spell intervals, Arrow modes and map selection remain unchanged.

For supported group-player projections, the native pilot uses guarded UnitPosition
world geometry. This is horizontal 2D unit-center distance, not 3D distance,
combat reach, line of sight or an attack-success test. Native north/west axes are
converted to the existing radar's east/south axes before its unchanged facing
rotation. Four finite values, an integral nonnegative matching world map (zero
is valid), positive local visibility/existence, stable player/unit GUIDs and
provider identity are required. Vehicle/taxi and positively reported transport
units use legacy. A changed player origin invalidates native reuse for the rest
of that update. Unknown, invisible, partial, throwing, changed or malformed
native results fall back to that update's original map calculation.

Native coordinates cannot establish floor/transport provenance on their own.
The native path therefore remains within the existing unrestricted group-player
map display, with a nonzero current-floor unit projection; it does not unlock
previously restricted radar areas. Numeric integer coordinates and Z=0 are not
rejected as heuristics. Current-build multi-floor/transport/instance and full
native-workload acceptance remain separate from host regressions.

Display-only correctness repairs keep unknown map dimensions out of map
arithmetic, never reuse another unit's vector for an interval or nil result,
and refresh nearest-name/threshold/roster summary bindings. The original
LibRangeCheck interval model retains ownership of its text decision.

Current host workload results show extra Lua work for the guarded native path.
It is therefore an explicit session-only pilot, not the automatic default.
The context-only legacy improvement is enabled normally. `/dbmgeometry native`
enables the pilot until Hide/reload; `/dbmgeometry legacy` disables it. Native
preference can be promoted after current-client correctness and full-workload
qualification meets the user's no-substantial-regression requirement.

With a normal group range display open (`/range 10`), `/dbmgeometry start`
measures at most 600 existing updates or 60 seconds. It alternates legacy and
native requests and records complete synchronous update times using the read-only
debugprofilestop clock. It does not replay UI work, initiate gameplay, add an
event frame/timer, reset a clock, change JIT/GC/profiler state, save a profile,
send network data or decide which backend is acceptable. Getter failures,
provider changes, partial native acceptance, empty groups and early stops remain
visible in aggregate results. `/dbmgeometry stop` ends it early; Hide also stops
the probe. Only this explicitly started probe records bounded timing samples.

Both Lua5.1 and LuaJIT run actual consumer regressions with absent, native,
partial, malformed and recovering APIs. A matching result alone is insufficient:
raw helper arity and native acceptance are separately exercised. Native x64
render/audio/raid performance qualification is a separate acceptance step.
