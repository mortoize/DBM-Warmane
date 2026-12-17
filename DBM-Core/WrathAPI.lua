-- DBM-owned boundary to the optional, stateless shared library.
-- No event frames, timers, event cache, global shims or consumer dispatch here.
local _, private = ...
local API = {}
private.WrathAPI = API

local globals = _G
local type, rawget, pcall = type, rawget, pcall
local select, rawequal, unpack = select, rawequal, unpack
local MAJOR = "LibMortoizeWrathAPI-1.0"
local cachedLibrary, cachedMinor, cachedContract

local function hasGetter()
	if type(rawget(globals, "CombatLogGetCurrentEventInfo")) == "function" then return true end
	local namespace = rawget(globals, "C_CombatLog")
	return type(namespace) == "table" and type(rawget(namespace, "GetCurrentEventInfo")) == "function"
end

local function resolve()
	local stub = rawget(globals, "LibStub")
	local ok, library, minor
	if type(stub) == "table" and type(rawget(stub, "GetLibrary")) == "function" then
		ok, library, minor = pcall(rawget(stub, "GetLibrary"), stub, MAJOR, true)
	elseif type(stub) == "function" then
		ok, library, minor = pcall(stub, MAJOR, true)
	end
	if not ok or type(library) ~= "table" then return end
	local contract = rawget(library, "GetContractVersion")
	local capability = rawget(library, "GetCapability")
	local getter = rawget(library, "GetCombatLogEventInfo")
	if type(contract) ~= "function" or type(capability) ~= "function" or type(getter) ~= "function" then return end
	if not rawequal(library, cachedLibrary) or not rawequal(minor, cachedMinor) or not rawequal(contract, cachedContract) then
		local success, version = pcall(contract, library)
		if not success or version ~= 1 then return end
		cachedLibrary, cachedMinor, cachedContract = library, minor, contract
	end
	return library, capability, getter
end

local function nativeProvider()
	-- The stock path never calls LibStub or creates a result pack.
	if not hasGetter() then return end
	local library, capability, getter = resolve()
	if not library then return end
	local ok, status, provider = pcall(capability, library, "combatlog")
	if ok and status == "available" and provider == "native" then return library, getter end
end

function API:HasNativeCombatLog()
	return nativeProvider() ~= nil
end

local function pack(...)
	return {n = select("#", ...), ...}
end

function API:GetCombatLogEventInfo(...)
	local count = select("#", ...)
	-- A retained native last-event is never a substitute for a missing callback.
	if count < 8 then return end
	local library, getter = nativeProvider()
	if not library then return ... end
	local result = pack(pcall(getter, library, ...))
	if not result[1] or result.n ~= count + 1 then return ... end
	for index = 1, count do
		if not rawequal(result[index + 1], (select(index, ...))) then return ... end
	end
	return unpack(result, 2, result.n)
end
