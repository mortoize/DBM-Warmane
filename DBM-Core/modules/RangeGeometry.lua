-- DBM-owned, request-scoped world geometry for the group radar only.
-- No event frame, persistent unit cache, timer, map mutation or global shim.
local _, private = ...
local Geometry = {}
private.RangeGeometry = Geometry

local type, rawget, pcall, select = type, rawget, pcall, select
local globals = _G
local abs, floor, huge = math.abs, math.floor, math.huge
local identityFields = {guid = "UnitGUID", exists = "UnitExists", visible = "UnitIsVisible",
	vehicle = "UnitInVehicle", taxi = "UnitOnTaxi"}

local function finite(value)
	return type(value) == "number" and value == value and abs(value) < huge
end

local function present(value)
	return value == true or finite(value) and value > 0
end

local function positionResult(...)
	if select("#", ...) ~= 4 then return end
	local x, y, z, map = ...
	if finite(x) and finite(y) and finite(z) and finite(map) and map >= 0 and map == floor(map) then
		return x, y, z, map
	end
end

local function readPosition(getter, unit)
	return positionResult(getter(unit))
end

local function identity(context, unit)
	if not present(context.exists(unit)) or not present(context.visible(unit)) then return end
	-- Vehicle and taxi coordinates have not been qualified for the spread radar.
	if context.vehicle(unit) or context.taxi(unit) then return end
	if context.transport and context.transport(unit) then return end
	local guid = context.guid(unit)
	if type(guid) == "string" and guid ~= "" then return guid end
end

local function unchanged(context)
	return rawget(globals, "UnitPosition") == context.position
		and rawget(globals, "UnitGUID") == context.guid
		and rawget(globals, "UnitExists") == context.exists
		and rawget(globals, "UnitIsVisible") == context.visible
		and rawget(globals, "UnitInVehicle") == context.vehicle
		and rawget(globals, "UnitOnTaxi") == context.taxi
		and rawget(globals, "UnitOnTransport") == context.transport
end

local function begin(context)
	context.playerGUID = identity(context, "player")
	if not context.playerGUID then return end
	local x, y, z, map = readPosition(context.position, "player")
	if not map or identity(context, "player") ~= context.playerGUID or not unchanged(context) then return end
	context.x, context.y, context.z, context.map = x, y, z, map
	return context
end

function Geometry:Begin()
	local position = rawget(globals, "UnitPosition")
	if type(position) ~= "function" then return end
	local context = {position = position}
	for key, name in pairs(identityFields) do
		local f = rawget(globals, name)
		if type(f) ~= "function" then return end
		context[key] = f
	end
	local transport = rawget(globals, "UnitOnTransport")
	if transport ~= nil and type(transport) ~= "function" then return end
	context.transport = transport
	local ok, result = pcall(begin, context)
	if ok then return result end
end

local function vector(context, unit)
	if not unchanged(context) then return end
	local guid = identity(context, unit)
	if not guid or identity(context, "player") ~= context.playerGUID then return end
	local x, y, _, map = readPosition(context.position, unit)
	if map ~= context.map then return end
	-- Verify that the player origin did not move while callbacks/filters ran.
	-- A changed origin invalidates the whole native context for this update.
	local px, py, pz, playerMap = readPosition(context.position, "player")
	if px ~= context.x or py ~= context.y or pz ~= context.z or playerMap ~= context.map then
		context.invalid = true
		return
	end
	if identity(context, unit) ~= guid or identity(context, "player") ~= context.playerGUID
		or not unchanged(context) then return end
	-- Native axes: north/west. Existing radar axes: east/south.
	local dx, dy = context.y - y, context.x - x
	local squared = dx * dx + dy * dy
	if not finite(squared) then return end
	return squared ^ 0.5, dx, dy
end

function Geometry:GetVector(context, unit)
	if not context or context.invalid then return end
	local ok, distance, dx, dy = pcall(vector, context, unit)
	if ok then return distance, dx, dy end
end
