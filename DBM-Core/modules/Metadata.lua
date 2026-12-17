local _, private = ...

-- Cold display projections only. The nine-value spell wrapper still owns
-- rank, mana cost, power type, original argument identity and hasted cast time.
local metadata = {}
private.Metadata = metadata
local globals = _G
local type, rawget, pcall = type, rawget, pcall
local huge = math.huge

local function finite(value)
	return type(value) == "number" and value == value and value > -huge and value < huge
end

local function validIcon(value)
	-- These consumers feed stock SetTexture/inline icon paths. A numeric fileID
	-- is not qualified merely because a modern metadata field calls it iconID.
	return type(value) == "string" and value ~= ""
end

local function nativeSpell(spellId, field)
	if not finite(spellId) or spellId <= 0 or spellId % 1 ~= 0 then return end
	local namespace = rawget(globals, "C_Spell")
	if type(namespace) ~= "table" then return end
	local key = field == "name" and "GetSpellName" or "GetSpellTexture"
	local getter = rawget(namespace, key)
	local value
	if type(getter) == "function" then
		local ok, result = pcall(getter, spellId)
		if ok then value = result end
	else
		key = "GetSpellInfo"
		getter = rawget(namespace, "GetSpellInfo")
		if type(getter) ~= "function" then return end
		local ok, result = pcall(getter, spellId)
		if ok and type(result) == "table" then value = rawget(result, field == "name" and "name" or "iconID") end
	end
	if rawget(globals, "C_Spell") ~= namespace or rawget(namespace, key) ~= getter then return end
	if field == "name" then
		if type(value) == "string" and value ~= "" then return value end
	elseif validIcon(value) then
		return value
	end
end

function metadata:SpellName(spellId)
	local value = nativeSpell(spellId, "name")
	if value ~= nil then return value end
	return (GetSpellInfo(spellId))
end

function metadata:SpellIcon(spellId)
	local value = nativeSpell(spellId, "icon")
	if value ~= nil then return value end
	local _, _, icon = GetSpellInfo(spellId)
	return icon
end

-- BossBanner needs only these three cached fields. Querying an uncached item
-- remains the original GetItemInfo call and original loot-link fallback; an
-- Instant/DBC result is not cache readiness and never starts another request.
local function cachedLoot(itemLink)
	if type(itemLink) ~= "string" then return end
	local itemId = tonumber(itemLink:match("item:(%d+)"))
	if not itemId or itemId <= 0 then return end
	local namespace = rawget(globals, "C_Item")
	if type(namespace) ~= "table" then return end
	local cached, getter = rawget(namespace, "IsItemDataCachedByID"), rawget(namespace, "GetItemInfo")
	if type(cached) ~= "function" or type(getter) ~= "function" then return end
	if cached(itemId) ~= true then return end
	local name, _, rarity, _, _, _, _, _, _, icon = getter(itemLink)
	if type(name) ~= "string" or name == "" or not finite(rarity) or rarity < 0 or rarity % 1 ~= 0 or not validIcon(icon) then return end
	if rawget(globals, "C_Item") ~= namespace or rawget(namespace, "GetItemInfo") ~= getter
		or rawget(namespace, "IsItemDataCachedByID") ~= cached or cached(itemId) ~= true then return end
	return name, rarity, icon
end

function metadata:LootItem(itemLink)
	local ok, name, rarity, icon = pcall(cachedLoot, itemLink)
	if ok and name then return name, rarity, icon end
	local legacyName, _, legacyRarity, _, _, _, _, _, _, legacyIcon = GetItemInfo(itemLink)
	return legacyName, legacyRarity, legacyIcon
end

local function scalar(namespaceName, key, expected, ...)
	local namespace = rawget(globals, namespaceName)
	if type(namespace) ~= "table" then return end
	local getter = rawget(namespace, key)
	if type(getter) ~= "function" then return end
	local ok, value = pcall(getter, ...)
	if ok and type(value) == expected and rawget(globals, namespaceName) == namespace
		and rawget(namespace, key) == getter then return value end
end

function metadata:AddOnMetadata(addon, key)
	local value = scalar("C_AddOns", "GetAddOnMetadata", "string", addon, key)
	if value ~= nil then return value end
	return GetAddOnMetadata(addon, key)
end

function metadata:CVar(name)
	local value = scalar("C_CVar", "GetCVar", "string", name)
	if value ~= nil then return value end
	return GetCVar(name)
end

function metadata:CVarBool(name)
	local value = scalar("C_CVar", "GetCVarBool", "boolean", name)
	if value ~= nil then return value end
	return GetCVarBool(name)
end
