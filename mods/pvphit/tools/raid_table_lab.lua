-- Private raid table (not shipped). check_raid_table.py prepends UNITS, TARGETS and TIMEOUT. One of every Kiln combat
-- unit attacks one enemy building of each kind; nothing shoots back. Values are never overridden.
-- Output: "AIRLAB NOTE: RAID|unit|target|hits|ticks from first to last hit|HP left|max HP|power" lines.
local p, blue

local function lane(index, unit, kind, done)
    local x, y = 10 + (index - 1) % 4 * 28, 12 + math.floor((index - 1) / 4) * 18
    local target = Actor.Create(kind, true, { Owner = blue, Location = CPos.New(x + 5, y) })
    local max, power = target.MaxHealth, target.Power
    local id = unit.siege and "duel.siege" or unit.id
    local init = { Owner = p, Location = CPos.New(x, y), Facing = Angle.East }
    if unit.air then
        init.CenterPosition = Map.CenterOfCell(CPos.New(x, y)) + WVec.New(0, 0, Actor.CruiseAltitude(id))
    end
    local a = Actor.Create(id, true, init)
    if a.HasProperty("Stance") then a.Stance = "HoldFire" end
    local hits, first, last, foreign = 0, nil, 0, false
    Trigger.OnDamaged(target, function(_, attacker, amount)
        if amount <= 0 then return end
        if attacker ~= a then foreign = true end
        hits = hits + 1
        first = first or DateTime.GameTime
        last = DateTime.GameTime
    end)
    local start = DateTime.GameTime
    local function tick()
        if target.IsDead or DateTime.GameTime - start >= DateTime.Seconds(TIMEOUT) then
            if foreign then FatalError("AIRLAB FAILED: another unit hit the target of " .. unit.id); return end
            print(string.format("AIRLAB NOTE: RAID|%s|%s|%d|%d|%d|%d|%d", unit.id, kind, hits, first and last - first or 0,
                target.IsDead and 0 or target.Health, max, power))
            if not a.IsDead then a.Stop() end
            done()
            return
        end
        if a.IsIdle and a.HasProperty("Attack") then a.Attack(target, not unit.siege, true) end
        Trigger.AfterDelay(DateTime.Seconds(2), tick)
    end
    Trigger.AfterDelay(DateTime.Seconds(4), tick)  -- the construction animation is over by then
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    blue = Player.GetPlayer("Blue")
    Camera.Position = Map.CenterOfCell(CPos.New(25, 30))
    Trigger.AfterDelay(25, function()
        local left, index = #UNITS * #TARGETS, 0
        for _, unit in ipairs(UNITS) do
            for _, kind in ipairs(TARGETS) do
                index = index + 1
                lane(index, unit, kind, function()
                    left = left - 1
                    if left == 0 then print("AIRLAB PASSED: suite complete") end
                end)
            end
        end
        Trigger.AfterDelay(DateTime.Seconds(12), function() print("AIRLAB CAPTURE: raid") end)
    end)
end
