-- Private lab for the Sounding Tower (GitHub #29 step G). Values: owner-accepted step R table (2026-12-29).
-- Runner: tools/check_sounder.py (map: the check_mobile_hq fixture with HQ, 3 generators, processor, factory, refit).
-- The pictures (minimap, head and rings in step, sight) are measured by the runner.
local p
local failed = false
local function check(ok, message)
    if failed then return end
    if not ok then failed = true; FatalError("AIRLAB FAILED: " .. message); return end
    print("AIRLAB PASSED: " .. message)
end
local function capture(n) print("AIRLAB CAPTURE: " .. n) end
local function input(actions) print("AIRLAB INPUT: " .. actions) end
local function later(s, f) Trigger.AfterDelay(math.floor(s * 25), function() if not failed then f() end end) end
local function finish() later(1, function() print("AIRLAB PASSED: suite complete") end) end

local HOME = CPos.New(40, 36)
local PROCESSOR = CPos.New(5, 10)
local places = {}

local function tower() return Actor.Create("fc.sounder", true, { Owner = p, Location = HOME }) end
local function blackout()
    places = {}
    for _, g in ipairs(p.GetActorsByType("fc.generator")) do places[#places + 1] = g.Location; g.Destroy() end
end
local function restore()
    for _, cell in ipairs(places) do Actor.Create("fc.generator", true, { Owner = p, Location = cell }) end
end
-- Ten pictures, 18 ticks = 9 steps apart: over a 25-step quarter they spread evenly, so about four show rings.
local function burst(name, nextStep)
    for i = 0, 9 do later(i * 0.72, function() capture(name .. "-" .. i) end) end
    later(8, nextStep)
end

local function minimap()
    capture("map-off-hq-only")
    later(1, function()
        local drained = p.PowerDrained
        local t = tower()
        for _, k in ipairs({ 6, 14, 22, 30 }) do Trigger.AfterDelay(k, function() capture("make-" .. k) end) end
        later(4, function()
            check(t.Power == -40 and p.PowerDrained - drained == 40, "the tower uses 40 power (" .. t.Power .. ")")
            capture("map-on-tower")
            burst("step-idle", function() end)
            -- One step is 2 ticks. 386 ticks after placing, the head rests and two rings are out (step 18 of 25).
            Trigger.AfterDelay(386 - 100, function()
                if failed then return end
                blackout()
                later(3, function()
                    check(p.PowerProvided < p.PowerDrained, "the base is short of power (" .. p.PowerProvided .. " for " .. p.PowerDrained .. ")")
                    check(p.HasPrerequisites({ "fc.sounder" }), "a tower without power still unlocks")
                    capture("map-off-blackout")
                    later(2.5, function()
                        capture("still-blackout")
                        later(1, restore)
                        later(5, function()
                            capture("map-on-restored")
                            burst("step-restored", function()
                                -- X, then a click on the tower: switched off by hand.
                                input("down,x up,x wait,0.2 move,640,480 wait,0.2 click,1 wait,0.2 click,3 move,900,900")
                                later(4, function()
                                    capture("map-off-switched")
                                    input("down,x up,x wait,0.2 move,640,480 wait,0.2 click,1 wait,0.2 click,3 move,901,901")
                                    later(4, function()
                                        capture("map-on-switched")
                                        t.Health = math.floor(t.MaxHealth * 0.4)
                                        later(1, function()
                                            burst("step-damaged", function()
                                                t.Health = t.MaxHealth
                                                input("move,640,480 click,1 move,900,900")
                                                later(1.5, function()
                                                    capture("selected")
                                                    later(1, function() input("move,900,900 click,1") end)
                                                    later(2, function() t.Kill() end)
                                                    later(2.1, function() capture("destroyed") end)
                                                    later(5, function()
                                                        capture("map-off-destroyed")
                                                        later(1, finish)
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

-- Sight in the fog, then building and selling during a blackout: neither may hang.
local function sight(nextStep)
    local t = tower()
    later(4, function()
        capture("sight-power")
        later(1, function()
            blackout()
            later(4, function()
                capture("sight-blackout")
                later(1, function()
                    local cash = p.Cash
                    t.Sell()
                    Trigger.AfterDelay(14, function() capture("sell-blackout") end)
                    later(4, function()
                        check(t.IsDead or not t.IsInWorld, "it can be sold without power")
                        check(p.Cash - cash > 0, "selling returns money (" .. (p.Cash - cash) .. ")")
                        t = tower()
                        later(4, function()
                            capture("built-blackout")
                            local before = p.Cash
                            t.Sell()    -- needs !build-incomplete, so this proves construction finished
                            later(4, function()
                                check((t.IsDead or not t.IsInWorld) and p.Cash > before, "construction finishes without power")
                                restore()
                                later(2, nextStep)
                            end)
                        end)
                    end)
                end)
            end)
        end)
    end)
end

local LOCKED = { "fc.dynamo", "fc.lab", "fc.siege", "fc.lance" }
local function refused(when)
    for _, kind in ipairs(LOCKED) do p.Build({ kind }) end
    later(1, function()
        for _, kind in ipairs(LOCKED) do check(not p.IsProducing(kind), when .. ": the queue refuses " .. kind) end
    end)
end

local function unlocks(nextStep)
    Actor.Create("fc.liftdeck", true, { Owner = p, Location = CPos.New(20, 20) })
    later(3, function()
        refused("Factory and Lift Deck but no tower")
        later(2, function()
            local tanks = 0
            p.Build({ "fc.tank" }, function(units) tanks = #units end)
            later(1, function() check(p.IsProducing("fc.tank"), "the Tank is available without a tower") end)
            local function wait()
                if tanks == 0 then later(1, wait); return end
                local t = tower()
                later(3, function()
                    p.Build({ "fc.dynamo" }); p.Build({ "fc.siege" })
                    later(1, function()
                        check(p.IsProducing("fc.dynamo") and p.IsProducing("fc.siege"), "with a tower: Dynamo Hall and Mortar Carrier accepted")
                        t.Destroy()
                        later(1, function()
                            check(not p.IsProducing("fc.dynamo") and not p.IsProducing("fc.siege"), "losing the tower cancels both orders")
                            t = tower()
                            later(3, function()
                                p.Build({ "fc.lab" }); p.Build({ "fc.lance" })
                                later(1, function()
                                    check(p.IsProducing("fc.lab") and p.IsProducing("fc.lance"), "with a tower: Laboratory and Lance accepted")
                                    t.Kill()
                                    later(2, function()
                                        refused("tower lost")
                                        later(2, function()
                                            p.Build({ "fc.tank" })
                                            later(1, function()
                                                check(p.IsProducing("fc.tank"), "the Tank is still available after losing the tower")
                                                nextStep()
                                            end)
                                        end)
                                    end)
                                end)
                            end)
                        end)
                    end)
                end)
            end
            later(1, wait)
        end)
    end)
end

local function produce(nextStep)
    Processor.Destroy()
    Factory.Destroy()       -- cancels and refunds the tank, so only the tower costs money
    later(1, function()
        p.Build({ "fc.sounder" })
        later(1, function()
            check(not p.IsProducing("fc.sounder"), "the queue refuses fc.sounder without a Processor")
            Actor.Create("fc.processor", true, { Owner = p, Location = PROCESSOR })
            later(4, function()
                for _, h in ipairs(p.GetActorsByType("fc.hauler")) do h.Destroy() end
                p.Resources = 0
                local cash = p.Cash
                p.Build({ "fc.sounder" })
                later(1, function() check(p.IsProducing("fc.sounder"), "the queue accepts fc.sounder with Processor and HQ, no Factory") end)
                local waited = 0
                local function poll()
                    waited = waited + 1
                    if cash - p.Cash < 1500 and waited < 150 then later(1, poll); return end
                    later(3, function()
                        check(cash - p.Cash == 1500, "production spends exactly 1500 (spent " .. (cash - p.Cash) .. ", " .. waited .. " s)")
                        capture("sidebar")
                        nextStep()
                    end)
                end
                later(1, poll)
            end)
        end)
    end)
end

-- PART is set by tools/check_sounder.py: the halves are independent and run as games at the same time.
WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    p.Cash = 20000
    Camera.Position = Map.CenterOfCell(HOME) + WVec.New(512, 512, 0)
    later(1, function()
        for _, h in ipairs(p.GetActorsByType("fc.hauler")) do h.Destroy() end
        if PART == "minimap" then minimap()
        elseif PART == "sight" then sight(function() produce(finish) end)
        else unlocks(finish) end
    end)
end
