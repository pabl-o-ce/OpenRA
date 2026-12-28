-- Private lab for the Kiln walls (GitHub #23 step G). Values: owner-accepted step R table (2026-12-28).
-- Runner: tools/check_walls.py, which sets PART to "build" (production, real mouse placement), "looks" (build-up,
-- damage looks, selling, prerequisites, crushing, shot blocking) or "break" (hits to break, auto-targeting).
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
local function at(x, y) return CPos.New(x, y) end
local function look(x, y) Camera.Position = Map.CenterOfCell(at(x, y)) end
local function wall(kind, owner, x, y) return Actor.Create(kind, true, { Owner = owner, Location = at(x, y) }) end
local function unit(kind, owner, x, y, facing)
    local a = Actor.Create(kind, true, { Owner = owner, Location = at(x, y), Facing = facing or Angle.East })
    if a.HasProperty("Stance") then a.Stance = "HoldFire" end
    return a
end
local function clear(list)
    for _, a in ipairs(list) do
        if not a.IsDead and a.IsInWorld then
            if a.HasProperty("Stop") then a.Stop() end
            a.Destroy()
        end
    end
end

-- == build ==========================================================================
local VIEW = at(21, 34)              -- the Refit Gantry at 20,30 gives the buildable area
local SLOT = { ["fc.fender"] = 1, ["fc.baffle"] = 2 }     -- palette: Generator, Fender, Baffle, Processor ...
local COST = { ["fc.fender"] = 30, ["fc.baffle"] = 200 }

local function count(kind) return #p.GetActorsByType(kind) end
local function has(kind, x, y)
    for _, a in ipairs(p.GetActorsByType(kind)) do
        if a.Location == at(x, y) then return true end
    end
    return false
end

-- Produce one wall, place it with real clicks and count what appears.
local function place(kind, x, y, expected, label, nextStep)
    local cash, before = p.Cash, count(kind)
    check(p.Build({ kind }), "building queue accepts " .. kind .. " for: " .. label)
    local waited = 0
    local function ready()
        waited = waited + 1
        if cash - p.Cash < COST[kind] then
            if waited > 60 then check(false, kind .. " production finished within 60 s"); return end
            later(1, ready)
            return
        end
        later(0.6, function()
            local slot = SLOT[kind]
            print("AIRLAB INPUT: move," .. (1100 + slot % 3 * 60) .. "," .. (320 + math.floor(slot / 3) * 48) ..
                " click,1 wait,0.2 move," .. (640 + (x - VIEW.X) * 24) .. "," .. (500 + (y - VIEW.Y) * 24) ..
                " wait,0.3 click,1 wait,0.1 move,950,860")
            later(2.5, function()
                local added = count(kind) - before
                check(has(kind, x, y) and added == expected and cash - p.Cash == COST[kind],
                    label .. ": " .. added .. " new " .. kind .. " for " .. (cash - p.Cash) .. " (expected " .. expected ..
                    " for " .. COST[kind] .. ")")
                nextStep()
            end)
        end)
    end
    later(1, ready)
end

local function chain(steps)
    local i = 0
    local function step()
        i = i + 1
        if steps[i] and not failed then steps[i](step) end
    end
    step()
end

local function looks(nextStep)
    -- Placed by script on free ground: a run of each wall, and RA's concrete wall for comparison.
    local x0, y0 = 40, 40
    look(x0 + 4, y0 + 4)
    local rows = {}
    for row, kind in ipairs({ "fc.baffle", "fc.fender", "brik" }) do
        rows[row] = {}
        for i = 0, 5 do rows[row][i] = wall(kind, p, x0 + i, y0 + row * 2) end
        for j = 1, 1 do rows[row][6] = wall(kind, p, x0 + 7, y0 + row * 2) end
    end
    -- Damaged while still rising: must finish the build-up, then show the damaged look.
    Trigger.AfterDelay(3, function() rows[1][2].Health = 14000 end)
    Trigger.AfterDelay(6, function() capture("walls-rising") end)
    later(2, function()
        capture("walls-finished-one-damaged-early")
        for row = 1, 3 do
            rows[row][1].Health = math.floor(rows[row][1].MaxHealth * 0.76)
            rows[row][3].Health = math.floor(rows[row][3].MaxHealth * 0.70)
            rows[row][4].Health = math.floor(rows[row][4].MaxHealth * 0.40)
        end
        later(1, function()
            capture("walls-damage-76-70-40-percent")
            rows[1][3].Kill(); rows[2][3].Kill()
            Trigger.AfterDelay(4, function() capture("walls-destroyed-baffle-burst") end)
            later(2, function()
                capture("walls-gap-after-destruction")
                local cash = p.Cash
                rows[1][6].Sell(); rows[2][6].Sell()
                later(2, function()
                    check(not rows[1][6].IsInWorld and not rows[2][6].IsInWorld and p.Cash == cash,
                        "selling both walls removes them and pays 0 (got " .. (p.Cash - cash) .. ")")
                    nextStep()
                end)
            end)
        end)
    end)
end

local function prerequisites(nextStep)
    for _, g in ipairs({ Gen1, Gen2, Gen3 }) do g.Kill() end
    later(2, function()
        -- Build() returns true for locked items too, so look at what is really produced and paid.
        local cash = p.Cash
        p.Build({ "fc.baffle" })
        later(2, function()
            check(not p.IsProducing("fc.baffle") and p.Cash == cash, "without a Generator fc.baffle is not produced")
            p.Build({ "fc.fender" })
            later(4, function()
                check(p.IsProducing("fc.fender") and p.Cash < cash, "without a Generator fc.fender is still produced")
                nextStep()
            end)
        end)
    end)
end

local function build()
    look(VIEW.X, VIEW.Y)
    later(2, function()
        capture("sidebar")
        chain({
            function(n) place("fc.baffle", 14, 37, 1, "first Baffle", n) end,
            function(n) place("fc.baffle", 21, 37, 7, "Baffle 7 cells away fills the line", n) end,
            function(n) place("fc.baffle", 29, 37, 1, "Baffle 8 cells away stays alone", n) end,
            function(n) place("fc.baffle", 14, 30, 7, "Baffle corner", n) end,
            function(n) place("fc.baffle", 17, 33, 6, "Baffle links two ways and makes T junctions", n) end,
            function(n) capture("baffle-placed"); place("fc.fender", 14, 39, 1, "first Fender", n) end,
            function(n) place("fc.fender", 21, 39, 7, "Fender 7 cells away fills the line", n) end,
            function(n) place("fc.fender", 22, 37, 1, "Fender beside a Baffle links to nothing", n) end,
            function() capture("both-placed"); print("AIRLAB PASSED: suite complete") end
        })
    end)
end

-- == combat =========================================================================
-- A unit inside a closed 5x5 ring of enemy walls is told to leave.
local RINGS = {
    { "fc.tank", "fc.fender", true }, { "fc.tank", "fc.baffle", false }, { "fc.scout", "fc.fender", false },
    { "fc.scout", "fc.baffle", false }, { "fc.trooper", "fc.fender", false }, { "fc.trooper", "fc.baffle", false },
    { "4tnk", "fc.baffle", true }, { "fc.sagger", "fc.fender", true }
}

local function crushing(nextStep)
    local all, results = {}, {}
    look(39, 14)
    for i, r in ipairs(RINGS) do
        local x, y = 28 + (i - 1) % 4 * 8, 8 + math.floor((i - 1) / 4) * 11
        local ring = {}
        for dx = -2, 2 do
            for dy = -2, 2 do
                if math.abs(dx) == 2 or math.abs(dy) == 2 then
                    ring[#ring + 1] = wall(r[2], blue, x + dx, y + dy); all[#all + 1] = ring[#ring]
                end
            end
        end
        local u = unit(r[1], p, x, y, Angle.South)
        all[#all + 1] = u
        later(1, function() u.Move(at(x, y + 5)) end)
        results[i] = { unit = u, ring = ring, x = x, y = y }
    end
    later(3, function() capture("crushing") end)
    later(10, function()
        capture("crushing-after")
        for i, r in ipairs(RINGS) do
            local s, lost = results[i], 0
            for _, w in ipairs(s.ring) do if w.IsDead then lost = lost + 1 end end
            local out = math.abs(s.unit.Location.X - s.x) > 2 or math.abs(s.unit.Location.Y - s.y) > 2
            check(out == r[3] and (lost > 0) == r[3], r[1] .. (r[3] and " crushes " or " cannot cross ") .. r[2] ..
                " (outside " .. tostring(out) .. ", walls lost " .. lost .. ")")
        end
        clear(all)
        later(1, nextStep)
    end)
end

-- Shooter, a wall line two or three cells ahead, and a target behind it. blocked: nil = only noted.
local LANES = {
    { kind = "fc.tank", target = 4, blocked = true }, { kind = "fc.scout", target = 3, blocked = true },
    { kind = "fc.lance", target = 5, blocked = true }, { kind = "fc.breacher", target = 4, blocked = true },
    { kind = "fc.sagger", target = 4, blocked = true }, { kind = "fc.gatewatch", target = 4, blocked = true },
    { kind = "duel.siege", target = 6, blocked = false }, { kind = "fc.flue", target = 4 }
}

local function shots(nextStep)
    local all, lanes = {}, {}
    look(40, 30)
    for column, kind in ipairs({ "fc.baffle", "fc.fender" }) do
        for i, lane in ipairs(LANES) do
            local x, y = 28 + (column - 1) * 16, 5 + i * 6
            local s = { lane = lane, kind = kind, target = 0, wall = 0 }
            for dy = -1, 1 do
                -- The Gatewatch is two cells wide, so its wall stands one cell further right.
                local w = wall(kind, p, x + 2 + (lane.kind == "fc.gatewatch" and 1 or 0), y + dy)
                Trigger.OnDamaged(w, function(_, _, amount) if amount > 0 then s.wall = s.wall + 1 end end)
                all[#all + 1] = w
            end
            local t = unit("fc.hauler", blue, x + lane.target, y, Angle.South)
            Trigger.OnDamaged(t, function(_, _, amount) if amount > 0 then s.target = s.target + 1 end end)
            local g = lane.kind == "fc.gatewatch" and wall(lane.kind, p, x, y) or unit(lane.kind, p, x, y, Angle.East)
            all[#all + 1] = t; all[#all + 1] = g
            later(3, function()
                g.Attack(t, false, true)
            end)
            lanes[#lanes + 1] = s
        end
    end
    later(6, function() capture("shot-blocking") end)
    later(16, function()
        for _, s in ipairs(lanes) do
            local text = s.lane.kind .. " over an own " .. s.kind .. ": target hit " .. s.target .. " times, wall " .. s.wall
            if s.lane.blocked == nil then note(text)
            elseif s.kind == "fc.fender" then check(s.target > 0 and s.wall == 0, text .. " (passes)")
            elseif s.lane.blocked then check(s.target == 0 and s.wall > 0, text .. " (stopped)")
            else check(s.target > 0 and s.wall == 0, text .. " (flies over)") end
        end
        clear(all)
        later(1, nextStep)
    end)
end

-- Hits one attacker needs to break one enemy segment; and nothing shoots at walls by itself.
local BREAK = {
    { "duel.siege", "fc.baffle", 5, 3 }, { "fc.lance", "fc.baffle", 4, 5 }, { "fc.tank", "fc.baffle", 3, 15 },
    { "fc.tank", "fc.fender", 3, 5 }
}

local function breaking(nextStep)
    local all, done = {}, 0
    look(40, 26)
    for i, b in ipairs(BREAK) do
        local x, y, hits = 34, 10 + i * 7, 0
        local w, g = wall(b[2], blue, x + b[3], y), unit(b[1], p, x, y, Angle.East)
        all[#all + 1] = w; all[#all + 1] = g
        local first
        Trigger.OnDamaged(w, function(_, _, amount)
            if amount > 0 then hits = hits + 1; first = first or DateTime.GameTime end
        end)
        Trigger.OnKilled(w, function()
            check(hits == b[4], b[1] .. " breaks " .. b[2] .. " in " .. hits .. " hits (expected " .. b[4] .. "), " ..
                (DateTime.GameTime - first) / 25 .. " s after the first hit")
            if i == 1 then Trigger.AfterDelay(4, function() capture("baffle-destroyed") end) end
            done = done + 1
        end)
        later(2, function()
            g.Attack(w, false, true)
        end)
    end
    -- Idle guns that may fire at will, next to enemy walls.
    local touched = 0
    for i, kind in ipairs({ "fc.baffle", "fc.fender" }) do
        for j = 0, 3 do
            local w = wall(kind, blue, 50 + j, 20 + i * 10)
            Trigger.OnDamaged(w, function() touched = touched + 1 end)
            all[#all + 1] = w
        end
        local tank, scout = unit("fc.tank", p, 50, 23 + i * 10), unit("fc.scout", p, 52, 23 + i * 10)
        tank.Stance = "AttackAnything"; scout.Stance = "AttackAnything"
        all[#all + 1] = tank; all[#all + 1] = scout; all[#all + 1] = wall("fc.gatewatch", p, 54, 22 + i * 10)
    end
    later(48, function()
        check(done == #BREAK, "all " .. #BREAK .. " walls were broken (" .. done .. ")")
        check(touched == 0, "guns that may fire at will ignore enemy walls (" .. touched .. " hits in 48 s)")
        clear(all)
        later(1, nextStep)
    end)
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    blue = Player.GetPlayer("Blue")
    p.Cash = 20000
    local function complete() print("AIRLAB PASSED: suite complete") end
    -- Engine quirk, same for RA's walls: walls that a script creates inside WorldLoaded are ticked once before they
    -- join the world and stay unlinked. So everything else here starts one second later.
    if PART == "looks" then
        for i = 0, 2 do for row, kind in ipairs({ "fc.baffle", "brik" }) do wall(kind, p, 40 + i, 52 + row * 2) end end
    end
    later(1, function()
        if PART == "build" then build()
        elseif PART == "looks" then
            chain({ looks, function(n) crushing(n) end, function(n) shots(n) end, prerequisites, complete })
        else breaking(complete) end
    end)
end
