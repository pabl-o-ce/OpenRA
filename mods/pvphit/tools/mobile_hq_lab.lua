-- Private lab for the mobile HQ (FC.HQ <-> FC.MHQ), the Refit repair interval and building armour
-- (owner decisions 2026-12-15). Runner: tools/check_mobile_hq.py.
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
local function one(kind) local a = p.GetActorsByType(kind); return a[1], #a end

-- 1. First hit of a lone tank on each target equals 5500 x Versus (Wood 65, Concrete 50).
local function armour(nextStep)
    local cases = { { "fc.factory", 3575, "Wood" }, { "fc.refit", 3575, "Wood" }, { "fc.flak", 2750, "Concrete" },
        { "fc.gatewatch", 2750, "Concrete" } }
    local i = 0
    local function step()
        i = i + 1
        if i > #cases then nextStep(); return end
        local c = cases[i]
        local target = Actor.Create(c[1], true, { Owner = blue, Location = CPos.New(40, 40) })
        local tank = Actor.Create("fc.tank", true, { Owner = p, Location = CPos.New(36, 41), Facing = Angle.East })
        local first, hits = nil, {}
        Trigger.OnDamaged(target, function(_, attacker, amount)
            if attacker == tank and amount > 0 then
                hits[#hits + 1] = amount
                if not first or amount > first then first = amount end
            end
        end)
        later(1, function() tank.Attack(target, false, true) end)
        later(8, function()
            note(c[1] .. " hits: " .. table.concat(hits, ","))
            check(first == c[2], c[1] .. " takes " .. c[2] .. " from a tank shell (" .. c[3] .. "), got " .. tostring(first))
            tank.Destroy(); target.Destroy()
            later(1, step)
        end)
    end
    step()
end

-- 2. Refit: a tank at half health repairs 1000 HP per 24 ticks.
local function repair(nextStep)
    local refit = one("fc.refit")
    local tank = Actor.Create("fc.tank", true, { Owner = p, Location = CPos.New(16, 31) })
    later(3, function()
        tank.Health = 23000
        local start = DateTime.GameTime
        tank.ReturnForRepair(refit)
        local function poll()
            if tank.Health >= tank.MaxHealth then
                local ticks = DateTime.GameTime - start
                note("refit repaired 23000 HP in " .. ticks .. " ticks (pure repair time 23 x 24 = 552)")
                check(ticks >= 552 and ticks <= 552 + 250, "Refit repairs 1000 HP per 24 ticks (" .. ticks .. " ticks incl. driving)")
                tank.Destroy()
                later(1, nextStep)
                return
            end
            if DateTime.GameTime - start > 1500 then check(false, "tank was not repaired within 60 s"); return end
            Trigger.AfterDelay(1, poll)
        end
        poll()
    end)
end

-- 3. HQ packs up, drives, sets up again; Factory builds a spare carrier for 2000 once a Refit exists.
local function mobile(nextStep)
    local hq = one("fc.hq")
    Camera.Position = hq.CenterPosition
    capture("hq-built")
    hq.Deploy()
    later(4, function()
        local mhq, n = one("fc.mhq")
        check(n == 1 and select(2, one("fc.hq")) == 0, "HQ packs up into one fc.mhq")
        capture("hq-packed")
        mhq.Move(CPos.New(30, 14))
        later(14, function()
            check(mhq.Location.X >= 28 and mhq.Location.X <= 32, "carrier drove to 30,14 (at " .. mhq.Location.X .. "," .. mhq.Location.Y .. ")")
            Camera.Position = mhq.CenterPosition
            capture("carrier-moved")
            mhq.Deploy()
            later(4, function()
                local hq2, n2 = one("fc.hq")
                check(n2 == 1 and select(2, one("fc.mhq")) == 0, "carrier sets up into fc.hq")
                note("new HQ at " .. hq2.Location.X .. "," .. hq2.Location.Y)
                later(3, function()
                    capture("hq-redeployed")
                    local cash = p.Cash
                    p.Build({ "fc.mhq" }, function(actors)
                        check(#actors == 1 and actors[1].Type == "fc.mhq", "Factory produces fc.mhq")
                        check(cash - p.Cash == 2000, "fc.mhq costs 2000 (paid " .. (cash - p.Cash) .. ")")
                        nextStep()
                    end)
                end)
            end)
        end)
    end)
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    blue = Player.GetPlayer("Blue")
    p.Cash = 20000
    armour(function() mobile(function()
        print("AIRLAB PASSED: suite complete")
    end) end)
end
