local _, private = ...

local twipe = table.wipe
local IsInGroup = private.IsInGroup
local UnitExists, UnitPlayerOrPetInRaid, UnitGUID =
	UnitExists, UnitPlayerOrPetInRaid, UnitGUID
local C_NamePlate = C_NamePlate -- https://github.com/FrostAtom/awesome_wotlk

local module = private:NewModule("TargetScanning")

--Traditional loop scanning method tables
local targetScans = {}
local bossuIdCache = {}
--UNIT_TARGET scanning method table
local unitScanCount = 0
local unitMonitor = {}
local repeatedScans = {}
local epoch = 0
local resetUnitEvents
local resolveTarget

local function validGUID(guid)
	return type(guid) == "string" and guid ~= ""
end

local function bindingCurrent(sample)
	return sample and sample.epoch == epoch and UnitGUID(sample.bossUnit) == sample.bossGUID
		and UnitGUID(sample.targetUnit) == sample.targetGUID and sample.epoch == epoch
end

local function readBossTarget(unit, guid)
	if not validGUID(guid) or UnitGUID(unit) ~= guid then return end
	local target = unit.."target"
	local sample = {epoch = epoch, bossUnit = unit, bossGUID = guid, targetUnit = target, targetGUID = UnitGUID(target)}
	local name = DBM:GetUnitFullName(target)
	if not bindingCurrent(sample) then return end
	-- Missing targets still expose the legacy unit tokens, but cannot produce
	-- an accepted target name without an identifiable current target.
	if not validGUID(sample.targetGUID) then name = nil end
	return name, target, unit, sample
end

function module:OnModuleEnd()
	epoch = epoch + 1
	twipe(targetScans)
	twipe(bossuIdCache)
	unitScanCount = 0
	twipe(unitMonitor)
	twipe(repeatedScans)
	if resetUnitEvents then resetUnitEvents() end
end

function module:StopModule(mod)
	-- Invalidate owned state before cancellation can reach other lifecycle code.
	-- Module-end epoch changes remain global; stopping one mod is not global.
	targetScans[mod] = nil
	for callback, record in pairs(repeatedScans) do
		if record.mod == mod then repeatedScans[callback] = nil end
	end
	self:BossUnitTargetScannerAbort(mod)
end

do
	local CL = DBM_COMMON_L

	local bossTargetuIds = {
		"boss1", "boss2", "boss3", "boss4", "boss5", "focus", "target", "mouseover"
	}

	local fullUids = {
		"boss1", "boss2", "boss3", "boss4", "boss5",-- "boss6", "boss7", "boss8", "boss9", "boss10",
		"mouseover", "target", "focus", "focustarget", "targettarget", "mouseovertarget",
		"party1target", "party2target", "party3target", "party4target",
		"raid1target", "raid2target", "raid3target", "raid4target", "raid5target", "raid6target", "raid7target", "raid8target", "raid9target", "raid10target",
		"raid11target", "raid12target", "raid13target", "raid14target", "raid15target", "raid16target", "raid17target", "raid18target", "raid19target", "raid20target",
		"raid21target", "raid22target", "raid23target", "raid24target", "raid25target", "raid26target", "raid27target", "raid28target", "raid29target", "raid30target",
		"raid31target", "raid32target", "raid33target", "raid34target", "raid35target", "raid36target", "raid37target", "raid38target", "raid39target", "raid40target",
	}
	if C_NamePlate then -- Custom
		fullUids = {
			"boss1", "boss2", "boss3", "boss4", "boss5",-- "boss6", "boss7", "boss8", "boss9", "boss10",
			"mouseover", "target", "focus", "focustarget", "targettarget", "mouseovertarget",
			"party1target", "party2target", "party3target", "party4target",
			"raid1target", "raid2target", "raid3target", "raid4target", "raid5target", "raid6target", "raid7target", "raid8target", "raid9target", "raid10target",
			"raid11target", "raid12target", "raid13target", "raid14target", "raid15target", "raid16target", "raid17target", "raid18target", "raid19target", "raid20target",
			"raid21target", "raid22target", "raid23target", "raid24target", "raid25target", "raid26target", "raid27target", "raid28target", "raid29target", "raid30target",
			"raid31target", "raid32target", "raid33target", "raid34target", "raid35target", "raid36target", "raid37target", "raid38target", "raid39target", "raid40target",
			-- Nameplates
			"nameplate1", "nameplate2", "nameplate3", "nameplate4", "nameplate5", "nameplate6", "nameplate7", "nameplate8", "nameplate9", "nameplate10",
			"nameplate11", "nameplate12", "nameplate13", "nameplate14", "nameplate15", "nameplate16", "nameplate17", "nameplate18", "nameplate19", "nameplate20",
			"nameplate21", "nameplate22", "nameplate23", "nameplate24", "nameplate25", "nameplate26", "nameplate27", "nameplate28", "nameplate29", "nameplate30",
			"nameplate31", "nameplate32", "nameplate33", "nameplate34", "nameplate35", "nameplate36", "nameplate37", "nameplate38", "nameplate39", "nameplate40"
		}
	end

	local function getBossTarget(guid, scanOnlyBoss, preferredUnit)
		if not validGUID(guid) then return end
		local unit = preferredUnit or bossuIdCache[guid] or "boss1"
		local name, uid, bossuid, sample
		if UnitGUID(unit) == guid then
			name, uid, bossuid, sample = readBossTarget(unit, guid)
			if not sample then return end
			bossuIdCache[guid] = unit
			if name then return name, uid, bossuid, sample end
		end
		-- The legacy path also resolves another alias when the cached boss is
		-- correct but its target name is unavailable. Keep that bounded retry.
		unit = DBM:GetUnitIdFromGUID(guid, scanOnlyBoss)
		if unit then
			name, uid, bossuid, sample = readBossTarget(unit, guid)
			if sample then bossuIdCache[guid] = unit end
		end
		return name, uid, bossuid, sample
	end

	resolveTarget = function(mod, cidOrGuid, scanOnlyBoss)
		local name, uid, bossuid, sample
		local queryEpoch = epoch
		DBM:Debug("GetBossTarget firing for :"..tostring(mod).." "..tostring(cidOrGuid).." "..tostring(scanOnlyBoss), 3)
		if type(cidOrGuid) == "number" then
			local unit = bossuIdCache[cidOrGuid] or "boss1"
			if mod:GetUnitCreatureId(unit) ~= cidOrGuid then
				unit = nil
				for _, candidate in ipairs(scanOnlyBoss and bossTargetuIds or fullUids) do
					if mod:GetUnitCreatureId(candidate) == cidOrGuid then unit = candidate; break end
				end
			end
			if unit then
				local guid = UnitGUID(unit)
				if validGUID(guid) then
					name, uid, bossuid, sample = getBossTarget(guid, scanOnlyBoss, unit)
					if sample and UnitGUID(unit) == guid and mod:GetUnitCreatureId(unit) == cidOrGuid and bindingCurrent(sample) then
						bossuIdCache[cidOrGuid] = unit
					else
						return
					end
				end
			end
		else
			name, uid, bossuid, sample = getBossTarget(cidOrGuid, scanOnlyBoss)
		end
		if uid then
			local cid = mod:GetUnitCreatureId(uid)
			if cid == 24207 or cid == 80258 or cid == 87519 then return nil, nil, nil, nil, true end
		end
		if queryEpoch ~= epoch or sample and not bindingCurrent(sample) then return end
		return name, uid, bossuid, sample
	end

	function module:GetBossTarget(mod, cidOrGuid, scanOnlyBoss)
		local name, uid, bossuid, _, filtered = resolveTarget(mod, cidOrGuid, scanOnlyBoss)
		if filtered then return end
		return name, uid, bossuid
	end

	function module:GetBossUnitByCreatureId(mod, cid)
		for _, uId in ipairs(bossTargetuIds) do
			local guid = UnitGUID(uId)
			if mod:GetUnitCreatureId(uId) == cid and validGUID(guid) and UnitGUID(uId) == guid then
				return uId
			end
		end
		return "target"
	end

	local function current(request)
		local byMod = targetScans[request.mod]
		local byUnit = byMod and byMod[request.cid]
		return request.epoch == epoch and byUnit and byUnit[request.callback] == request
	end

	local function finish(request)
		if not current(request) then return end
		local byMod = targetScans[request.mod]
		local byUnit = byMod[request.cid]
		byUnit[request.callback] = nil
		if not next(byUnit) then byMod[request.cid] = nil end
		if not next(byMod) then targetScans[request.mod] = nil end
		-- Match the private generation too: ending this request cannot remove a
		-- replacement queued for the same public mod/CID/callback prefix.
		request.mod:UnscheduleMethod("BossTargetScanner", request.cid, request.callback,
			request.interval, request.times, request.onlyBoss, request.enemy, nil,
			request.filter, request.tankFilter, request.onlyPlayers, request)
	end

	function module:BossTargetScannerAbort(mod, cidOrGuid, returnFunc)
		cidOrGuid = cidOrGuid or mod.creatureId
		local byMod = targetScans[mod]
		local byUnit = byMod and byMod[cidOrGuid]
		local request = byUnit and byUnit[returnFunc]
		if request then finish(request) end
		DBM:Debug("Boss target scan for "..tostring(cidOrGuid).." should be aborting.", 2)
	end

	function module:BossTargetScanner(mod, cidOrGuid, returnFunc, scanInterval, scanTimes, scanOnlyBoss, isEnemyScan, isFinalScan, targetFilter, tankFilter, onlyPlayers, request)
		cidOrGuid = cidOrGuid or mod.creatureId
		if not cidOrGuid then return end
		if request then
			if type(request) ~= "table" or request.mod ~= mod or request.cid ~= cidOrGuid or request.callback ~= returnFunc or not current(request) then return end
		else
			local byMod = targetScans[mod]
			local byUnit = byMod and byMod[cidOrGuid]
			local previous = byUnit and byUnit[returnFunc]
			if previous then finish(previous) end
			byMod = targetScans[mod] or {}; targetScans[mod] = byMod
			byUnit = byMod[cidOrGuid] or {}; byMod[cidOrGuid] = byUnit
			request = {mod = mod, cid = cidOrGuid, callback = returnFunc, epoch = epoch, count = 0,
				interval = scanInterval or 0.05, times = scanTimes or 16, onlyBoss = scanOnlyBoss,
				enemy = isEnemyScan, filter = targetFilter, tankFilter = tankFilter, onlyPlayers = onlyPlayers}
			byUnit[returnFunc] = request
			DBM:Debug("Boss target scan started for "..cidOrGuid, 2)
		end
		request.count = request.count + 1
		scanInterval, scanTimes = request.interval, request.times
		local targetname, targetuid, bossuid, sample = resolveTarget(mod, cidOrGuid, scanOnlyBoss)
		if not current(request) then return end
		DBM:Debug("Boss target scan "..request.count.." of "..scanTimes..", found target "..(targetname or "nil").." using "..(bossuid or "nil"), 3)
		local function retry()
			if not current(request) then return end
			if request.count < scanTimes then
				mod:ScheduleMethod(scanInterval, "BossTargetScanner", cidOrGuid, returnFunc,
					scanInterval, scanTimes, scanOnlyBoss, isEnemyScan, nil, targetFilter, tankFilter, onlyPlayers, request)
			else
				finish(request)
			end
		end
		if targetname and targetname ~= CL.UNKNOWN and (not targetFilter or targetFilter ~= targetname) then
			if not IsInGroup() then scanTimes = 1 end
			local rejected = isEnemyScan and UnitIsFriend("player", targetuid)
				or onlyPlayers and not UnitIsPlayer("player", targetuid) or mod:IsTanking(targetuid, bossuid, nil, true)
			if not current(request) then return end
			if not bindingCurrent(sample) then return retry() end
			if rejected and not isFinalScan then
				if request.count < scanTimes then
					return retry()
				else
					return self:BossTargetScanner(mod, cidOrGuid, returnFunc, scanInterval, scanTimes,
						scanOnlyBoss, isEnemyScan, true, targetFilter, tankFilter, onlyPlayers, request)
				end
			end
			local blocked = tankFilter and mod:IsTanking(targetuid, bossuid, nil, true)
				or isFinalScan and isEnemyScan or onlyPlayers and not UnitIsPlayer("player", targetuid)
			if not current(request) then return end
			if not bindingCurrent(sample) then return retry() end
			finish(request)
			if blocked or request.epoch ~= epoch or not bindingCurrent(sample) then return end
			-- Preserve the existing callback's fourth argument (the interval).
			mod[returnFunc](mod, targetname, targetuid, bossuid, scanInterval)
			DBM:Debug("BossTargetScanner has ended for "..cidOrGuid, 2)
		else
			retry()
		end
	end

end

do
	-- UNIT_TARGET monitors are consumed before invoking an encounter callback.
	-- The scheduled abort carries this exact record, so a late abort cannot
	-- consume a replacement for the same unit token.
	local eventsRegistered = false
	resetUnitEvents = function()
		eventsRegistered = false
		module:UnregisterShortTermEvents()
	end

	local function validateGroupTarget(unit)
		return not IsInGroup() or UnitPlayerOrPetInRaid(unit) or UnitPlayerOrPetInParty(unit)
	end

	local function current(unit, record)
		return record and record.epoch == epoch and unitMonitor[unit] == record
	end

	local function consume(unit, record)
		if not current(unit, record) then return false end
		unitMonitor[unit] = nil
		unitScanCount = unitScanCount - 1
		record.mod:UnscheduleMethod("BossUnitTargetScannerAbort", unit, record)
		if unitScanCount == 0 then resetUnitEvents() end
		return true
	end

	local function notify(unit, record, allowTank)
		if not current(unit, record) then return end
		local name, target, _, sample = readBossTarget(unit, record.guid)
		if not name or not UnitExists(target) or not validateGroupTarget(target) then return end
		if not allowTank then
			local tanking, status = UnitDetailedThreatSituation(unit, target)
			if tanking or status == 3 then return end
		end
		local mod = DBM:GetModByName(record.modid)
		if mod ~= record.mod or not current(unit, record) or not bindingCurrent(sample) then return end
		if consume(unit, record) and record.epoch == epoch and bindingCurrent(sample) then
			mod[record.callback](mod, name, target, unit)
		end
	end

	function module:UNIT_TARGET_UNFILTERED(unit)
		local record = unitMonitor[unit]
		if record then notify(unit, record, record.allowTank) end
	end

	function module:BossUnitTargetScannerAbort(mod, unit, expected)
		if not unit then
			-- A mod may clear its own monitors without deleting another mod's.
			local owned = {}
			for token, record in pairs(unitMonitor) do
				if record.mod == mod then owned[token] = record end
			end
			for token, record in pairs(owned) do consume(token, record) end
			return
		end
		local record = unitMonitor[unit]
		if not record or record.mod ~= mod or expected and expected ~= record then return end
		if record.allowTank or not IsInGroup() then notify(unit, record, true) end
		consume(unit, record)
	end

	function module:BossUnitTargetScanner(mod, unit, returnFunc, scanTime, allowTank)
		local previous = unitMonitor[unit]
		local record = {mod = mod, modid = mod.id, callback = returnFunc, allowTank = allowTank,
			guid = UnitGUID(unit), epoch = epoch}
		unitMonitor[unit] = record
		if not previous then unitScanCount = unitScanCount + 1 end
		if previous then previous.mod:UnscheduleMethod("BossUnitTargetScannerAbort", unit, previous) end
		if not current(unit, record) then return end
		mod:ScheduleMethod(scanTime or 1.5, "BossUnitTargetScannerAbort", unit, record)
		if not eventsRegistered then
			eventsRegistered = true
			self:RegisterShortTermEvents("UNIT_TARGET_UNFILTERED")
		end
	end
end

do
	-- The public StopRepeatedScan callback key is intentionally retained. The
	-- generation distinguishes stop/restart and prevents an old callback from
	-- scheduling itself after an encounter callback replaces it.
	local function current(record)
		return record.epoch == epoch and repeatedScans[record.callback] == record
	end
	local function repeatedScanner(mod, cidOrGuid, returnFunc, scanInterval, scanOnlyBoss, includeTank, record)
		if not current(record) then return end
		local targetname, targetuid, bossuid, sample = resolveTarget(mod, cidOrGuid, scanOnlyBoss)
		if targetname and (includeTank or not mod:IsTanking(targetuid, bossuid, nil, true)) then
			if not current(record) then return end
			if bindingCurrent(sample) then
				local ok, failure = pcall(mod[returnFunc], mod, targetname, targetuid, bossuid)
				if not ok then
					if current(record) then repeatedScans[returnFunc] = nil end
					error(failure, 0)
				end
			end
		end
		if current(record) then
			mod:Schedule(scanInterval, repeatedScanner, mod, cidOrGuid, returnFunc, scanInterval, scanOnlyBoss, includeTank, record)
		end
	end

	function module:StartRepeatedScan(mod, cidOrGuid, returnFunc, scanInterval, scanOnlyBoss, includeTank)
		cidOrGuid = cidOrGuid or mod.creatureId
		local record = {epoch = epoch, callback = returnFunc, mod = mod}
		repeatedScans[returnFunc] = record
		repeatedScanner(mod, cidOrGuid, returnFunc, scanInterval or 0.1, scanOnlyBoss, includeTank, record)
	end

	function module:StopRepeatedScan(returnFunc)
		repeatedScans[returnFunc] = nil
	end
end
