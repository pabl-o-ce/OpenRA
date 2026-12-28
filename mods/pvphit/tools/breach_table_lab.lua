-- Private breach table (not shipped). check_breach_table.py prepends UNITS and TIMEOUT. One of every Kiln combat
-- unit attacks one enemy Baffle Wall or Kiln Fender segment; nothing shoots back. Values are never overridden.
-- Output: "AIRLAB NOTE: BREACH|unit|wall|hits|ticks from first to last hit|HP left|max HP" lines.
local p, blue

local function lane(index, unit, kind, done)
    local x, y = 10 + (index - 1) % 4 * 28, 12 + math.floor((index - 1) / 4) * 18
    local wall = Actor.Create(kind, true, { Owner = blue, Location = CPos.New(x + 5, y) })
    local max = wall.MaxHealth
    local id = unit.siege and "duel.siege" or unit.id
    local init = { Owner = p, Location = CPos.New(x, y), Facing = Angle.East }
    if unit.air then
        init.CenterPosition = Map.CenterOfCell(CPos.New(x, y)) + WVec.New(0, 0, Actor.CruiseAltitude(id))
    end
    local a = Actor.Create(id, true, init)
    if a.HasProperty("Stance") then a.Stance = "HoldFire" end
    local hits, first, last, foreign = 0, nil, 0, false
    Trigger.OnDamaged(wall, function(_, attacker, amount)
        if amount <= 0 then return end
        if attacker ~= a then foreign = true end
        hits = hits + 1
        first = first or DateTime.GameTime
        last = DateTime.GameTime
    end)
    local start = DateTime.GameTime
    local function tick()
        if wall.IsDead or DateTime.GameTime - start >= DateTime.Seconds(TIMEOUT) then
            if foreign then FatalError("AIRLAB FAILED: another unit hit the wall of " .. unit.id); return end
            print(string.format("AIRLAB NOTE: BREACH|%s|%s|%d|%d|%d|%d", unit.id, kind, hits, first and last - first or 0,
                wall.IsDead and 0 or wall.Health, max))
            done()
            return
        end
        if a.IsIdle and a.HasProperty("Attack") then a.Attack(wall, not unit.siege, true) end
        Trigger.AfterDelay(DateTime.Seconds(2), tick)
    end
    Trigger.AfterDelay(DateTime.Seconds(2), tick)
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    blue = Player.GetPlayer("Blue")
    Camera.Position = Map.CenterOfCell(CPos.New(40, 40))
    Trigger.AfterDelay(25, function()
        local left, index = #UNITS * 2, 0
        for _, unit in ipairs(UNITS) do
            for _, kind in ipairs({ "fc.baffle", "fc.fender" }) do
                index = index + 1
                lane(index, unit, kind, function()
                    left = left - 1
                    if left == 0 then print("AIRLAB PASSED: suite complete") end
                end)
            end
        end
    end)
end
