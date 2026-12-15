-- Private generated laboratory for the Kiln Warden infantry. Runtime values are not overridden;
-- expected numbers are the owner-accepted table (docs/army-expansion/soldier-values-proposal.md, 2026-12-03).
local p, blue, neutral
local failed = false
local SPEC = {
    ["fc.trooper"] = { cost = 150, hp = 6000, reload = 20, none = 1650, light = 440, heavy = 110, inRange = 4, outRange = 7 },
    ["fc.breacher"] = { cost = 400, hp = 5500, reload = 55, none = 1250, light = 4250, heavy = 5000, inRange = 5, outRange = 7 },
    ["fc.engineer"] = { cost = 500, hp = 3000 },
}
local ORIGIN = CPos.New(12, 52)

local function check(ok, message)
    if failed then return end
    if not ok then failed = true; FatalError("INFLAB FAILED: " .. message); return end
    print("INFLAB PASSED: " .. message)
end
local function later(seconds, action)
    Trigger.AfterDelay(DateTime.Seconds(seconds), function() if not failed then action() end end)
end
local function laterTicks(ticks, action)
    Trigger.AfterDelay(ticks, function() if not failed then action() end end)
end
local function capture(name) print("INFLAB CAPTURE: " .. name) end
local function look(x, y) Camera.Position = Map.CenterOfCell(CPos.New(x, y)) end

-- One attacker against one target `dx` cells east; records damage and ticks of every hit.
local function duel(kind, targetKind, dx, seconds, done)
    local targetCell = CPos.New(ORIGIN.X + dx, ORIGIN.Y)
    local r = { hits = {}, ticks = {} }
    local unit = Actor.Create(kind, true, { Owner = p, Location = ORIGIN, Facing = Angle.East })
    local target = Actor.Create(targetKind, true, { Owner = blue, Location = targetCell })
    unit.Stance = "HoldFire"
    Trigger.OnDamaged(target, function(self, attacker, amount)
        if attacker == unit and amount > 0 then
            r.hits[#r.hits + 1] = amount
            r.ticks[#r.ticks + 1] = DateTime.GameTime
            print("INFLAB DAMAGE: " .. kind .. " -> " .. targetKind .. " " .. amount .. " at " .. DateTime.GameTime)
        end
    end)
    Trigger.AfterDelay(1, function() if not failed then unit.Attack(target, false, true) end end)
    later(seconds, function()
        done(r, function()
            if not unit.IsDead then unit.Stop(); unit.Destroy() end
            if not target.IsDead then target.Stop(); target.Destroy() end
        end)
    end)
end

local function weapons(kind, nextStep)
    local s = SPEC[kind]
    look(ORIGIN.X + 3, ORIGIN.Y)
    duel(kind, "inflab.target-none", s.inRange, 6, function(r, cleanup)
        check(#r.hits >= 3, kind .. " hits infantry repeatedly (" .. #r.hits .. " hits)")
        check(r.hits[1] == s.none, kind .. " infantry hit is " .. s.none .. " (got " .. tostring(r.hits[1]) .. ")")
        check(r.ticks[2] - r.ticks[1] == s.reload and r.ticks[3] - r.ticks[2] == s.reload,
            kind .. " reloads every " .. s.reload .. " ticks (got " .. (r.ticks[2] - r.ticks[1]) .. ", " ..
            (r.ticks[3] - r.ticks[2]) .. ")")
        capture(kind .. "-firing")
        cleanup()
        duel(kind, "inflab.target-light", s.inRange, 4, function(l, cleanupLight)
            check(l.hits[1] == s.light, kind .. " light-armour hit is " .. s.light .. " (got " .. tostring(l.hits[1]) .. ")")
            cleanupLight()
            duel(kind, "inflab.target-heavy", s.inRange, 4, function(h, cleanupHeavy)
                check(h.hits[1] == s.heavy, kind .. " heavy-armour hit is " .. s.heavy .. " (got " .. tostring(h.hits[1]) .. ")")
                cleanupHeavy()
                duel(kind, "inflab.target-none", s.outRange, 4, function(o, cleanupOut)
                    check(#o.hits == 0, kind .. " cannot hit a target " .. s.outRange .. " cells away")
                    cleanupOut()
                    later(1, nextStep)
                end)
            end)
        end)
    end)
end

-- Death art: each damage type picks its sequence (die1-4 shot/explosion, die5 burned, die6 electrocuted).
local function deaths(nextStep)
    look(30, 30)
    local kinds = { "DefaultDeath", "BulletDeath", "ExplosionDeath", "FireDeath", "ElectricityDeath" }
    local victims = {}
    for i, death in ipairs(kinds) do
        for j, kind in ipairs({ "fc.trooper", "fc.breacher", "fc.engineer" }) do
            local a = Actor.Create(kind, true, { Owner = blue, Location = CPos.New(22 + i * 3, 26 + j * 3), Facing = Angle.South })
            if kind ~= "fc.engineer" then a.Stance = "HoldFire" end
            victims[#victims + 1] = { a, death }
        end
    end
    later(1, function()
        for _, v in ipairs(victims) do v[1].Kill(v[2]) end
        laterTicks(10, function() capture("deaths-mid") end)
        later(2, function()
            capture("deaths-end")
            local alive = 0
            for _, v in ipairs(victims) do if not v[1].IsDead then alive = alive + 1 end end
            check(alive == 0, "all 15 death-test Wardens died")
            nextStep()
        end)
    end)
end

-- Real weapons: the Cinder burns, the Lance and the K-6 electrocute, a tank crushes.
local function realDeaths(nextStep)
    look(30, 16)
    local results = {}
    local function kill(attackerKind, x, y, label)
        local attacker = Actor.Create(attackerKind, true, { Owner = p, Location = CPos.New(x, y), Facing = Angle.East })
        attacker.Stance = "HoldFire"
        local victim = Actor.Create("fc.trooper", true, { Owner = blue, Location = CPos.New(x + 2, y), Facing = Angle.West })
        victim.Stance = "HoldFire"
        Trigger.OnKilled(victim, function() results[label] = DateTime.GameTime; capture("kill-" .. label) end)
        Trigger.AfterDelay(1, function() attacker.Attack(victim, false, true) end)
    end
    kill("fc.cinder", 20, 12, "cinder")
    kill("fc.lance", 28, 12, "lance")
    kill("fc.tank", 36, 12, "k6")
    local crushee = Actor.Create("inflab.crushee", true, { Owner = blue, Location = CPos.New(30, 19), Facing = Angle.South })
    local crusher = Actor.Create("fc.tank", true, { Owner = p, Location = CPos.New(26, 19), Facing = Angle.East })
    crusher.Stance = "HoldFire"
    Trigger.OnKilled(crushee, function() results.crushed = DateTime.GameTime; capture("kill-crushed") end)
    Trigger.AfterDelay(5, function() crusher.Move(CPos.New(34, 19)) end)
    later(16, function()
        for _, label in ipairs({ "cinder", "lance", "k6", "crushed" }) do
            check(results[label] ~= nil, "Trooper killed by " .. label)
        end
        nextStep()
    end)
end

local function engineer(nextStep)
    look(46, 44)
    local enemyGen = Actor.Create("fc.generator", true, { Owner = blue, Location = CPos.New(50, 40) })
    local facility = Actor.Create("fc.facility", true, { Owner = neutral, Location = CPos.New(50, 46) })
    local ownGen = Actor.Create("fc.generator", true, { Owner = p, Location = CPos.New(40, 46) })
    local scout = Actor.Create("fc.scout", true, { Owner = p, Location = CPos.New(44, 36) })
    scout.Stance = "HoldFire"
    local e1 = Actor.Create("fc.engineer", true, { Owner = p, Location = CPos.New(46, 41) })
    local e2 = Actor.Create("fc.engineer", true, { Owner = p, Location = CPos.New(46, 47) })
    local e3 = Actor.Create("fc.engineer", true, { Owner = p, Location = CPos.New(44, 49) })
    -- Spawned buildings play their make animation first; Capturable is disabled while build-incomplete.
    later(5, function()
        check(e1.CanCapture(enemyGen), "Engineer can capture an enemy Furnace building")
        check(not scout.CanCapture(enemyGen), "Scout cannot capture a Furnace building")
        check(e2.CanCapture(facility), "Engineer can capture a Facility")
        ownGen.Health = math.floor(ownGen.MaxHealth / 2)
        e1.Capture(enemyGen)
        e2.Capture(facility)
        e3.InstantlyRepair(ownGen)
        later(3, function() capture("engineer-capturing") end)
        later(16, function()
            capture("engineer-done")
            check(enemyGen.Owner == p, "enemy generator now belongs to the Tester")
            check(e1.IsDead, "Engineer consumed by the building capture")
            check(facility.Owner == p, "Facility now belongs to the Tester")
            check(e2.IsDead, "Engineer consumed by the Facility capture")
            check(ownGen.Health == ownGen.MaxHealth, "own generator instantly repaired to full")
            check(e3.IsDead, "Engineer consumed by the repair")
            nextStep()
        end)
    end)
end

local function produce(kind, done)
    local cash = p.Cash
    check(p.Build({ kind }, function(actors)
        check(#actors == 1 and actors[1].Type == kind, "Infantry queue produces one " .. kind)
        check(cash - p.Cash == SPEC[kind].cost, kind .. " costs exactly " .. SPEC[kind].cost)
        check(actors[1].MaxHealth == SPEC[kind].hp, kind .. " has " .. SPEC[kind].hp .. " HP")
        Trigger.AfterDelay(1, function() if not failed then done(actors[1]) end end)
    end), "Infantry queue accepts " .. kind)
end

local function movement(units, nextStep)
    local starts = {}
    for i, unit in ipairs(units) do
        starts[i] = unit.Location
        unit.Move(CPos.New(20 + i * 3, 40))
    end
    later(2, function() capture("running") end)
    later(9, function()
        for i, unit in ipairs(units) do
            check(unit.Location ~= starts[i], unit.Type .. " moves on order")
            unit.Destroy()
        end
        nextStep()
    end)
end

-- Coil Breacher Lab gate (owner 2026-12-15). Player.Build ignores prerequisites, so the gate is checked
-- on the tech tree (fc.lab missing, then provided by a spawned Laboratory) and in the rules by check_infantry.py.
local function labGate(nextStep)
    check(not p.HasPrerequisites({ "fc.lab" }), "no fc.lab before the Induction Laboratory exists")
    -- A second generator covers the Laboratory's power draw, so production speed is unchanged.
    Actor.Create("fc.generator", true, { Owner = p, Location = CPos.New(18, 36) })
    Actor.Create("fc.lab", true, { Owner = p, Location = CPos.New(18, 40) })
    Trigger.AfterDelay(2, function()
        if failed then return end
        check(p.HasPrerequisites({ "fc.infantry", "fc.factory", "fc.lab" }),
            "with Muster Hall, Factory and Laboratory the Breacher prerequisites are met")
        nextStep()
    end)
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    blue = Player.GetPlayer("Blue")
    neutral = Player.GetPlayer("Neutral")
    p.Cash = 10000
    look(12, 6)
    later(4, function() capture("directions") end)
    later(6, function()
        look(14, 42)
        produce("fc.trooper", function(t)
          labGate(function()
            produce("fc.breacher", function(b)
                produce("fc.engineer", function(e)
                    capture("produced")
                    movement({ t, b, e }, function()
                        weapons("fc.trooper", function()
                            weapons("fc.breacher", function()
                                deaths(function()
                                    realDeaths(function()
                                        engineer(function()
                                            if not failed then print("INFLAB PASSED: suite complete") end
                                        end)
                                    end)
                                end)
                            end)
                        end)
                    end)
                end)
            end)
          end)
        end)
    end)
end
