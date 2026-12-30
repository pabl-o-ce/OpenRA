-- Private lab for the Dynamo Hall (GitHub #27 step G). Values: owner-accepted step R table (2026-12-29).
-- Runner: tools/check_dynamo.py (map: the check_mobile_hq fixture with HQ, 3 generators, processor, factory, refit).
-- A finished building waits in the Building queue until it is placed. Removing its prerequisite cancels and
-- refunds it, which is how the queue is emptied between checks.
local p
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
local TOWER = CPos.New(14, 18)
local DEPENDENTS = { "fc.processor", "fc.muster", "fc.gatewatch", "fc.flak" }  -- need fc.generator (static check)

-- 1. Without a Sounding Tower the queue refuses it; with one it is accepted and costs exactly 800.
local function produce(nextStep)
    later(1, function()
        check(p.HasPrerequisites({ "fc.factory" }) and not p.HasPrerequisites({ "fc.sounder" }), "a Factory but no Sounding Tower")
        p.Build({ "fc.dynamo" })
        later(1, function()
            check(not p.IsProducing("fc.dynamo"), "building queue refuses fc.dynamo without a Sounding Tower")
            local tower = Actor.Create("fc.sounder", true, { Owner = p, Location = TOWER })
            later(5, function()
                local cash = p.Cash
                p.Build({ "fc.dynamo" })
                later(1, function() check(p.IsProducing("fc.dynamo"), "building queue accepts fc.dynamo with Sounding Tower and HQ") end)
                local waited = 0
                local function poll()
                    if cash - p.Cash >= 800 then
                        later(2, function()
                            check(cash - p.Cash == 800, "fc.dynamo production spends exactly 800 (spent " .. (cash - p.Cash) .. ")")
                            capture("dynamo-sidebar")
                            later(1, function() nextStep(tower) end)
                        end)
                        return
                    end
                    waited = waited + 2
                    if waited > 150 then check(false, "fc.dynamo production finished within 150 s (spent " .. (cash - p.Cash) .. ")"); return end
                    later(2, poll)
                end
                later(2, poll)
            end)
        end)
    end)
end

-- 2. With no generator fc.generator is missing; a Dynamo Hall alone provides it and the queues accept dependents.
local function standIn(tower, nextStep)
    tower.Destroy()
    for _, gen in ipairs({ Gen1, Gen2, Gen3 }) do gen.Destroy() end
    later(1, function()
        check(#p.GetActorsByTypes({ "fc.generator", "fc.dynamo" }) == 0 and not p.HasPrerequisites({ "fc.generator" }),
            "without any generator fc.generator is missing")
        check(not p.IsProducing("fc.muster"), "the building queue is empty again")
        p.Build({ "fc.muster" })
        p.Build({ "fc.flak" })
        later(1, function()
            check(not p.IsProducing("fc.muster") and not p.IsProducing("fc.flak"), "queues refuse Muster Hall and Flak Stack without a generator")
            local before = p.PowerProvided
            local dynamo = Actor.Create("fc.dynamo", true, { Owner = p, Location = HOME })
            look(CPos.New(HOME.X + 1, HOME.Y + 1))
            Trigger.AfterDelay(8, function() capture("dynamo-make-early") end)
            Trigger.AfterDelay(22, function() capture("dynamo-make-late") end)
            later(5, function()
                check(p.HasPrerequisites({ "fc.generator" }) and p.HasPrerequisites({ "fc.dynamo" }),
                    "a Dynamo Hall alone provides fc.generator and fc.dynamo")
                for _, kind in ipairs(DEPENDENTS) do
                    check(p.HasPrerequisites({ "fc.generator", "~fc.hq" }),
                        kind .. " requirements are met with only a Dynamo Hall")
                end
                p.Build({ "fc.muster" })
                p.Build({ "fc.flak" })
                later(1, function()
                    check(p.IsProducing("fc.muster"), "building queue accepts a Muster Hall with only a Dynamo Hall")
                    check(p.IsProducing("fc.flak"), "defense queue accepts a Flak Stack with only a Dynamo Hall")
                    nextStep(dynamo, before)
                end)
            end)
        end)
    end)
end

-- 3. +200 power at full and at 40% health.
local function power(dynamo, before, nextStep)
    check(dynamo.Power == 200 and p.PowerProvided - before == 200,
        "fc.dynamo supplies 200 power (" .. dynamo.Power .. ", player total +" .. (p.PowerProvided - before) .. ")")
    capture("dynamo-idle")
    print("AIRLAB INPUT: move,640,500 click,1 move,900,800")
    later(1, function()
        capture("dynamo-selected")
    end)
    -- Screenshots lag a little, so each state is held for a second after its capture.
    later(2, function()
        print("AIRLAB INPUT: move,900,800 click,1")
        dynamo.Health = math.floor(dynamo.MaxHealth * 0.4)
        later(2, function()
            check(dynamo.Power == 200 and p.PowerProvided - before == 200,
                "still 200 power at 40% health (" .. dynamo.Power .. ", player total +" .. (p.PowerProvided - before) .. ")")
            capture("dynamo-damaged")
            later(1, function()
                dynamo.Health = dynamo.MaxHealth
                nextStep()
            end)
        end)
    end)
end

-- 4. Footprint xxx xxx ===: a K-6 drives along the front row and never enters the two back rows.
local function drive(nextStep)
    local tank = Actor.Create("fc.tank", true, { Owner = p, Location = CPos.New(HOME.X - 2, HOME.Y + 2), Facing = Angle.East })
    local front, back = {}, 0
    local tracking, shot = true, false
    local function track()
        if failed or not tracking then return end
        local c = tank.Location
        if c.X >= HOME.X and c.X <= HOME.X + 2 then
            if c.Y == HOME.Y + 2 then
                front[c.X] = true
                if c.X == HOME.X + 1 and not shot then shot = true; capture("dynamo-front-row") end
            elseif c.Y == HOME.Y or c.Y == HOME.Y + 1 then back = back + 1 end
        end
        Trigger.AfterDelay(2, track)
    end
    track()
    tank.Move(CPos.New(HOME.X + 4, HOME.Y + 2))
    later(10, function()
        check(front[HOME.X] and front[HOME.X + 1] and front[HOME.X + 2] and tank.Location == CPos.New(HOME.X + 4, HOME.Y + 2),
            "a K-6 drives along the whole front row")
        -- Straight lines through both back rows; the tank has to go around.
        tank.Move(CPos.New(HOME.X + 4, HOME.Y + 1))
        tank.Move(CPos.New(HOME.X - 2, HOME.Y + 1))
        tank.Move(CPos.New(HOME.X - 2, HOME.Y))
        tank.Move(CPos.New(HOME.X + 4, HOME.Y))
        later(26, function()
            tracking = false
            check(back == 0 and tank.Location == CPos.New(HOME.X + 4, HOME.Y),
                "the two back rows are blocked: the K-6 drives around (" .. back .. " samples inside, ended at "
                .. tank.Location.X .. "," .. tank.Location.Y .. ")")
            tank.Destroy()
            nextStep()
        end)
    end)
end

-- 5. Killing it removes the power and the prerequisite.
local function lose(dynamo, before)
    dynamo.Kill()
    Trigger.AfterDelay(4, function() capture("dynamo-destroyed-early") end)
    later(3, function()
        check(p.PowerProvided == before, "losing the Dynamo Hall removes its 200 power (" .. p.PowerProvided .. " vs " .. before .. ")")
        check(not p.HasPrerequisites({ "fc.generator" }), "fc.generator is lost with it")
        capture("dynamo-destroyed-late")
        later(1, function() print("AIRLAB PASSED: suite complete") end)
    end)
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    p.Cash = 20000
    look(CPos.New(HOME.X + 1, HOME.Y + 1))
    later(1, function()
        produce(function(tower)
            standIn(tower, function(dynamo, before)
                power(dynamo, before, function() drive(function() lose(dynamo, before) end) end)
            end)
        end)
    end)
end
