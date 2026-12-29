-- Private lab for the Crucible Spire (GitHub #22 step G). Values: owner-accepted step R table (2026-12-24).
-- Runner: tools/check_spire.py (map: the check_mobile_hq fixture with HQ, 3 generators, processor, factory).
-- AttackTesla timing (engine): a volley fires up to 3 charges ChargeDelay (3) ticks apart after the
-- 22-tick initial charge; the 120-tick recharge restarts after the last shot, so volleys are ~143 ticks apart.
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
local function look(cell) Camera.Position = Map.CenterOfCell(cell) end

local HOME = CPos.New(40, 36)
local HEAVY_HIT, INFANTRY_HIT = 10200, 3400      -- 8500 x Heavy 120 / None 40
local TANK_HP, TROOPER_HP = 46000, 6000

-- 1. The defense queue starts fc.spire with Factory + HQ; completion spends exactly 1200.
local function produce(nextStep)
    local cash = p.Cash
    p.Build({ "fc.spire" })
    Trigger.AfterDelay(2, function()
        if failed then return end
        check(p.IsProducing("fc.spire"), "defense queue accepts fc.spire with Factory and HQ")
    end)
    local waited = 0
    local function poll()
        if failed then return end
        if cash - p.Cash >= 1200 then
            later(2, function()
                check(cash - p.Cash == 1200, "fc.spire production spends exactly 1200 (spent " .. (cash - p.Cash) .. ")")
                nextStep()
            end)
            return
        end
        waited = waited + 5
        if waited > 180 then check(false, "fc.spire production finished within 180 s (spent " .. (cash - p.Cash) .. ")"); return end
        later(5, poll)
    end
    later(5, poll)
end

-- Record the Spire's hits on one target.
local function watch(target, spire)
    local log = { hits = {}, times = {}, wrong = 0 }
    Trigger.OnDamaged(target, function(_, attacker, amount)
        if amount <= 0 then return end
        if attacker ~= spire then log.wrong = log.wrong + 1; return end
        log.hits[#log.hits + 1] = amount
        log.times[#log.times + 1] = DateTime.GameTime
    end)
    return log
end

local function gaps(times)
    local out = {}
    for i = 2, #times do out[#out + 1] = times[i] - times[i - 1] end
    return out
end

-- 3. vs Heavy: out of range at 10 cells; at 6 cells 10200 per hit in volleys of 3; the K-6 dies on hit 5.
local function heavy(spire, nextStep)
    local tank = Actor.Create("fc.tank", true, { Owner = blue, Location = CPos.New(HOME.X + 10, HOME.Y), Facing = Angle.West })
    tank.Stance = "HoldFire"
    local log = watch(tank, spire)
    look(CPos.New(HOME.X + 4, HOME.Y))
    later(5, function()
        check(#log.hits == 0, "K-6 at 10 cells is outside the 8c512 arc range (" .. #log.hits .. " hits)")
        tank.Move(CPos.New(HOME.X + 6, HOME.Y))
        local shots = 0
        Trigger.OnDamaged(tank, function(_, attacker, amount)
            if attacker ~= spire or amount <= 0 then return end
            shots = shots + 1
            if shots == 1 then capture("spire-arc-on-tank") end
        end)
        -- The charge animation runs during the 22 ticks before each volley.
        Trigger.AfterDelay(DateTime.Seconds(2) + 10, function() if not failed and shots == 0 then capture("spire-charging") end end)
        Trigger.OnKilled(tank, function()
            local g = gaps(log.times)
            note("K-6 hit amounts: " .. table.concat(log.hits, ",") .. "; gaps (ticks): " .. table.concat(g, ","))
            local odd = log.wrong
            for i, a in ipairs(log.hits) do
                local remaining = TANK_HP - (i - 1) * HEAVY_HIT
                if a ~= HEAVY_HIT and a ~= remaining then odd = odd + 1 end
            end
            local expected = math.ceil(TANK_HP / HEAVY_HIT)
            check(#log.hits == expected and odd == 0,
                "K-6 dies to FCSpireArc on hit " .. #log.hits .. " (expected " .. expected .. ", odd hits " .. odd .. ")")
            check(#g >= 4 and g[1] <= 8 and g[2] <= 8, "first volley is 3 arcs a few ticks apart (" .. table.concat(g, ",") .. ")")
            check(g[3] >= 120 and g[3] <= 170, "volleys are ~143 ticks apart (120 recharge + 22 charge), got " .. tostring(g[3]))
            capture("spire-tank-killed")
            later(3, nextStep)
        end)
        later(25, function() check(tank.IsDead, "Spire kills a K-6 within 25 s") end)
    end)
end

-- 4. vs infantry: 3400 per hit, a Line Trooper dies on hit 2 (electric death).
local function infantry(spire, nextStep)
    local trooper = Actor.Create("fc.trooper", true, { Owner = blue, Location = CPos.New(HOME.X + 5, HOME.Y + 2) })
    trooper.Stance = "HoldFire"
    local log = watch(trooper, spire)
    look(CPos.New(HOME.X + 3, HOME.Y + 1))
    Trigger.OnKilled(trooper, function()
        Trigger.AfterDelay(3, function() capture("spire-trooper-electric-death") end)
        local odd = log.wrong
        for i, a in ipairs(log.hits) do
            if a ~= INFANTRY_HIT and a ~= TROOPER_HP - (i - 1) * INFANTRY_HIT then odd = odd + 1 end
        end
        check(#log.hits == 2 and odd == 0, "Line Trooper takes 3400 per arc and dies on hit 2 (" ..
            table.concat(log.hits, ",") .. ", odd " .. odd .. ")")
        later(4, nextStep)
    end)
    later(15, function() check(trooper.IsDead, "Spire kills a Line Trooper within 15 s") end)
end

-- 5. Damaged state while firing (damaged-idle / damaged-active).
local function damaged(spire, nextStep)
    spire.Health = math.floor(spire.MaxHealth * 0.4)
    look(spire.Location)
    later(2, function() capture("spire-damaged-idle") end)
    later(3, function()
        local tank = Actor.Create("fc.tank", true, { Owner = blue, Location = CPos.New(HOME.X + 5, HOME.Y - 1) })
        tank.Stance = "HoldFire"
        local shots = 0
        Trigger.OnDamaged(tank, function(_, attacker, amount)
            if attacker == spire and amount > 0 then
                shots = shots + 1
                if shots == 1 then capture("spire-damaged-firing") end
            end
        end)
        later(6, function()
            check(shots >= 3, "damaged Spire still fires its volley (" .. shots .. " arcs)")
            spire.Stop()
            if not tank.IsDead then tank.Stop(); tank.Destroy() end
            spire.Health = spire.MaxHealth
            later(2, nextStep)
        end)
    end)
end

-- 6. Low power: with the generators gone the Spire is disabled and does not fire.
local function lowPower(spire, nextStep)
    for _, gen in ipairs({ Gen1, Gen2, Gen3 }) do if not gen.IsDead then gen.Kill() end end
    later(2, function()
        check(p.PowerState ~= "Normal", "losing the generators drops power (" .. p.PowerState .. ")")
        local tank = Actor.Create("fc.tank", true, { Owner = blue, Location = CPos.New(HOME.X + 5, HOME.Y) })
        tank.Stance = "HoldFire"
        local log = watch(tank, spire)
        look(CPos.New(HOME.X + 2, HOME.Y))
        later(8, function()
            capture("spire-low-power")
            check(#log.hits == 0, "a Spire without power does not fire (" .. #log.hits .. " hits in 8 s)")
            tank.Stop(); tank.Destroy()
            later(1, nextStep)
        end)
    end)
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    blue = Player.GetPlayer("Blue")
    p.Cash = 20000
    produce(function()
        -- 2. Placed Spire: make animation, 80 power.
        local spire = Actor.Create("fc.spire", true, { Owner = p, Location = HOME })
        look(HOME)
        Trigger.AfterDelay(12, function() capture("spire-make") end)
        later(4, function()
            check(spire.Power == -80, "fc.spire consumes 80 power (" .. tostring(spire.Power) .. ")")
            note("power state with the Spire placed: " .. p.PowerState)
            capture("spire-idle")
            heavy(spire, function() infantry(spire, function() damaged(spire, function() lowPower(spire, function()
                print("AIRLAB PASSED: suite complete")
            end) end) end) end)
        end)
    end)
end
