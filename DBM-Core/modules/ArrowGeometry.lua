local _, private = ...
local geometry = {enabled = false}
private.ArrowGeometry = geometry
local type, pcall = type, pcall
local huge = math.huge
local function finite(value)
	return type(value) == "number" and value == value and value > -huge and value < huge
end

local function sample(unit, point)
	local provider, facing = private.RangeGeometry, GetPlayerFacing
	if type(provider) ~= "table" or type(facing) ~= "function" then return end
	local guid, expected
	if not point then
		guid = UnitGUID
		if type(guid) ~= "function" then return end
		expected = guid(unit)
		if type(expected) ~= "string" or expected == "" then return end
	end
	local heading = facing()
	if not finite(heading) then return end
	local context = provider:Begin()
	if not context then return end
	local distance, dx, dy
	if point then
		if point.map ~= context.map or not finite(point.x) or not finite(point.y) then return end
		if point.mapInfo ~= GetMapInfo or point.floorInfo ~= GetCurrentMapDungeonLevel
			or point.mapName ~= point.mapInfo() or point.floor ~= point.floorInfo() then return end
		dx, dy = context.y - point.y, context.x - point.x
		distance = (dx * dx + dy * dy) ^ 0.5
	else
		distance, dx, dy = provider:GetVector(context, unit)
	end
	if not finite(distance) or not finite(dx) or not finite(dy) then return end
	-- Check the original player origin again after callbacks, even for a frozen
	-- destination. A frozen point never follows its former unit's later motion.
	if GetPlayerFacing ~= facing or facing() ~= heading or GetPlayerFacing ~= facing
		or provider:GetVector(context, "player") ~= 0 then return end
	if not point and (UnitGUID ~= guid or guid(unit) ~= expected
		or not UnitExists(unit) or not UnitIsVisible(unit)) then return end
	return distance, dx, dy, heading, context
end

function geometry:Get(unit, point)
	if self.enabled ~= true then return end
	local ok, distance, dx, dy, heading = pcall(sample, unit, point)
	if ok then return distance, dx, dy, heading end
end

function geometry:Capture(unit)
	if self.enabled ~= true or type(unit) ~= "string" then return end
	local ok, distance, dx, dy, _, context = pcall(sample, unit)
	if ok and distance and type(GetMapInfo) == "function" and type(GetCurrentMapDungeonLevel) == "function" then
		local mapOK, mapName = pcall(GetMapInfo)
		local floorOK, level = pcall(GetCurrentMapDungeonLevel)
		if mapOK and floorOK and type(mapName) == "string" and finite(level) then
			return {x = context.x - dy, y = context.y - dx, map = context.map,
				mapInfo = GetMapInfo, floorInfo = GetCurrentMapDungeonLevel, mapName = mapName, floor = level}
		end
	end
end
