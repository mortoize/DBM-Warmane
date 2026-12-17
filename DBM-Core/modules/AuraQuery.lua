-- Demand-only common fields for InfoFrame. Public legacy11/New10 aura tuples,
-- their rank/consolidate fields, and other consumers' scan limits stay owned
-- by DBM's original wrappers. No event frame, aura cache or background scan.
local _, private = ...
-- Whole-InfoFrame host profiling found material validation/projection work.
-- Keep this session-only pilot explicit until the current client's complete
-- workload has been qualified; namespace presence alone is not a speed test.
local Query = {strategy = "index", enabled = false}
private.AuraQuery = Query

function Query:SetProvider(provider, strategy)
	if provider ~= "native" and provider ~= "legacy" then return false end
	if strategy ~= nil and strategy ~= "index" and strategy ~= "bulk" then return false end
	self.enabled = provider == "native"
	self.strategy = strategy or "index"
	return true
end

local globals = _G
local type, rawget, pcall, select, rawequal = type, rawget, pcall, select, rawequal
local huge = math.huge
local cachedLibrary, cachedMinor, cachedContract

local function finite(value)
	return type(value) == "number" and value == value and value > -huge and value < huge
end

local function present(value)
	return value == true or value == 1
end

local function resolve()
	local stub = rawget(globals, "LibStub")
	local ok, library, minor
	if type(stub) == "table" and type(rawget(stub, "GetLibrary")) == "function" then
		ok, library, minor = pcall(rawget(stub, "GetLibrary"), stub, "LibMortoizeWrathAPI-1.0", true)
	elseif type(stub) == "function" then
		ok, library, minor = pcall(stub, "LibMortoizeWrathAPI-1.0", true)
	end
	if not ok or type(library) ~= "table" or rawget(library, "API_VERSION") ~= 1 then return end
	local contract = rawget(library, "GetContractVersion")
	if type(contract) ~= "function" then return end
	if not rawequal(library, cachedLibrary) or not rawequal(minor, cachedMinor) or not rawequal(contract, cachedContract) then
		local success, version = pcall(contract, library)
		if not success or version ~= 1 then return end
		cachedLibrary, cachedMinor, cachedContract = library, minor, contract
	end
	return library
end

local function binding(context, unit)
	if not present(context.exists(unit)) or not present(context.visible(unit)) then return end
	local guid = context.guid(unit)
	if type(guid) == "string" and guid ~= "" then return guid end
end

local function unchanged(context)
	return rawget(globals, "UnitGUID") == context.guid
		and rawget(globals, "UnitExists") == context.exists
		and rawget(globals, "UnitIsVisible") == context.visible
end

local function validRow(row)
	if type(row) ~= "table" then return false end
	local name, id = rawget(row, "name"), rawget(row, "spellId")
	local count, expiry = rawget(row, "applications"), rawget(row, "expirationTime")
	return type(name) == "string" and name ~= "" and finite(id) and id > 0 and id % 1 == 0
		and finite(count) and count >= 0 and count % 1 == 0 and finite(expiry) and expiry >= 0
end

local function matches(row, ...)
	for i = 1, math.min(4, select("#", ...)) do
		local input = select(i, ...)
		if input == row.name or input == row.spellId then return true end
	end
	return false
end

local function find(self, unit, filter, ...)
	local library = resolve()
	if not library then return false end
	local method = rawget(library, self.strategy == "bulk" and "CaptureUnitAuras" or "ReadAuraByIndex")
	if type(method) ~= "function" then return false end
	local context = {guid = rawget(globals, "UnitGUID"), exists = rawget(globals, "UnitExists"), visible = rawget(globals, "UnitIsVisible")}
	if type(context.guid) ~= "function" or type(context.exists) ~= "function" or type(context.visible) ~= "function" then return false end
	local guid = binding(context, unit)
	if not guid then return false end
	local found
	if self.strategy == "bulk" then
		local status, snapshot = method(library, unit, filter, 60)
		if status ~= "ok" or type(snapshot) ~= "table" or snapshot.guid ~= guid
			or snapshot.filter ~= filter or snapshot.limit ~= 60 or snapshot.provider ~= "native"
			or not finite(snapshot.count) or snapshot.count < 0 or snapshot.count > 60 or snapshot.count % 1 ~= 0
			or type(snapshot.records) ~= "table" or type(snapshot.complete) ~= "boolean" then return false end
		if snapshot.count < 60 and not snapshot.complete then return false end
		for i = 1, snapshot.count do
			local row = rawget(snapshot.records, i)
			if not validRow(row) then return false end
			if not found and matches(row, ...) then found = row end
		end
		for key in pairs(snapshot.records) do
			if not finite(key) or key % 1 ~= 0 or key < 1 or key > snapshot.count then return false end
		end
	else
		for i = 1, 60 do
			local status, row = method(library, unit, i, filter)
			if status == "end" and row == nil then break end
			if status ~= "ok" or not validRow(row) then return false end
			if matches(row, ...) then found = row; break end
		end
	end
	if not unchanged(context) or binding(context, unit) ~= guid then return false end
	if found then return true, found.name, found.applications, found.expirationTime end
	return true
end

function Query:Find(unit, filter, ...)
	if self.enabled ~= true or type(unit) ~= "string" or unit == ""
		or (filter ~= "HELPFUL" and filter ~= "HARMFUL") then return false end
	-- The stock path does not resolve a library or read unit identity merely to
	-- learn that no indexed native getter exists.
	local namespace = rawget(globals, "C_UnitAuras")
	if type(namespace) ~= "table" then return false end
	local getter = rawget(namespace, filter == "HELPFUL" and "GetBuffDataByIndex" or "GetDebuffDataByIndex")
	if type(getter) ~= "function" and type(rawget(namespace, "GetAuraDataByIndex")) ~= "function" then return false end
	local ok, handled, name, count, expiry = pcall(find, self, unit, filter, ...)
	if ok and handled then return true, name, count, expiry end
	return false
end
