-- Private generated gameplay laboratory for FC.SKIMMER, FC.ANVIL and FC.BARGE. Runtime values are not
-- overridden; expected numbers are the owner-accepted tables (2026-12-03; Barge 2026-12-15).
-- SUPPORT is set by check_aircraft_gameplay.py: true once FC.REFIT and FC.LAB exist in the rules.
SUPPORT = SUPPORT or false
local p, blue
local failed = false
local SPEC = {
    ["fc.skimmer"] = { cost = 1000, hp = 10000, light = 900, heavy = 225, range = 4096, far = 7 },
    ["fc.anvil"] = { cost = 1800, hp = 18000, light = 6000, heavy = 9200, range = 5632, far = 8 },
    ["fc.barge"] = { cost = 1200, hp = 16000, light = 900, heavy = 225, range = 4096, far = 7 },
}
local BARGE_CAPACITY = 5
local FLAK_HIT = 900
local ORIGIN = CPos.New(8, 40)
local FLAK = CPos.New(52, 40)

local function check(ok, message)
    if failed then return end
    if not ok then failed = true; FatalError("AIRLAB FAILED: " .. message); return end
    print("AIRLAB PASSED: " .. message)
end
local function note(message) print("AIRLAB NOTE: " .. message) end
local function later(seconds, action)
    Trigger.AfterDelay(DateTime.Seconds(seconds), function() if not failed then action() end end)
end
local function capture(name) print("AIRLAB CAPTURE: " .. name) end
local function count(kind) return #p.GetActorsByType(kind) end
local function flat(a, b)
    local d = a.CenterPosition - b.CenterPosition
    return math.sqrt(d.X * d.X + d.Y * d.Y)
end
local function airborne(kind, cell, facing, owner)
    return Actor.Create(kind, true, { Owner = owner or p, Location = cell, Facing = facing or Angle.East,
        CenterPosition = Map.CenterOfCell(cell) + WVec.New(0, 0, Actor.CruiseAltitude(kind)) })
end
local function remove(...)
    for _, a in ipairs({ ... }) do if not a.IsDead then a.Stop(); a.Destroy() end end
end

-- One airborne attacker against one target `dx` cells east; records the first hit and the
-- horizontal distance at that moment.
local function duel(kind, targetKind, dx, seconds, done)
    local unit = airborne(kind, ORIGIN, Angle.East)
    local target = Actor.Create(targetKind, true, { Owner = blue, Location = CPos.New(ORIGIN.X + dx, ORIGIN.Y) })
    unit.Stance = "HoldFire"
    local r = { hits = {}, start = flat(unit, target) }
    Trigger.OnDamaged(target, function(_, attacker, amount)
        if attacker == unit and amount > 0 then
            if #r.hits == 0 then r.distance = flat(unit, target) end
            r.hits[#r.hits + 1] = amount
        end
    end)
    Trigger.AfterDelay(1, function() if not failed then unit.Attack(target, false, true) end end)
    later(seconds, function()
        done(r, function() remove(unit, target) end)
    end)
end

local function combat(kind, nextStep)
    local s = SPEC[kind]
    Camera.Position = Map.CenterOfCell(CPos.New(ORIGIN.X + 4, ORIGIN.Y))
    duel(kind, "airlab.target-light", 2, 5, function(r, cleanup)
        check(#r.hits >= 1 and r.hits[1] == s.light,
            kind .. " light hit is " .. s.light .. " (got " .. tostring(r.hits[1]) .. ")")
        capture(kind .. "-firing")
        cleanup()
        duel(kind, "airlab.target-heavy", 2, 5, function(h, cleanupHeavy)
            check(#h.hits >= 1 and h.hits[1] == s.heavy,
                kind .. " heavy hit is " .. s.heavy .. " (got " .. tostring(h.hits[1]) .. ")")
            cleanupHeavy()
            duel(kind, "airlab.target-light", s.far, 10, function(o, cleanupFar)
                check(o.start > s.range, kind .. " range test starts out of range (" .. math.floor(o.start) .. ")")
                check(#o.hits >= 1 and o.distance <= s.range,
                    kind .. " closes to range before the first hit (distance " .. tostring(o.distance and
                    math.floor(o.distance)) .. " <= " .. s.range .. ")")
                note(kind .. " first hit from " .. math.floor(o.distance) .. " (range " .. s.range .. ")")
                cleanupFar()
                later(1, nextStep)
            end)
        end)
    end)
end

-- A powered enemy Flak Stack against a hovering aircraft on HoldFire: every flak hit is 900 and the
-- aircraft dies on hit ceil(HP / 900); the death leaves the matching husk.
local function flak(kind, nextStep)
    local s = SPEC[kind]
    local cell = CPos.New(FLAK.X - 4, FLAK.Y)
    local husks = count(kind .. ".husk")
    local unit = airborne(kind, cell, Angle.West)
    unit.Stance = "HoldFire"
    Camera.Position = Map.CenterOfCell(CPos.New(FLAK.X - 2, FLAK.Y))
    local hits, wrong, first = 0, 0, nil
    Trigger.OnDamaged(unit, function(_, _, amount)
        if amount <= 0 then return end
        hits = hits + 1
        first = first or DateTime.GameTime
        if amount ~= FLAK_HIT and amount ~= s.hp - (hits - 1) * FLAK_HIT then wrong = wrong + 1 end
        if hits == 4 then capture(kind .. "-under-flak") end
    end)
    Trigger.OnKilled(unit, function()
        local ticks = DateTime.GameTime - first
        local expected = math.ceil(s.hp / FLAK_HIT)
        check(hits == expected and wrong == 0,
            kind .. " dies to flak on hit " .. hits .. " (expected " .. expected .. ", odd amounts " .. wrong .. ")")
        note(kind .. " flak kill took " .. ticks .. " ticks after the first hit")
        Trigger.AfterDelay(1, function()
            check(count(kind .. ".husk") == husks + 1, kind .. " death leaves " .. kind .. ".husk")
            capture(kind .. "-husk")
            later(4, nextStep)
        end)
    end)
    later(15, function() check(unit.IsDead, kind .. " is killed by one Flak Stack within 15 s") end)
end

local function produce(kind, done)
    local cash = p.Cash
    check(p.Build({ kind }, function(actors)
        check(#actors == 1 and actors[1].Type == kind, "Aircraft queue produces one " .. kind)
        check(cash - p.Cash == SPEC[kind].cost, kind .. " costs exactly " .. SPEC[kind].cost)
        Trigger.AfterDelay(1, function() if not failed then done(actors[1]) end end)
    end), "Aircraft queue accepts " .. kind)
end

-- Barge cargo: landed, six Line Troopers try to board; five fit. It flies off, lands and unloads
-- all five. Captures show the ramp-open body (landed with soldiers) and the closed one in flight.
local function cargo(nextStep)
    local pickup, drop = CPos.New(30, 40), CPos.New(44, 30)
    local barge = Actor.Create("fc.barge", true, { Owner = p, Location = pickup, Facing = Angle.North })
    local troopers = {}
    for i = 1, BARGE_CAPACITY + 1 do
        troopers[i] = Actor.Create("fc.trooper", true, { Owner = p, Location = CPos.New(pickup.X - 3 + i, pickup.Y + 3) })
    end
    Camera.Position = Map.CenterOfCell(pickup)
    local function state(label)
        note(label .. ": altitude " .. barge.CenterPosition.Z .. ", aboard " .. barge.PassengerCount)
        capture(label)
    end
    later(1, function()
        state("barge-empty-landed")
        for _, t in ipairs(troopers) do t.EnterTransport(barge) end
    end)
    later(20, function()
        local outside = 0
        for _, t in ipairs(troopers) do if t.IsInWorld then outside = outside + 1 end end
        check(barge.PassengerCount == BARGE_CAPACITY and outside == 1,
            "fc.barge carries " .. BARGE_CAPACITY .. " troopers and refuses the sixth (aboard " ..
            barge.PassengerCount .. ", outside " .. outside .. ")")
        state("barge-loaded-landed")
        barge.Move(drop)
        later(4, function()
            Camera.Position = barge.CenterPosition
            state("barge-loaded-flying")
        end)
        later(6, function()
            Camera.Position = Map.CenterOfCell(drop)
            barge.UnloadPassengers(drop)
            for s = 1, 6 do later(s, function() state("barge-unloading-" .. s) end) end
        end)
        later(30, function()
            local near = 0
            for _, t in ipairs(troopers) do
                if t.IsInWorld and not t.IsDead and (t.Location - drop).Length <= 3 then near = near + 1 end
            end
            check(barge.PassengerCount == 0 and near == BARGE_CAPACITY,
                "fc.barge unloads all " .. BARGE_CAPACITY .. " at the drop point (aboard " ..
                barge.PassengerCount .. ", near " .. near .. ")")
            state("barge-unloaded")
            remove(barge, unpack(troopers))
            later(1, nextStep)
        end)
    end)
end

-- Building costs and the Lab gate. Lua cannot place a paid building, so the Refit Gantry is
-- checked through the real Building queue (exact debit once complete) and the Lab is spawned.
local REFIT = CPos.New(30, 20)          -- top-left of the 3x3 footprint; repair cell is +1,+1
local function buildings(nextStep)
    check(Actor.Cost("fc.refit") == 1000 and Actor.Cost("fc.lab") == 1500,
        "rules cost: Refit Gantry 1000, Induction Laboratory 1500")
    local cash = p.Cash
    check(p.Build({ "fc.refit" }), "Building queue accepts fc.refit with Factory and HQ")
    local wait = Actor.BuildTime("fc.refit") + DateTime.Seconds(3)
    Trigger.AfterDelay(wait, function()
        if failed then return end
        check(cash - p.Cash == 1000, "fc.refit production debits exactly 1000 (got " .. (cash - p.Cash) .. ")")
        check(not p.HasPrerequisites({ "fc.lab" }), "no fc.lab before the Laboratory exists")
        local lab = Actor.Create("fc.lab", true, { Owner = p, Location = CPos.New(20, 8) })
        Trigger.AfterDelay(2, function()
            check(p.HasPrerequisites({ "fc.lab" }), "the Induction Laboratory provides fc.lab")
            Camera.Position = lab.CenterPosition
            later(1, function() capture("laboratory") end)
            later(4, nextStep)
        end)
    end)
end

-- Repair at the Refit Gantry: aircraft via ReturnToBase, the K-6 via a real UI repair order.
local function healTicks(unit, label, steps, nextStep)
    local start, last, increments, odd = nil, unit.Health, 0, 0
    local done = false
    local function poll()
        if failed or done then return end
        local h = unit.Health
        if h > last then
            start = start or DateTime.GameTime
            increments = increments + 1
            if h - last ~= 1000 and h ~= unit.MaxHealth then odd = odd + 1 end
        end
        last = h
        if h == unit.MaxHealth and start then
            done = true
            check(increments == steps and odd == 0, label .. " repairs to full in " .. steps ..
                " steps of 1000 (got " .. increments .. ", odd " .. odd .. ")")
            note(label .. " repair took " .. (DateTime.GameTime - start) .. " ticks from the first step")
            nextStep()
            return
        end
        Trigger.AfterDelay(1, poll)
    end
    poll()
    later(60, function() check(done, label .. " repaired within 60 s") end)
end

local function repairs(nextStep)
    local refit = Actor.Create("fc.refit", true, { Owner = p, Location = REFIT })
    local pad = CPos.New(REFIT.X + 1, REFIT.Y + 1)
    Camera.Position = Map.CenterOfCell(pad)
    local skimmer = airborne("fc.skimmer", CPos.New(REFIT.X + 6, REFIT.Y + 1), Angle.West)
    skimmer.Health = 5000
    skimmer.ReturnToBase(refit)
    later(2, function() capture("refit-repairing") end)
    healTicks(skimmer, "fc.skimmer", 5, function()
        skimmer.Destroy()
        local anvil = airborne("fc.anvil", CPos.New(REFIT.X + 6, REFIT.Y + 1), Angle.West)
        anvil.Health = 9000
        anvil.ReturnToBase(refit)
        healTicks(anvil, "fc.anvil", 9, function()
            anvil.Destroy()
            local barge = airborne("fc.barge", CPos.New(REFIT.X + 6, REFIT.Y + 1), Angle.West)
            barge.Health = 11000
            barge.ReturnToBase(refit)
            healTicks(barge, "fc.barge", 5, function()
            barge.Destroy()
            local tankCell = CPos.New(REFIT.X - 4, pad.Y)
            local tank = Actor.Create("fc.tank", true, { Owner = p, Location = tankCell, Facing = Angle.East })
            tank.Health = 36000
            Camera.Position = Map.CenterOfCell(tankCell)
            later(1, function()
                -- Select the tank at the viewport centre, then right-click the repair cell.
                local dx = (pad.X - tankCell.X) * 24
                print("AIRLAB INPUT: move,628,488 click,1 wait,0.3 move," .. (628 + dx) .. ",488 wait,0.3 click,3 move,950,700")
                healTicks(tank, "fc.tank (K-6)", 10, function()
                    tank.Destroy()
                    refit.Destroy()
                    later(1, nextStep)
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
    Camera.Position = Map.CenterOfCell(CPos.New(14, 16))
    Trigger.AfterDelay(2, function()
        -- Player.Build only checks that the queue is idle, not prerequisites, so the gate is checked
        -- on the tech tree: fc.lab is missing before the Laboratory and the Anvil is built after it.
        check(p.HasPrerequisites({ "fc.aircraft" }) and not p.HasPrerequisites({ "fc.lab" }),
            "with the Lift Deck but no Laboratory: fc.aircraft yes, fc.lab no")
        local support = SUPPORT and buildings or function(nextStep) nextStep() end
        local repair = SUPPORT and repairs or function(nextStep)
            note("Refit Gantry / Laboratory not in the rules yet: repair and Lab-gate checks skipped")
            nextStep()
        end
        produce("fc.skimmer", function(skimmer)
            support(function()
                produce("fc.anvil", function(anvil)
                  produce("fc.barge", function(barge)
                    later(3, function()
                        capture("produced")
                        remove(skimmer, anvil, barge)
                        combat("fc.skimmer", function()
                            combat("fc.anvil", function()
                              combat("fc.barge", function()
                                flak("fc.skimmer", function()
                                    flak("fc.anvil", function()
                                      flak("fc.barge", function()
                                        cargo(function()
                                          repair(function()
                                            print("AIRLAB PASSED: suite complete")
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
            end)
        end)
    end)
end
