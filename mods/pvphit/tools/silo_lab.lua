-- Private lab for the Slag Silo (GitHub #28 step G). Values: owner-accepted step R table (2026-12-29).
-- Runner: tools/check_silo.py (map: the check_mobile_hq fixture with HQ, 3 generators, processor, factory, refit,
-- plus a slag field south of the processor). The processor brings its own hauler, which starts harvesting by itself.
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
local function stored() return p.Resources .. " of " .. p.ResourceCapacity end

local HOME = CPos.New(40, 36)
local PROCESSOR = CPos.New(5, 10)

local function silo() return Actor.Create("fc.silo", true, { Owner = p, Location = HOME }) end

-- 1. Full storage blocks a loaded hauler at the processor; a new silo lets it unload.
local function unblock(nextStep)
    check(p.ResourceCapacity == 3000, "one processor stores 3000 (" .. p.ResourceCapacity .. ")")
    p.Resources = 3000
    look(CPos.New(PROCESSOR.X + 1, PROCESSOR.Y + 2))
    local hauler = p.GetActorsByType("fc.hauler")[1]
    check(hauler ~= nil, "the processor brought a hauler")
    local left, parked, waited, last = false, 0, 0, nil
    local function atProcessor()
        local c = hauler.Location
        return c.X >= PROCESSOR.X and c.X <= PROCESSOR.X + 2 and c.Y >= PROCESSOR.Y and c.Y <= PROCESSOR.Y + 2
    end
    local function wait()
        waited = waited + 1
        if hauler.Location.Y >= 17 then left = true end
        parked = left and atProcessor() and hauler.Location == last and parked + 1 or 0
        last = hauler.Location
        if parked < 6 then
            if waited > 90 then check(false, "the hauler came back to the processor within 90 s"); return end
            later(1, wait)
            return
        end
        check(p.Resources == 3000, "a loaded hauler waits 6 s at the full processor and nothing is added (" .. stored() .. ")")
        capture("silo-hauler-blocked")
        later(1, function()
            look(HOME)
            local s = silo()
            Trigger.AfterDelay(8, function() capture("silo-make-early") end)
            Trigger.AfterDelay(20, function() capture("silo-make-late") end)
            check(p.ResourceCapacity == 6000 or p.ResourceCapacity == 3000, "silo placed")
            local since = 0
            local function unloaded()
                since = since + 1
                if p.Resources < 3500 and since < 20 then later(1, unloaded); return end
                check(p.ResourceCapacity == 6000, "a processor and a silo store 6000 (" .. p.ResourceCapacity .. ")")
                check(p.Resources == 3500, "the blocked hauler unloads its full 500 (" .. stored() .. ", " .. since .. " s)")
                hauler.Destroy()
                later(1, function() nextStep(s) end)
            end
            later(1, unloaded)
        end)
    end
    later(1, wait)
end

-- 2. The gauge follows the storage. tools/check_silo.py measures the window in these pictures.
local function gauge(s, nextStep)
    local shots = {}
    for _, state in ipairs({ "intact", "damaged" }) do
        for _, amount in ipairs({ 0, 1500, 3000, 4500, 6000 }) do shots[#shots + 1] = { state, amount } end
    end
    local function shoot(i)
        if i > #shots then
            s.Health = s.MaxHealth
            p.Resources = 3000
            print("AIRLAB INPUT: move,640,490 click,1 move,900,800")
            later(1, function()
                capture("silo-selected")
                later(1, function()
                    print("AIRLAB INPUT: move,900,800 click,1")
                    nextStep()
                end)
            end)
            return
        end
        s.Health = shots[i][1] == "damaged" and math.floor(s.MaxHealth * 0.4) or s.MaxHealth
        p.Resources = shots[i][2]
        -- Screenshots lag a little, so each state is held before and after its capture.
        later(1, function()
            check(p.Resources == shots[i][2], "storage set to " .. stored() .. " (" .. shots[i][1] .. ")")
            capture("gauge-" .. shots[i][1] .. "-" .. shots[i][2])
            later(1, function() shoot(i + 1) end)
        end)
    end
    shoot(1)
end

-- 3. Low power does not change the storage.
local function lowPower(nextStep)
    p.Resources = 4000
    local places = {}
    for _, g in ipairs({ Gen1, Gen2, Gen3 }) do places[#places + 1] = g.Location; g.Destroy() end
    later(3, function()
        check(p.PowerProvided < p.PowerDrained, "the base is short of power (" .. p.PowerProvided .. " for " .. p.PowerDrained .. ")")
        check(p.ResourceCapacity == 6000 and p.Resources == 4000, "low power keeps the storage (" .. stored() .. ")")
        for _, cell in ipairs(places) do Actor.Create("fc.generator", true, { Owner = p, Location = cell }) end
        later(3, nextStep)
    end)
end

-- 4. A destroyed silo takes its share of the slag; a sold one only what no longer fits.
local function lose(s, nextStep)
    s.Kill()
    for _, t in ipairs({ 4, 12, 24 }) do Trigger.AfterDelay(t, function() capture("silo-destroyed-" .. t) end) end
    later(2, function()
        check(p.ResourceCapacity == 3000 and p.Resources == 2000, "destroying the silo at 4000 of 6000 leaves " .. stored())
        nextStep()
    end)
end

local function sell(amount, left, nextStep)
    local s = silo()
    later(3, function()
        p.Resources = amount
        local cash = p.Cash
        s.Sell()
        if amount == 5000 then Trigger.AfterDelay(14, function() capture("silo-sell") end) end
        later(4, function()
            check(s.IsDead or not s.IsInWorld, "the silo is sold")
            check(p.ResourceCapacity == 3000 and p.Resources == left, "selling it at " .. amount .. " of 6000 leaves " .. stored())
            note("sell refund " .. (p.Cash - cash))
            nextStep()
        end)
    end)
end

-- 5. Without a processor the queue refuses it; with one it is accepted and costs exactly 150.
local function produce(nextStep)
    Processor.Destroy()
    later(1, function()
        check(not p.HasPrerequisites({ "fc.processor" }), "the processor is gone")
        p.Build({ "fc.silo" })
        later(1, function()
            check(not p.IsProducing("fc.silo"), "building queue refuses fc.silo without a processor")
            Actor.Create("fc.processor", true, { Owner = p, Location = PROCESSOR })
            later(4, function()
                for _, h in ipairs(p.GetActorsByType("fc.hauler")) do h.Destroy() end
                p.Resources = 0
                local cash = p.Cash
                p.Build({ "fc.silo" })
                Trigger.AfterDelay(5, function()
                    check(p.IsProducing("fc.silo"), "building queue accepts fc.silo with a processor and an HQ")
                end)
                local waited = 0
                local function poll()
                    waited = waited + 1
                    if cash - p.Cash < 150 and waited < 60 then later(1, poll); return end
                    later(2, function()
                        check(cash - p.Cash == 150, "fc.silo production spends exactly 150 (spent " .. (cash - p.Cash) .. ")")
                        capture("silo-sidebar")
                        nextStep()
                    end)
                end
                later(1, poll)
            end)
        end)
    end)
end

local function finish() later(1, function() print("AIRLAB PASSED: suite complete") end) end

-- PART is set by tools/check_silo.py: the two halves are independent and run as two games at the same time.
WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    p.Cash = 20000
    later(1, function()
        if PART == "gauge" then
            unblock(function(s) gauge(s, finish) end)
            return
        end
        for _, h in ipairs(p.GetActorsByType("fc.hauler")) do h.Destroy() end
        look(HOME)
        local s = silo()
        later(3, function()
            lowPower(function()
                lose(s, function()
                    sell(5000, 3000, function() sell(1000, 1000, function() produce(finish) end) end)
                end)
            end)
        end)
    end)
end
