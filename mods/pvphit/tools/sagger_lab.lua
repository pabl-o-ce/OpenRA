-- Private lab for the Sagger Troop Carrier (GitHub #25 step G).
-- Values: owner-accepted step R table (2026-12-24). Runner: tools/check_sagger.py.
local p, blue
local failed = false
local function check(ok, message)
    if failed then return end
    if not ok then failed = true; FatalError("AIRLAB FAILED: " .. message); return end
    print("AIRLAB PASSED: " .. message)
end
local function note(m) print("AIRLAB NOTE: " .. m) end
local function capture(n) print("AIRLAB CAPTURE: " .. n) end
local function later(s, f)
    Trigger.AfterDelay(math.floor(s * 25 + 0.5), function() if not failed then f() end end)
end
local function count(kind) return #p.GetActorsByType(kind) end

local CAPACITY = 5
local HOME, DROP = CPos.New(30, 44), CPos.New(44, 44)
local GUN = CPos.New(40, 36)

-- Keep a unit in the middle of the screen, so the recording shows its hull at a fixed place.
local followed
local function follow(unit) followed = unit end
Tick = function()
    if followed and not followed.IsDead and followed.IsInWorld then Camera.Position = followed.CenterPosition end
end

-- 1. The Factory builds one fc.sagger for 800.
local function produce(nextStep)
    local cash = p.Cash
    check(p.Build({ "fc.sagger" }, function(actors)
        check(#actors == 1 and actors[1].Type == "fc.sagger", "Factory produces one fc.sagger")
        check(cash - p.Cash == 800, "fc.sagger costs 800 (paid " .. (cash - p.Cash) .. ")")
        follow(actors[1])
        later(1, function()
            capture("sagger-produced")
            later(1, function() follow(nil); actors[1].Stop(); actors[1].Destroy(); nextStep() end)
        end)
    end), "vehicle queue accepts fc.sagger")
end

-- 2. Cargo, ramp and tracks: drive empty; six troopers try to board and five fit; drive loaded; unload.
-- Boards facing north-east first so the ramp (rear) faces the camera.
local function cargo(nextStep)
    local s = Actor.Create("fc.sagger", true, { Owner = p, Location = CPos.New(HOME.X - 8, HOME.Y), Facing = Angle.East })
    local troopers = {}
    follow(s)
    later(1, function()
        note("phase empty-parked"); capture("ramp-empty-parked")
        later(1, function() note("phase empty-drive"); s.Move(HOME) end)
        later(2.5, function() capture("drive-empty") end)
    end)
    later(9, function()
        check(s.Location == HOME, "empty fc.sagger drives to the pickup point")
        for i = 1, CAPACITY + 1 do
            troopers[i] = Actor.Create("fc.trooper", true, { Owner = p, Location = CPos.New(HOME.X - 4 + i, HOME.Y + 2) })
        end
        later(1, function()
            note("phase boarding")
            for _, t in ipairs(troopers) do t.EnterTransport(s) end
        end)
        for i = 1, 8 do later(1 + i * 0.6, function() capture("ramp-boarding-" .. i .. "-aboard-" .. s.PassengerCount) end) end
    end)
    later(24, function()
        local outside = 0
        for _, t in ipairs(troopers) do if t.IsInWorld then outside = outside + 1 end end
        check(s.PassengerCount == CAPACITY and outside == 1, "fc.sagger carries " .. CAPACITY ..
            " troopers and refuses the sixth (aboard " .. s.PassengerCount .. ", outside " .. outside .. ")")
        capture("ramp-loaded-parked")
        print("AIRLAB INPUT: move,640,500 click,1 move,900,800")
    end)
    later(26, function()
        capture("loaded-selected-pips")
    end)
    later(27, function() note("phase loaded-drive"); s.Move(DROP) end)
    later(28.5, function() capture("drive-loaded-1") end)
    later(30, function() capture("drive-loaded-2") end)
    later(37, function()
        check(s.Location == DROP and s.PassengerCount == CAPACITY, "loaded fc.sagger drives to the drop point")
        capture("ramp-loaded-arrived")
    end)
    later(38, function() note("phase unloading"); s.UnloadPassengers(DROP) end)
    later(38.8, function() capture("ramp-unloading") end)
    later(46, function()
        local near = 0
        for _, t in ipairs(troopers) do
            if t.IsInWorld and not t.IsDead and (t.Location - DROP).Length <= 3 then near = near + 1 end
        end
        check(s.PassengerCount == 0 and near == CAPACITY, "fc.sagger unloads all " .. CAPACITY ..
            " at the drop point (aboard " .. s.PassengerCount .. ", near " .. near .. ")")
        capture("ramp-unloaded")
        later(1, function()
            follow(nil)
            s.Stop(); s.Destroy()
            for _, t in ipairs(troopers) do t.Stop(); t.Destroy() end
            later(1, nextStep)
        end)
    end)
end

-- 3. Gun: nothing at 5 cells (range 4c0); at 3 cells every full hit = 900 x Versus, 10 ticks apart.
local function gun(s, kind, expected, nextStep)
    local target = Actor.Create(kind, true, { Owner = blue, Location = CPos.New(GUN.X + 5, GUN.Y), Facing = Angle.West })
    target.Stance = "HoldFire"
    local hits, wrong, times = 0, 0, {}
    Trigger.OnDamaged(target, function(_, attacker, amount)
        if attacker ~= s or amount <= 0 or #times >= 5 then return end
        hits = hits + 1
        times[#times + 1] = DateTime.GameTime
        if amount ~= expected then wrong = wrong + 1; note(kind .. " hit " .. amount) end
    end)
    later(3, function()
        check(hits == 0, kind .. " at 5 cells is out of FCSaggerGun range (" .. hits .. " hits)")
        target.Move(CPos.New(GUN.X + 3, GUN.Y))
        later(6, function()
            local gaps, even = {}, true
            for i = 2, #times do
                gaps[#gaps + 1] = times[i] - times[i - 1]
                if gaps[#gaps] ~= 10 then even = false end
            end
            check(hits == 5 and wrong == 0, kind .. " takes " .. expected .. " per hit (" .. hits .. " hits, odd " .. wrong .. ")")
            check(even, kind .. " is hit every 10 ticks (" .. table.concat(gaps, ",") .. ")")
            capture("gun-" .. kind)
            later(1, function()
                if not target.IsDead then target.Stop(); target.Destroy() end
                later(1, nextStep)
            end)
        end)
    end)
end

-- 4. A hovering enemy aircraft in range is ignored.
local function air(s, nextStep)
    local cell = CPos.New(GUN.X - 2, GUN.Y)
    local unit = Actor.Create("fc.skimmer", true, { Owner = blue, Location = cell, Facing = Angle.East,
        CenterPosition = Map.CenterOfCell(cell) + WVec.New(0, 0, Actor.CruiseAltitude("fc.skimmer")) })
    unit.Stance = "HoldFire"
    local hits = 0
    Trigger.OnDamaged(unit, function(_, _, amount) if amount > 0 then hits = hits + 1 end end)
    later(5, function()
        check(hits == 0, "fc.sagger does not fire at a hovering skimmer 2 cells away")
        unit.Stop(); unit.Destroy()
        later(1, nextStep)
    end)
end

-- 5. Turret traverse with a parked hull; the recording gives the flash position at each bearing.
local function traverse(s, nextStep)
    local spots = { { 3, 0, "east" }, { 0, -3, "north" }, { -3, 0, "west" }, { 0, 3, "south" }, { 2, 2, "southeast" } }
    local i = 0
    local function step()
        i = i + 1
        if i > #spots then nextStep(); return end
        local spot = spots[i]
        local t = Actor.Create("fc.tank", true, { Owner = blue, Location = CPos.New(GUN.X + spot[1], GUN.Y + spot[2]) })
        t.Stance = "HoldFire"
        local hits = 0
        Trigger.OnDamaged(t, function(_, a, amount) if a == s and amount > 0 then hits = hits + 1 end end)
        later(1.5, function() note("phase fire-" .. spot[3]); capture("turret-" .. spot[3]) end)
        later(4, function()
            check(hits > 0, "turret engages " .. spot[3] .. " (" .. hits .. " hits)")
            t.Stop(); t.Destroy()
            later(1, step)
        end)
    end
    step()
end

-- 6. Death with five aboard: passengers die, the wreck stays.
local function death(s, nextStep)
    local troopers = {}
    for i = 1, CAPACITY do
        troopers[i] = Actor.Create("fc.trooper", true, { Owner = p, Location = CPos.New(GUN.X - 3 + i, GUN.Y + 2) })
        troopers[i].EnterTransport(s)
    end
    later(15, function()
        check(s.PassengerCount == CAPACITY, "five troopers aboard before the death test")
        local husks = count("fc.sagger.husk")
        note("phase death")
        s.Kill()
        Trigger.AfterDelay(6, function() capture("sagger-death-burst") end)
        later(2, function()
            local dead = 0
            for _, t in ipairs(troopers) do if t.IsDead then dead = dead + 1 end end
            check(dead == CAPACITY and count("fc.trooper") == 0, "all passengers die with fc.sagger (" .. dead .. ")")
            check(count("fc.sagger.husk") == husks + 1, "fc.sagger death leaves fc.sagger.husk")
            capture("sagger-wreck")
            later(2, nextStep)
        end)
    end)
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    blue = Player.GetPlayer("Blue")
    p.Cash = 20000
    produce(function() cargo(function()
        local s = Actor.Create("fc.sagger", true, { Owner = p, Location = GUN, Facing = Angle.East })
        Camera.Position = Map.CenterOfCell(GUN)
        later(1, function()
            gun(s, "fc.trooper", 1080, function() gun(s, "fc.scout", 360, function() gun(s, "fc.tank", 90, function()
                air(s, function() traverse(s, function() death(s, function()
                    print("AIRLAB PASSED: suite complete")
                end) end) end)
            end) end) end)
        end)
    end) end)
end
