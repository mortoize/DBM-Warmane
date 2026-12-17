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
screen-flash namespace. New TTS, SoundKit, radar and aura-cache features are not
part of this installer.

Both Lua5.1 and LuaJIT run actual consumer regressions with absent, native,
partial, malformed and recovering APIs. A matching result alone is insufficient:
raw helper arity and native acceptance are separately exercised. Native x64
render/audio/raid performance qualification is a separate acceptance step.
