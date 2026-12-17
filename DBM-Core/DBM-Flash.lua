---------------
--  Globals  --
---------------
DBM.Flash = {}

--------------
--  Locals  --
--------------
local flashFrame = DBM.Flash
local frame, duration, elapsed, totalRepeat
local activeOwner, activeGeneration, activeModule

--------------------
--  Create Frame  --
--------------------
frame = CreateFrame("Frame", "DBMFlash", UIParent)
frame.backdropInfo = {
	bgFile = "Interface\\Tooltips\\UI-Tooltip-Background" -- 137056
}
frame:SetBackdrop(frame.backdropInfo)
frame:SetAllPoints(UIParent)
frame:SetFrameStrata("BACKGROUND")
frame:Hide()
frame:SetAlpha(0)

local function hideFlash()
	activeOwner, activeGeneration, activeModule = nil, nil, nil
	frame:Hide()
	-- OnHide may synchronously start another owned or public six-argument flash.
	-- Its Show/OnUpdate already owns alpha; the old hide must not overwrite it.
	if not frame:IsShown() then
		frame:SetAlpha(0)
	end
end

------------------------
--  OnUpdate Handler  --
------------------------
frame:SetScript("OnUpdate", function(self, e)
	elapsed = elapsed + e
	if elapsed >= duration then
		if totalRepeat == 0 then
			hideFlash()
			return
		end
		elapsed = 0
		totalRepeat = totalRepeat - 1
		self:SetAlpha(0)
		return
	end
	self:SetAlpha(-(elapsed / (duration / 2) - 1) ^ 2 + 1)
end)

function flashFrame:Show(red, green, blue, dur, alpha, repeatFlash, owner)
	duration = dur or 0.4
	elapsed = 0
	totalRepeat = repeatFlash or 0
	-- The optional trailing token belongs to DBM's warning service. Six-argument
	-- callers keep the original unowned, last-writer behavior.
	activeOwner = type(owner) == "table" and owner or nil
	activeGeneration = activeOwner and activeOwner.generation
	activeModule = activeOwner and activeOwner.mod
	frame:SetBackdropColor(red or 1, green or 0, blue or 0, alpha or 0.3)
	frame:SetAlpha(0)
	frame:Show()
end

function flashFrame:IsShown()
	return frame and frame:IsShown()
end

function flashFrame:Hide()
	hideFlash()
end

function flashFrame:HideOwned(owner)
	if type(owner) ~= "table" or owner ~= activeOwner or owner.generation ~= activeGeneration then
		return false
	end
	hideFlash()
	return true
end

function flashFrame:HideModule(mod)
	if not mod or not activeOwner or activeModule ~= mod then
		return false
	end
	hideFlash()
	return true
end

function flashFrame:HideOwnedActive()
	if not activeOwner then
		return false
	end
	hideFlash()
	return true
end
