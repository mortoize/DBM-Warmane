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
screen-flash namespace. TTS, persistent aura caching and global mute ownership
are not qualified by namespace presence.

The group range display now owns a lazy, synchronous map/player sample for each
existing 20Hz update. It does not retain coordinates across updates. A caller
filter gets a new sample after each callback because it can change the selected
map. The original public GetDistance overloads, GetDistanceAll predicate, boss
item/spell intervals and map selection remain unchanged. Arrow's original
interfaces remain the default; its explicit world pilot is described below.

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

## RC4 narrow data and output adapters

Cold name/icon-only constructors and InfoFrame name conversion use validated
C_Spell getters first. They accept nonempty localized strings and texture paths;
numeric file IDs are not assumed compatible with stock inline/SetTexture users.
DBM:GetSpellInfo and GetSpellInfoNew retain their9/7-value contracts, original
input identity, rank/cost/power and haste-adjusted timer factories. Addon metadata
and CVar reads use typed native scalar getters when present; LoadAddOn, CVar
writes and restore ownership stay original. False boolean CVars remain false,
and numeric0 is not accepted as a boolean.

BossBanner uses C_Item only after a true IsItemDataCachedByID result. It reads
the original full loot link and validates only the three fields actually used.
Uncached/partial/faulty data uses the original GetItemInfo call once and the
original link/event-texture fallback. No Instant probe/request loop is added.

The InfoFrame pilot can be selected explicitly for this session:

```
/run DBM.InfoFrame:SetAuraProvider("native", "index")
/run DBM.InfoFrame:SetAuraProvider("native", "bulk")
/run DBM.InfoFrame:SetAuraProvider("legacy")
```

Each lookup is fresh, ordered and limited to the original60 source indices.
The first matching name/ID among at most four alternatives wins in source order.
No rank/consolidate fields are invented; public aura tuples, Thaddius's unbounded
scan and SpecializedAbsorbs's40-view remain legacy. No event/cache/delta overhead
is installed. Complete InfoFrame host profiles show material validation/copy
work, especially when bulk capture replaces an early match. These are modeled
getter host times, not measurements of current native C costs or FPS. Original
equal-value row sorting has no stable tie-breaker; profiles use distinct stack
values rather than claiming an order guarantee the original comparator lacks.

The Arrow world2D pilot is separate:

```
/run DBM.Arrow:SetWorldGeometryEnabled(true)
/run DBM.Arrow:SetWorldGeometryEnabled(false)
```

Live-unit arrows read current guarded world vectors; frozen destinations are
copied at the existing encounter callback via ShowRunAwayFromUnit. Moving that
unit later cannot move a frozen point. Native failures use the original map
capture; an already captured world point hides on invalid map/floor/provider or
world transition instead of reinterpreting world yards as map percentages.
Static, Move, normalized-map coordinates, `/dway`, thresholds and encounter
target authority are preserved. World bearings can differ on non-square maps;
this intentional correction and native workload require current-client acceptance.

Numeric kit alerts prefer C_Sound.PlaySound with the requested Master/SFX channel.
The duplicate flag is false, matching the reference's missing global argument;
no new dedup or finish queue is introduced. One invoked request is consumed even
after zero returns or a throw. A throwing reference is quarantined for later
requests until provider change/absence/reload. File-based voice packs and
existing known-file substitutes remain file-based. No global StopAll, volume
rewrite or foreign mute is used.

The optional owned flash style is session-only and uses the existing frame and
update lifetime, with no new timer:

```
/run DBM.Flash:SetStyle("border", true)
/run DBM.Flash:SetStyle("fullscreen")
```

The boolean selects reduced motion independently of style. Four owned textures
prefer SetColorTexture and use legacy white textures on absence/fault. Default
profiles/fullscreen shape and parabola/repeat timing stay unchanged. These are
source-tested widget calls, not native pixel/audio acceptance.

Stable NoAnim DBT updates skip unchanged anchor writes only. A public
DBT:UpdateBars call still forces layout; ApplyStyle invalidates the memo, options,
frame replacement, list positions and animation changes invalidate the matching
coordinates. Real CreateBar caps normal bars at15. Source sink counts for15
stable bars fall from225 anchor writes per shared step to0 after initial layout;
all15 timer/value/color updates remain. This is a DBM layout optimization, not
a Wrath/native FPS claim. Native StatusBar smoothing/timers do not own DBT's
spark/variance/flash/sorting/pause/skin contracts and are not a full replacement.

TTS's current speech ABI/coexistence, global mute prior ownership, independent
nameplate-frame recycle bindings, optional LoC data and new wrapped-font layout
remain explicit qualification/semantic exceptions. Existing nameplate handoff,
normal warnings, fonts, communication wire formats and task/inspect authority
are retained. A method name or retained PDB symbol is not a fabricated feature.

## RC5 legacy target-scanner correctness

The legacy scanner validates both boss and target GUIDs around name/filter
reads. A correct cached boss with an unavailable target name still tries the
original GUID resolver/alternate alias before returning the original three
values. Missing GUIDs cannot index the boss cache or create a target name.

Finite scans carry a private request through the existing scheduler. Mod,
CID/GUID and callback name define the request; cancellation or replacement
invalidates old work even when its callback is already retained. Original
retry/final/tank/player filters and callback fourth interval are preserved.
Unit monitors bind the starting boss GUID, carry their own abort record and
consume that record before invoking the encounter callback. Reentrant restart,
foreign-owner abort, repeated abort and a throwing callback cannot erase or
revive a replacement monitor. Combat-module cleanup invalidates all prior
request epochs and balances the existing unit-event registration.
The actual mod Stop boundary invalidates only that mod's finite/unit/repeated
state before its existing flash/timer/scheduler cleanup. Other mods continue;
an explicit restart after Stop receives fresh request identities. The old
scanner's extra UnitIsPlayer target argument remains its existing filter policy;
this guard change does not silently redefine that policy.

Repeated scanners retain the existing public callback-name stop scope, with
private generation checks before output and requeue. Callback errors clean up
only that generation and propagate the original error. There is no new ticker,
native resolver, ground-victim inference or changed Defile producer/consumer.
Actual Modules, FIFO Scheduler, Core forwarding, full TargetScanning and the
Lich King's existing cast-to-Defile path are replayed on both engines. Ordinary
legacy output, late/rebound/cancel/restart/error paths and compiling negative
mutations have separate controls. Current native resolver ABI remains closed.
