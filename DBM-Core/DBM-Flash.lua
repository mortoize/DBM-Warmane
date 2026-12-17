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
local borderTextures
local style, reducedMotion = "fullscreen", false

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
		self:SetAlpha(reducedMotion and 1 or 0)
		return
	end
	self:SetAlpha(reducedMotion and 1 or -(elapsed / (duration / 2) - 1) ^ 2 + 1)
end)

local function showBorder(red, green, blue, alpha)
	if not borderTextures then
		borderTextures = {}
		for i = 1, 4 do borderTextures[i] = frame:CreateTexture(nil, "OVERLAY") end
		local top, bottom, left, right = unpack(borderTextures)
		top:SetPoint("TOPLEFT"); top:SetPoint("TOPRIGHT"); top:SetHeight(8)
		bottom:SetPoint("BOTTOMLEFT"); bottom:SetPoint("BOTTOMRIGHT"); bottom:SetHeight(8)
		left:SetPoint("TOPLEFT"); left:SetPoint("BOTTOMLEFT"); left:SetWidth(8)
		right:SetPoint("TOPRIGHT"); right:SetPoint("BOTTOMRIGHT"); right:SetWidth(8)
	end
	for _, texture in ipairs(borderTextures) do
		local native = texture.SetColorTexture
		if type(native) == "function" and pcall(native, texture, red, green, blue, alpha) then
			-- A prior legacy fallback may still tint this same owned texture.
			-- Native solid material and vertex tint multiply in the renderer.
			texture:SetVertexColor(1, 1, 1, 1)
		else
			texture:SetTexture("Interface\\Buttons\\WHITE8X8")
			texture:SetVertexColor(red, green, blue, alpha)
		end
		texture:Show()
	end
end

-- Explicit session display choice. Existing five profiles and the public
-- six-argument Show call retain their fullscreen/default motion behavior.
function flashFrame:SetStyle(value, noMotion)
	if value ~= "fullscreen" and value ~= "border" then return false end
	if noMotion ~= nil and type(noMotion) ~= "boolean" then return false end
	style, reducedMotion = value, noMotion == true
	self:Hide()
	return true
end

function flashFrame:Show(red, green, blue, dur, alpha, repeatFlash, owner)
	duration = dur or 0.4
	elapsed = 0
	totalRepeat = repeatFlash or 0
	-- The optional trailing token belongs to DBM's warning service. Six-argument
	-- callers keep the original unowned, last-writer behavior.
	activeOwner = type(owner) == "table" and owner or nil
	activeGeneration = activeOwner and activeOwner.generation
	activeModule = activeOwner and activeOwner.mod
	if borderTextures then for _, texture in ipairs(borderTextures) do texture:Hide() end end
	if style == "border" then
		frame:SetBackdropColor(0, 0, 0, 0)
		showBorder(red or 1, green or 0, blue or 0, alpha or 0.3)
	else
		frame:SetBackdropColor(red or 1, green or 0, blue or 0, alpha or 0.3)
	end
	frame:SetAlpha(reducedMotion and 1 or 0)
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
