-- Private generated laboratory only. Runtime roster values are not overridden;
-- E1 / HELI are re-enabled map-locally purely to exercise Muster Hall and
-- Lift Deck production, door and resupply animations.
local p, blue, flak, muster, deck, target
local hits = {}
local failed = false
local function check(ok, message)
    if failed then return end
    if not ok then failed = true; FatalError("ARMYLAB FAILED: " .. message); return end
    print("ARMYLAB PASSED: " .. message)
end
local function later(seconds, action)
    Trigger.AfterDelay(DateTime.Seconds(seconds), function() if not failed then action() end end)
end
local function capture(name) print("ARMYLAB CAPTURE: " .. name) end
-- Player.Build returns true even when prerequisites are missing; the queue
-- silently ignores the order. Probe whether production actually started.
local function probe(player, kind, message, expected)
    player.Build({kind})
    Trigger.AfterDelay(2, function()
        if failed then return end
        check(player.IsProducing(kind) == expected, message)
    end)
end
local function look(x, y) Camera.Position = Map.CenterOfCell(CPos.New(x, y)) end

local function victim(kind)
    if target and not target.IsDead then target.Destroy() end
    local currentHits = {}
    hits = currentHits
    target = Actor.Create(kind, true, { Owner = blue, Location = CPos.New(36, 47) })
    Trigger.OnDamaged(target, function(self, attacker, amount)
        if attacker == flak and amount > 0 then
            currentHits[#currentHits+1] = amount
            print("ARMYLAB DAMAGE: " .. kind .. " " .. amount)
        end
    end)
    local created = target
    Trigger.AfterDelay(1, function()
        if failed then return end
        flak.Stop()
        flak.Attack(created, false, true)
    end)
end

local function finish()
    if target and not target.IsDead then target.Destroy() end
    local cash = p.Cash
    flak.Sell()
    later(4, function()
        check(flak.IsDead or not flak.IsInWorld, "Flak Stack sells after reverse construction")
        check(p.Cash == cash + 350, "full-health Flak sale returns 350 credits")
        check(p.HasPrerequisites({"fc.infantry"}) and p.HasPrerequisites({"fc.aircraft"}),
            "Muster Hall and Lift Deck provide fc.infantry and fc.aircraft")
        muster.Kill()
        deck.Kill()
        capture("destruction")
        later(3, function()
            check(muster.IsDead and deck.IsDead, "Muster Hall and Lift Deck destruction completes")
            check(not p.HasPrerequisites({"fc.infantry"}), "losing the Muster Hall locks infantry")
            check(not p.HasPrerequisites({"fc.aircraft"}), "losing the Lift Deck locks aircraft")
            if not failed then print("ARMYLAB PASSED: suite complete") end
        end)
    end)
end

local function liftdeck()
    later(1, function()
        check(deck.Power == -20, "Lift Deck consumes 20 power")
        check(p.Build({"heli"}, function(units)
            local heli = units[1]
            check(heli ~= nil and heli.Type == "heli", "Lift Deck produces an aircraft")
            later(3, function()
                capture("liftdeck-produced")
                local dummy = Actor.Create("fc.army.target-ground", true, { Owner = blue, Location = CPos.New(40, 42) })
                -- Actor.Create inserts at frame end; order the attack a tick later.
                Trigger.AfterDelay(1, function() heli.Attack(dummy, true, true) end)
                later(10, function()
                    print("ARMYLAB AMMO: " .. heli.AmmoCount() .. " at " .. tostring(heli.Location))
                    heli.Stop()
                    heli.ReturnToBase(deck)
                    for i = 1, 8 do
                        Trigger.AfterDelay(DateTime.Seconds(2) * i, function()
                            if not failed then capture("liftdeck-return-" .. i) end
                        end)
                    end
                    later(18, function()
                        print("ARMYLAB AMMO: " .. heli.AmmoCount() .. " at " .. tostring(heli.Location))
                        local dx, dy = heli.Location.X - deck.Location.X, heli.Location.Y - deck.Location.Y
                        check(dx >= 0 and dx <= 1 and dy >= 0 and dy <= 1, "aircraft returns to the Lift Deck pad")
                        check(heli.AmmoCount() > 0, "Lift Deck rearms the aircraft")
                        if not dummy.IsDead then dummy.Destroy() end
                        heli.Destroy()
                        finish()
                    end)
                end)
            end)
        end), "fc.aircraft unlocks aircraft production")
    end)
end

local function musterhall()
    later(1, function()
        check(muster.Power == -20, "Muster Hall consumes 20 power")
        look(24, 50)
        check(p.Build({"e1", "e1"}, function(units)
            print("ARMYLAB PRODUCED: " .. units[1].Type .. " at " .. tostring(units[1].Location))
        end), "fc.infantry unlocks infantry production")
        for i = 1, 10 do
            Trigger.AfterDelay(DateTime.Seconds(1) * i, function()
                if not failed and i % 2 == 0 then capture("muster-production-" .. i) end
            end)
        end
        later(16, function()
            local soldiers = p.GetActorsByType("e1")
            check(#soldiers == 2, "Muster Hall produced two soldiers (" .. #soldiers .. ")")
            for _, s in ipairs(soldiers) do
                check(s.Location.Y >= 52, "soldier exits through the south door")
            end
            look(29, 51)
            liftdeck()
        end)
    end)
end

local function combat()
    victim("fc.army.target-air")
    later(5, function()
        check(#hits >= 2, "Flak Stack damages an AirborneActor target")
        capture("flak-firing")
        victim("fc.army.target-ground")
        later(4, function()
            check(#hits == 0, "Flak Stack cannot damage ground targets")
            musterhall()
        end)
    end)
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    -- Lua snapshots enabled production queues at load, so the producers are map actors.
    muster, deck = TesterMuster, TesterDeck
    blue = Player.GetPlayer("Blue")
    look(26, 12)
    later(3, function() capture("intact") end)
    later(6, function() look(26, 26) end)
    later(9, function() capture("damaged") end)
    later(11, function()
        look(26, 50)
        local yellow, purple = Player.GetPlayer("Yellow"), Player.GetPlayer("Purple")
        local cash, yellowCash, purpleCash = p.Cash, yellow.Cash, purple.Cash
        probe(p, "fc.flak", "building queue accepts Flak Stack with HQ and generator", true)
        probe(yellow, "fc.liftdeck", "Lift Deck stays locked without a vehicle factory", false)
        later(1, function()
            probe(yellow, "fc.muster", "building queue accepts Muster Hall with HQ and generator", true)
            probe(purple, "fc.liftdeck", "building queue accepts Lift Deck with HQ and factory", true)
        end)
        later(45, function()
            check(p.Cash == cash - 700, "Flak Stack production spends exactly 700 credits (spent " .. (cash - p.Cash) .. ")")
            check(yellow.Cash == yellowCash - 600, "Muster Hall production spends exactly 600 credits (spent " .. (yellowCash - yellow.Cash) .. ")")
            check(purple.Cash == purpleCash - 800, "Lift Deck production spends exactly 800 credits (spent " .. (purpleCash - purple.Cash) .. ")")
            flak = Actor.Create("fc.flak", true, { Owner = p, Location = CPos.New(32, 47) })
            later(1, function() capture("flak-construction") end)
            later(4, function()
                check(flak.Power == -40, "Flak Stack consumes 40 power")
                check(p.PowerState == "Normal", "base stays on normal power")
                combat()
            end)
        end)
    end)
end
