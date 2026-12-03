TestControls = true
-- Private generated laboratory only. Runtime roster values are not overridden.
local p, blue, sentry, target
local hits = {}
local failed = false
local cashBefore
local function check(ok, message)
    if failed then return end
    if not ok then failed = true; FatalError("GATEWATCH FAILED: " .. message); return end
    print("GATEWATCH PASSED: " .. message)
end
local function later(seconds, action)
    Trigger.AfterDelay(DateTime.Seconds(seconds), function() if not failed then action() end end)
end
local function capture(name) print("GATEWATCH CAPTURE: " .. name) end
local function victim(kind, x)
    if target and not target.IsDead then target.Destroy() end
    local currentHits = {}
    hits = currentHits
    target = Actor.Create(kind, true, { Owner = blue, Location = CPos.New(x or 18,50) })
    Trigger.OnDamaged(target, function(self, attacker, amount)
        if attacker == sentry and amount > 0 then
            currentHits[#currentHits+1] = amount
            print("GATEWATCH DAMAGE: " .. kind .. " " .. amount)
        end
    end)
    local created = target
    -- Actor.Create inserts into the world at frame end; issue the attack only
    -- after target visibility and membership exist, clearing the previous order.
    Trigger.AfterDelay(1, function()
        if failed then return end
        sentry.Stop()
        sentry.Attack(created, false, true)
    end)
end

local function finish()
    if target and not target.IsDead then target.Destroy() end
    local cash = p.Cash
    sentry.Sell()
    later(4, function()
        check(sentry.IsDead or not sentry.IsInWorld, "sell removes the sentry after reverse construction")
        check(p.Cash == cash + 400, "full-health sale returns 400 credits")
        check(p.PowerDrained == 0, "sell releases 30 power")
        local doomed = Actor.Create("fc.gatewatch", true, {Owner=p, Location=CPos.New(20,50)})
        later(3, function()
            doomed.Kill()
            capture("destruction")
            later(2, function()
                check(doomed.IsDead, "destruction completes")
                if not failed then print("GATEWATCH PASSED: suite complete") end
            end)
        end)
    end)
end

local function controls()
    local repairCash, repairHealth = p.Cash, sentry.Health
    print("GATEWATCH INPUT: control-repair-start")
    later(5, function()
        check(sentry.Health > repairHealth and sentry.Health < sentry.MaxHealth,
            "repair UI restores health incrementally")
        check(p.Cash < repairCash, "repair UI spends credits")
        capture("repair-active")
        print("GATEWATCH INPUT: control-repair-stop")
        later(2, function()
            local pausedHealth, pausedCash = sentry.Health, p.Cash
            later(3, function()
                check(sentry.Health == pausedHealth and p.Cash == pausedCash,
                    "repair cancellation stops healing and charges")
                capture("repair-paused")
                print("GATEWATCH INPUT: control-repair-resume")
                later(55, function()
                    check(sentry.Health == sentry.MaxHealth, "resumed paid repair reaches full health")
                    check(p.Cash == repairCash - 90, "repairing 31500 HP costs exactly 90 credits")
                    capture("repair-complete")
                    local fullCash = p.Cash
                    later(3, function()
                        check(p.Cash == fullCash, "completed repair stops charging")
                        print("GATEWATCH INPUT: control-power-off")
                        later(2, function()
                            check(p.PowerState == "Normal" and p.PowerDrained == 0,
                                "manual power-off releases 30 power without a shortage")
                            victim("fc.gatewatch.target-light")
                            later(4, function()
                                check(#hits == 0, "manual power-off prevents firing")
                                capture("manual-power-off")
                                print("GATEWATCH INPUT: control-power-on")
                                later(4, function()
                                    check(p.PowerDrained == 30 and #hits >= 2,
                                        "manual power-on restores consumption and firing")
                                    capture("manual-power-on")
                                    finish()
                                end)
                            end)
                        end)
                    end)
                end)
            end)
        end)
    end)
end

local function recovery()
    Actor.Create("fc.generator", true, {Owner=p, Location=CPos.New(17,48)})
    later(4, function()
        check(p.PowerState == "Normal", "generator restores normal power")
        victim("fc.gatewatch.target-light")
        sentry.Health = math.floor(sentry.MaxHealth * .3)
        later(4, function()
            check(#hits > 0, "damaged sentry fires after power restoration")
            capture("damaged-firing")
            if TestControls then controls(); return end
            sentry.Health = sentry.MaxHealth
            later(3, function() capture("repaired"); finish() end)
        end)
    end)
end

local function lowpower()
    Generator.Destroy()
    later(2, function()
        check(p.PowerState ~= "Normal", "removing generator creates actual low power")
        victim("fc.gatewatch.target-light")
        later(5, function()
            check(#hits == 0, "low power prevents firing")
            capture("low-power")
            recovery()
        end)
    end)
end

local function combat()
    victim("fc.gatewatch.target-light")
    later(5, function()
        check(#hits >= 2, "paired ballistic shots damage a light target")
        check(hits[1] == 1800, "light hit is 1800 damage")
        capture("intact-firing")
        victim("fc.gatewatch.target-heavy")
        later(5, function()
            check(#hits >= 2 and hits[1] == 360, "heavy armor receives 360 per hit (count=" .. #hits .. ", first=" .. tostring(hits[1]) .. ")")
            victim("fc.gatewatch.target-light", 23)
            later(4, function()
                check(#hits == 0, "stationary sentry cannot hit beyond range")
                victim("fc.gatewatch.target-air")
                later(4, function()
                    check(#hits == 0, "AirborneActor target category is excluded")
                    lowpower()
                end)
            end)
        end)
    end)
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    blue = Player.GetPlayer("Blue")
    Camera.Position = Map.CenterOfCell(CPos.New(26,16))
    later(4, function() capture("intact-directions") end)
    later(8, function() Camera.Position=Map.CenterOfCell(CPos.New(26,36)) end)
    later(11, function() capture("damaged-directions") end)
    later(14, function()
        Camera.Position=Map.CenterOfCell(CPos.New(15,50))
        capture("sidebar-before-build")
        cashBefore = p.Cash
        -- Building placement does not emit the unit-production callback.
        -- Observe the real actor, cash debit and occupied anchor in Tick instead.
        check(p.Build({"fc.gatewatch"}), "production queue accepts Gatewatch with HQ and generator")
        later(28, function() print("GATEWATCH INPUT: place") end)
        later(40, function() check(sentry ~= nil, "paid building was placed before timeout") end)
    end)
end

Tick = function()
    if failed or sentry or not cashBefore then return end
    local units=p.GetActorsByType("fc.gatewatch")
    if #units == 0 then return end
    check(#units == 1, "paid production creates one sentry")
    sentry=units[1]
    check(sentry.Location == CPos.New(14,49), "real UI placement respects the 2x2 anchor")
    check(p.Cash == cashBefore-800, "production spends exactly 800 credits")
    check(sentry.Power == -30 and p.PowerDrained == 30, "sentry consumes 30 power")
    victim("fc.gatewatch.target-light")
    later(1, function()
        check(#hits == 0, "construction prevents firing")
        capture("construction")
    end)
    later(4, combat)
end
