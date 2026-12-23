-- Private lab for the Flue Battery Carrier (GitHub #24 step G) and the Flak Stack airburst.
-- Values: owner-accepted step R table (2026-12-22). Runner: tools/check_flue.py.
local p, blue
local failed = false
local function check(ok, message)
    if failed then return end
    if not ok then failed = true; FatalError("AIRLAB FAILED: " .. message); return end
    print("AIRLAB PASSED: " .. message)
end
local function note(m) print("AIRLAB NOTE: " .. m) end
local function capture(n) print("AIRLAB CAPTURE: " .. n) end
local function later(s, f) Trigger.AfterDelay(DateTime.Seconds(s), function() if not failed then f() end end) end
local function count(kind) return #p.GetActorsByType(kind) end

local AA_HIT, SKIMMER_HP = 900, 10000
local HOME = CPos.New(40, 36)

local function airborne(kind, cell, facing, owner)
    return Actor.Create(kind, true, { Owner = owner, Location = cell, Facing = facing,
        CenterPosition = Map.CenterOfCell(cell) + WVec.New(0, 0, Actor.CruiseAltitude(kind)) })
end

-- 1. The Factory builds one fc.flue for 650.
local function produce(nextStep)
    local cash = p.Cash
    check(p.Build({ "fc.flue" }, function(actors)
        check(#actors == 1 and actors[1].Type == "fc.flue", "Factory produces one fc.flue")
        check(cash - p.Cash == 650, "fc.flue costs 650 (paid " .. (cash - p.Cash) .. ")")
        Camera.Position = actors[1].CenterPosition
        capture("flue-produced")
        later(1, function() actors[1].Destroy(); nextStep() end)
    end), "vehicle queue accepts fc.flue")
end

-- 2. Air: the Flue auto-targets a hovering enemy Skimmer; 900 per hit in pairs 3 ticks apart; kill on hit 12.
local function antiAir(flue, nextStep)
    local cell = CPos.New(HOME.X - 5, HOME.Y - 2)
    local unit = airborne("fc.skimmer", cell, Angle.East, blue)
    unit.Stance = "HoldFire"
    Camera.Position = Map.CenterOfCell(CPos.New(HOME.X - 2, HOME.Y - 1))
    local hits, wrong, times = 0, 0, {}
    Trigger.OnDamaged(unit, function(_, attacker, amount)
        if amount <= 0 then return end
        hits = hits + 1
        times[#times + 1] = DateTime.GameTime
        if attacker ~= flue then wrong = wrong + 1 end
        if amount ~= AA_HIT and amount ~= SKIMMER_HP - (hits - 1) * AA_HIT then wrong = wrong + 1 end
        if hits == 3 then capture("flue-airburst-on-skimmer") end
    end)
    Trigger.OnKilled(unit, function()
        local gaps, pairs3 = {}, 0
        for i = 2, #times do
            gaps[#gaps + 1] = times[i] - times[i - 1]
            if times[i] - times[i - 1] == 3 then pairs3 = pairs3 + 1 end
        end
        note("AA hit gaps (ticks): " .. table.concat(gaps, ","))
        local expected = math.ceil(SKIMMER_HP / AA_HIT)
        check(hits == expected and wrong == 0, "skimmer dies to FCFlueAA on hit " .. hits .. " (expected " .. expected
            .. ", odd hits " .. wrong .. ")")
        check(pairs3 >= math.floor(expected / 2), "FCFlueAA fires in bursts of 2, 3 ticks apart (" .. pairs3 .. " pairs)")
        later(3, nextStep)
    end)
    later(20, function() check(unit.IsDead, "Flue kills a hovering skimmer within 20 s") end)
end

-- 3./4. Ground fallback: nothing at 6 cells (range 5c0); at 4 cells first hit = 1600 x Versus.
local function ground(flue, kind, expected, nextStep)
    local target = Actor.Create(kind, true, { Owner = blue, Location = CPos.New(HOME.X + 6, HOME.Y), Facing = Angle.West })
    target.Stance = "HoldFire"
    Camera.Position = Map.CenterOfCell(CPos.New(HOME.X + 3, HOME.Y))
    local first, hits = nil, 0
    Trigger.OnDamaged(target, function(_, attacker, amount)
        if attacker == flue and amount > 0 then hits = hits + 1; first = first or amount end
    end)
    later(5, function()
        check(hits == 0, kind .. " at 6 cells is out of FCFlueAG range (" .. hits .. " hits)")
        target.Move(CPos.New(HOME.X + 4, HOME.Y))
        later(6, function()
            check(first == expected, kind .. " takes " .. expected .. " from FCFlueAG at 4 cells, got " .. tostring(first))
            capture("flue-ground-" .. kind)
            later(2, function() target.Destroy(); later(1, nextStep) end)
        end)
    end)
end

-- 5. Turret traverse: one target at a time around the Flue; capture the turret on each.
local function traverse(flue, nextStep)
    local spots = { { 0, -4, "north" }, { 3, 3, "southeast" }, { -4, 0, "west" }, { -3, 3, "southwest" } }
    local i = 0
    local function step()
        i = i + 1
        if i > #spots then nextStep(); return end
        local s = spots[i]
        local t = Actor.Create("fc.scout", true, { Owner = blue, Location = CPos.New(HOME.X + s[1], HOME.Y + s[2]) })
        t.Stance = "HoldFire"
        Camera.Position = flue.CenterPosition
        later(1, function() flue.Attack(t, false, true) end)
        later(3, function() capture("flue-turret-" .. s[3]) end)
        later(5, function()
            flue.Stop(); t.Destroy()
            later(1, step)
        end)
    end
    step()
end

-- 6. Drive (move loop) and death: the wreck spawns.
local function drive(flue, nextStep)
    flue.Move(CPos.New(HOME.X - 6, HOME.Y + 4))
    later(1, function() Camera.Position = flue.CenterPosition; capture("flue-moving") end)
    later(6, function()
        Camera.Position = flue.CenterPosition
        local husks = count("fc.flue.husk")
        flue.Kill()
        Trigger.AfterDelay(6, function() capture("flue-death-burst") end)
        later(1, function()
            check(count("fc.flue.husk") == husks + 1, "fc.flue death leaves fc.flue.husk")
            capture("flue-wreck")
            later(2, nextStep)
        end)
    end)
end

-- 7. Flak Stack with the new airburst: still 900 per hit, still kills a skimmer.
local function flak(nextStep)
    local stack = Actor.Create("fc.flak", true, { Owner = p, Location = CPos.New(30, 48) })
    later(3, function()
        local unit = airborne("fc.skimmer", CPos.New(26, 48), Angle.East, blue)
        unit.Stance = "HoldFire"
        Camera.Position = Map.CenterOfCell(CPos.New(28, 47))
        local hits, wrong = 0, 0
        Trigger.OnDamaged(unit, function(_, _, amount)
            if amount <= 0 then return end
            hits = hits + 1
            if amount ~= AA_HIT and amount ~= SKIMMER_HP - (hits - 1) * AA_HIT then wrong = wrong + 1 end
            if hits == 3 then capture("flak-airburst-on-skimmer") end
        end)
        Trigger.OnKilled(unit, function()
            check(hits == 12 and wrong == 0, "Flak Stack still kills a skimmer in 12 hits of 900 (" .. hits .. ", odd " .. wrong .. ")")
            stack.Destroy()
            later(2, nextStep)
        end)
        later(20, function() check(unit.IsDead, "Flak Stack kills a skimmer within 20 s") end)
    end)
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    blue = Player.GetPlayer("Blue")
    p.Cash = 20000
    produce(function()
        local flue = Actor.Create("fc.flue", true, { Owner = p, Location = HOME, Facing = Angle.East })
        later(2, function() antiAir(flue, function()
            ground(flue, "fc.scout", 960, function()
                ground(flue, "fc.tank", 160, function()
                    traverse(flue, function() drive(flue, function() flak(function()
                        print("AIRLAB PASSED: suite complete")
                    end) end) end)
                end)
            end)
        end) end)
    end)
end
