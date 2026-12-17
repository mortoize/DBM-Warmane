-- Explicit, bounded observation of the existing radar update. No extra replay,
-- frame, timer, saved data, network activity or automatic provider decision.
local _, private = ...
local Probe = {active = false}
private.RangeGeometryProbe = Probe

local globals = _G
local type, rawget, pcall, rawequal = type, rawget, pcall, rawequal
local huge, ceil = math.huge, math.ceil
local state, lastReport, starting
local reasons = {complete = true, timeout = true, invalid = true, hidden = true,
	update_error = true, stopped = true, cancelled = true}

local function finite(value)
	return type(value) == "number" and value == value and value > -huge and value < huge
end

local function integer(value)
	return finite(value) and value >= 0 and value % 1 == 0
end

local function copy(report)
	if not report then return nil end
	local result = {}
	for key, value in pairs(report) do
		if type(value) == "table" then
			local path = {}
			for k, v in pairs(value) do path[k] = v end
			result[key] = path
		else
			result[key] = value
		end
	end
	return result
end

local function clocks(s)
	if s.reading or rawget(globals, "GetTime") ~= s.time
		or rawget(globals, "debugprofilestop") ~= s.profile then return end
	s.reading = true
	local okTime, now = pcall(s.time)
	local okProfile, profile
	if not s.finished and okTime and finite(now) then okProfile, profile = pcall(s.profile) end
	s.reading = nil
	if s.finished or not okTime or not finite(now) or not okProfile or not finite(profile)
		or rawget(globals, "GetTime") ~= s.time or rawget(globals, "debugprofilestop") ~= s.profile then return end
	if s.lastTime and (now < s.lastTime or profile < s.lastProfile) then return end
	if s.startedAt and not finite(now - s.startedAt) then return end
	s.lastTime, s.lastProfile = now, profile
	return now, profile
end

local function statistics(samples, eligible, minEligible, maxEligible)
	local sorted = {}
	for i, value in ipairs(samples) do sorted[i] = value end
	table.sort(sorted)
	local n = #sorted
	return {samples = n, p50 = n > 0 and sorted[ceil(n * 0.5)] or nil,
		p95 = n > 0 and sorted[ceil(n * 0.95)] or nil,
		max = n > 0 and sorted[n] or nil, eligibleUnits = eligible,
		minEligibleUnits = minEligible, maxEligibleUnits = maxEligible}
end

local function finish(s, reason)
	if state ~= s then return copy(s.report or lastReport) end
	reason = reasons[reason] and reason or "stopped"
	local report = {reason = reason, valid = reason ~= "invalid" and reason ~= "update_error",
		updates = s.updates, elapsedSeconds = s.lastTime - s.startedAt,
		legacy = statistics(s.legacy, s.legacyEligible, s.legacyMin, s.legacyMax),
		native = statistics(s.native, s.nativeEligible, s.nativeMin, s.nativeMax), emptyUpdates = s.emptyUpdates}
	report.native.acceptedUnits = s.accepted
	report.native.fallbackUpdates = s.fallbackUpdates
	-- Unaccepted native units may have a valid legacy fallback. This is not a
	-- count of unknown final distances, which the probe cannot infer.
	report.native.unknownUnits = s.nativeEligible - s.accepted
	local callback = s.callback
	s.finished, s.report = true, report
	s.legacy, s.native, s.callback, s.pendingMode, s.pendingStart, s.pendingToken = nil, nil, nil, nil, nil, nil
	s.time, s.profile = nil, nil
	state, Probe.active = nil, false
	lastReport = report
	Probe.lastReport = copy(report)
	if callback then pcall(callback, copy(report)) end
	return copy(report)
end

function Probe:Start(callback)
	if state or starting then return false, "already-active" end
	if callback ~= nil and type(callback) ~= "function" then return false, "invalid-callback" end
	local time, profile = rawget(globals, "GetTime"), rawget(globals, "debugprofilestop")
	if type(time) ~= "function" or type(profile) ~= "function" then return false, "unavailable" end
	starting = true
	local s = {time = time, profile = profile}
	local now = clocks(s)
	starting = nil
	if now == nil then return false, "invalid-clock" end
	s.startedAt, s.callback = now, callback
	s.legacy, s.native = {}, {}
	s.updates, s.legacyEligible, s.nativeEligible, s.accepted = 0, 0, 0, 0
	s.fallbackUpdates, s.emptyUpdates, s.nextMode = 0, 0, "legacy"
	state, Probe.active = s, true
	return true
end

function Probe:Before()
	local s = state
	if Probe.active ~= true or not s then return nil end
	if s.pendingMode then finish(s, "invalid"); return nil end
	local now, profile = clocks(s)
	if state ~= s then return nil end
	if now == nil then finish(s, "invalid"); return nil end
	if now - s.startedAt >= 60 then finish(s, "timeout"); return nil end
	s.pendingMode, s.pendingStart = s.nextMode, profile
	s.pendingToken = {}
	return s.pendingMode, profile, s.pendingToken
end

function Probe:After(mode, start, eligibleUnits, nativeAcceptedUnits, token)
	local s = state
	if Probe.active ~= true or not s then return nil end
	-- An old update may finish after Hide/Stop's callback started a new probe.
	-- Mode and clocks can be identical; only the request's own token is enough.
	if not s.pendingToken or not rawequal(token, s.pendingToken) then return nil end
	if mode ~= s.pendingMode or not finite(start) or start ~= s.pendingStart or not s.pendingMode
		or not integer(eligibleUnits) or not integer(nativeAcceptedUnits)
		or nativeAcceptedUnits > eligibleUnits or (mode == "legacy" and nativeAcceptedUnits ~= 0) then
		return finish(s, "invalid")
	end
	local now, profile = clocks(s)
	if state ~= s then return nil end
	if now == nil then return finish(s, "invalid") end
	local elapsed = profile - start
	if not finite(elapsed) or elapsed < 0 then return finish(s, "invalid") end
	if now - s.startedAt >= 60 then return finish(s, "timeout") end
	local eligibleKey = mode == "legacy" and "legacyEligible" or "nativeEligible"
	if not finite(s[eligibleKey] + eligibleUnits) or not finite(s.accepted + nativeAcceptedUnits) then
		return finish(s, "invalid")
	end
	s[mode][#s[mode] + 1] = elapsed
	if mode == "legacy" then
		s.legacyEligible = s.legacyEligible + eligibleUnits
	else
		s.nativeEligible = s.nativeEligible + eligibleUnits
		s.accepted = s.accepted + nativeAcceptedUnits
		if nativeAcceptedUnits < eligibleUnits then s.fallbackUpdates = s.fallbackUpdates + 1 end
	end
	local minKey, maxKey = mode .. "Min", mode .. "Max"
	if not s[minKey] or eligibleUnits < s[minKey] then s[minKey] = eligibleUnits end
	if not s[maxKey] or eligibleUnits > s[maxKey] then s[maxKey] = eligibleUnits end
	if eligibleUnits == 0 then s.emptyUpdates = s.emptyUpdates + 1 end
	s.updates = s.updates + 1
	s.pendingMode, s.pendingStart, s.pendingToken = nil, nil, nil
	s.nextMode = mode == "legacy" and "native" or "legacy"
	if s.updates >= 600 then return finish(s, "complete") end
	return nil
end

function Probe:Stop(reason)
	local s = state
	if not s then return copy(lastReport) end
	if reason ~= "invalid" then
		local now = clocks(s)
		if state ~= s then return copy(s.report or lastReport) end
		if now == nil then reason = "invalid" end
	end
	return finish(s, reason)
end
