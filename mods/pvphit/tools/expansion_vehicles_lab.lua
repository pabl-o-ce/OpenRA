-- Private generated laboratory for FC.CINDER and FC.LANCE. Runtime values are not overridden;
-- expected numbers below are the owner-accepted table (2026-12-03) and must match the rules.
local p, blue
local failed = false
local SPEC = {
    ["fc.cinder"] = { cost = 1100, tolerance = 32, light = 2880, heavy = 960, inRange = 2, outRange = 6,
                      fireDelay = 0, speed = nil },
    ["fc.lance"] = { cost = 1600, tolerance = 8, light = 8400, heavy = 18200, inRange = 5, outRange = 10,
                     fireDelay = 8, speed = 1400, muzzle = 1200 },
}
local ORIGIN = CPos.New(20, 52)

local function check(ok, message)
    if failed then return end
    if not ok then failed = true; FatalError("EXPVEH FAILED: " .. message); return end
    print("EXPVEH PASSED: " .. message)
end
local function later(seconds, action)
    Trigger.AfterDelay(DateTime.Seconds(seconds), function() if not failed then action() end end)
end
local function capture(name) print("EXPVEH CAPTURE: " .. name) end
local function arc(a, b)
    local d = math.abs(a - b) % 1024
    return math.min(d, 1024 - d)
end
local function count(kind) return #p.GetActorsByType(kind) end

-- One attacker against one target, `dx` cells east. Records every hit with tick and hull facing.
local function duel(kind, targetKind, dx, faceTarget, seconds, done)
    local targetCell = CPos.New(ORIGIN.X + dx, ORIGIN.Y)
    local direction = (Map.CenterOfCell(targetCell) - Map.CenterOfCell(ORIGIN)).Facing
    local initial = faceTarget and direction or Angle.North
    local r = { hits = {}, ticks = {}, facings = {}, expected = direction.Angle, initial = initial.Angle,
                created = DateTime.GameTime }
    local unit = Actor.Create(kind, true, { Owner = p, Location = ORIGIN, Facing = initial })
    local target = Actor.Create(targetKind, true, { Owner = blue, Location = targetCell })
    unit.Stance = "HoldFire"
    r.distance = (target.CenterPosition - unit.CenterPosition)
    r.distance = math.sqrt(r.distance.X * r.distance.X + r.distance.Y * r.distance.Y)
    check(unit.Location == ORIGIN and target.Location == targetCell, kind .. " duel actors spawn on their cells")
    Trigger.OnDamaged(target, function(self, attacker, amount)
        if attacker == unit and amount > 0 then
            r.hits[#r.hits + 1] = amount
            r.ticks[#r.ticks + 1] = DateTime.GameTime
            r.facings[#r.facings + 1] = unit.Facing.Angle
            print("EXPVEH DAMAGE: " .. kind .. " -> " .. targetKind .. " " .. amount .. " tick " ..
                (DateTime.GameTime - r.created) .. " facing " .. unit.Facing.Angle)
        end
    end)
    Trigger.AfterDelay(1, function()
        if failed then return end
        unit.Attack(target, false, true)
    end)
    later(seconds, function()
        r.final = unit.Facing.Angle
        done(r, function()
            -- Destroy is queued behind the current activity; stop the attack first.
            if not unit.IsDead then unit.Stop(); unit.Destroy() end
            if not target.IsDead then target.Stop(); target.Destroy() end
        end)
    end)
end

local function suite(kind, nextStep)
    local s = SPEC[kind]
    -- Hull aim: target 90 degrees off the initial heading; the hull must turn before the first hit.
    duel(kind, "expveh.target-light", s.inRange, false, 5, function(r, cleanup)
        check(#r.hits >= 1, kind .. " hits a light target after turning")
        check(arc(r.initial, r.expected) > s.tolerance, kind .. " aim test starts outside the firing arc")
        check(arc(r.facings[1], r.expected) <= s.tolerance,
            kind .. " first hit only inside FacingTolerance " .. s.tolerance .. " (facing " .. r.facings[1] ..
            ", target bearing " .. r.expected .. ")")
        check(r.hits[1] == s.light, kind .. " light hit is " .. s.light .. " (got " .. r.hits[1] .. ")")
        capture(kind .. "-aim")
        cleanup()
        duel(kind, "expveh.target-heavy", s.inRange, true, 5, function(h, cleanupHeavy)
            check(#h.hits >= 1 and h.hits[1] == s.heavy,
                kind .. " heavy hit is " .. s.heavy .. " (got " .. tostring(h.hits[1]) .. ")")
            if s.speed then
                -- 1 tick until the scripted order, FireDelay, then whole-tick bullet travel from the
                -- muzzle (LocalOffset forward) to the target centre. Upper bound catches extra delay.
                local travel = math.floor((h.distance - s.muzzle) / s.speed)
                local expected = 1 + s.fireDelay + travel
                local elapsed = h.ticks[1] - h.created
                check(elapsed >= expected and elapsed <= expected + 2,
                    kind .. " hit lands " .. elapsed .. " ticks after creation: order 1 + FireDelay " ..
                    s.fireDelay .. " + travel " .. travel .. " (allowed " .. expected .. "-" .. (expected + 2) .. ")")
            end
            capture(kind .. "-firing")
            cleanupHeavy()
            duel(kind, "expveh.target-light", s.outRange, true, 4, function(o, cleanupOut)
                check(#o.hits == 0, kind .. " cannot hit a target " .. s.outRange .. " cells away")
                cleanupOut()
                later(1, function()
                    check(count(kind) == 0, kind .. " duel actors were removed before the next step")
                    nextStep()
                end)
            end)
        end)
    end)
end

local function deaths(units)
    local before = { cinder = count("fc.cinder.husk"), lance = count("fc.lance.husk") }
    Camera.Position = units[1].CenterPosition
    units[1].Kill()
    units[2].Kill()
    later(1, function()
        capture("husks")
        check(count("fc.cinder.husk") == before.cinder + 1, "Cinder death leaves an FC.CINDER.HUSK")
        check(count("fc.lance.husk") == before.lance + 1, "Lance death leaves an FC.LANCE.HUSK")
        Camera.Position = Map.CenterOfCell(CPos.New(24, 52))
        suite("fc.cinder", function()
            suite("fc.lance", function()
                if not failed then print("EXPVEH PASSED: suite complete") end
            end)
        end)
    end)
end

local function movement(units)
    local starts = {}
    for i, unit in ipairs(units) do
        starts[i] = unit.Location
        unit.Move(CPos.New(26 + i * 4, 44))
    end
    later(2, function() capture("moving") end)
    later(8, function()
        for i, unit in ipairs(units) do
            check(unit.Location ~= starts[i], unit.Type .. " moves on order")
        end
        deaths(units)
    end)
end

local function produce(kind, done)
    local cash = p.Cash
    check(p.Build({ kind }, function(actors)
        check(#actors == 1 and actors[1].Type == kind, "Vehicle queue produces one " .. kind)
        check(cash - p.Cash == SPEC[kind].cost, kind .. " costs exactly " .. SPEC[kind].cost)
        -- The queue counts as busy until this callback returns; start the next build a tick later.
        Trigger.AfterDelay(1, function() if not failed then done(actors[1]) end end)
    end), "Vehicle queue accepts " .. kind .. " with ~fc.vehicles")
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    blue = Player.GetPlayer("Blue")
    p.Cash = 10000
    Camera.Position = Map.CenterOfCell(CPos.New(31, 16))
    later(4, function() capture("directions") end)
    later(6, function()
        Camera.Position = Map.CenterOfCell(CPos.New(16, 46))
        produce("fc.cinder", function(cinder)
            produce("fc.lance", function(lance)
                capture("produced")
                movement({ cinder, lance })
            end)
        end)
    end)
end
