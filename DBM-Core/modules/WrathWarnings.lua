local _, private = ...

-- DBM-owned effects only: no frame, timer, global hook, or saved state.
local warnings = {}
private.WrathWarnings = warnings
local generation = 0
local disabling = false
local observedNative, failedNative
local observedSound, failedSound
local type, rawget, pcall = type, rawget, pcall

local function flashService()
	return type(DBM) == "table" and DBM.Flash
end

function warnings:ShowFlash(warning, red, green, blue, duration, alpha, repeatFlash)
	local flash = flashService()
	if disabling or type(warning) ~= "table" or type(flash) ~= "table" or type(flash.Show) ~= "function" then
		return
	end
	generation = generation + 1
	local token = {warning = warning, mod = warning.mod, generation = generation}
	warning._wrathFlashToken = token
	flash:Show(red, green, blue, duration, alpha, repeatFlash, token)
	return token
end

function warnings:CancelFlash(warning)
	if type(warning) ~= "table" then
		return false
	end
	local token = warning._wrathFlashToken
	local flash = flashService()
	local hidden = false
	if type(flash) == "table" and type(flash.HideOwned) == "function" then
		hidden = flash:HideOwned(token)
	end
	if warning._wrathFlashToken == token then
		warning._wrathFlashToken = nil
	end
	return hidden
end

function warnings:StopModuleFlash(mod)
	local flash = flashService()
	if type(flash) == "table" and type(flash.HideModule) == "function" then
		return flash:HideModule(mod)
	end
	return false
end

function warnings:DisableFlash()
	local flash = flashService()
	if type(flash) ~= "table" or type(flash.HideOwnedActive) ~= "function" then
		return false
	end
	-- Do not revive a DBM-owned flash through an OnHide callback during disable.
	-- Public six-argument callers stay unowned. This is only a cleanup guard,
	-- not a new persistent enabled/preview policy.
	local wasDisabling = disabling
	disabling = true
	local ok, hidden = pcall(flash.HideOwnedActive, flash)
	disabling = wasDisabling
	if not ok then
		error(hidden, 0)
	end
	return hidden
end

function warnings:ResetTaskbarProvider()
	observedNative, failedNative = nil, nil
end

function warnings:PlaySoundKit(soundKit, channel)
	if type(soundKit) ~= "number" or soundKit <= 0 or soundKit % 1 ~= 0 or soundKit == math.huge then return false end
	local namespace = rawget(_G, "C_Sound")
	local native = type(namespace) == "table" and rawget(namespace, "PlaySound")
	if type(native) ~= "function" then native = nil end
	if native ~= observedSound then observedSound, failedSound = native, nil end
	if not native or native == failedSound then return false end
	-- No finish subscription/retained handle or global audio cancellation. A
	-- duplicate refusal/no-return or a throw may follow an audible side effect;
	-- this request is consumed once and never retried through PlaySound.
	-- The reference's one-argument global PlaySound defaults this flag to
	-- false. Do not introduce a new native-only duplicate filter here.
	local ok = pcall(native, soundKit, channel, false, false)
	if not ok then failedSound = native end
	return true
end

function warnings:FlashClientIcon(dbm, checkAddon, briefly)
	-- Resolve dynamically so absent/partial APIs and a late provider can recover.
	local native = rawget(_G, "FlashClientIcon")
	if type(native) ~= "function" then native = nil end
	if native ~= observedNative then
		observedNative, failedNative = native, nil
	end
	-- An observed throw quarantines this reference for later requests only.
	-- No background probe: reference change, observed absence, explicit reset,
	-- or reload is needed before trying this same native function again.
	if native == failedNative then native = nil end
	local legacy = rawget(_G, "FlashWindow")
	if type(native) ~= "function" and type(legacy) ~= "function" then
		return
	end
	if checkAddon and IsAddOnLoaded("FlashWindow") then
		return
	end
	if not dbm:AntiSpam(5, "FLASH") then
		return
	end
	-- The original DBM wrapper never checked IsWindowFocused (Awesome returns
	-- 1/nil). Do not add a new focus-dependent suppression policy here.
	-- Once a backend is invoked, even a throw may follow a visible side effect.
	-- Both APIs legitimately return no values: never retry through the other one.
	if type(native) == "function" then
		local ok
		if briefly == nil then
			ok = pcall(native)
		else
			ok = pcall(native, briefly)
		end
		if not ok then failedNative = native end
	else
		pcall(legacy)
	end
end
