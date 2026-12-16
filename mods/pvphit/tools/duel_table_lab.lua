-- Private balance duel table (not shipped). check_duel_table.py prepends UNITS, BUDGET, TIMEOUT and SLOTS.
-- Every unordered pair of combat units fights at roughly equal cost in its own arena; then every unit
-- type attacks a lone FC.FACTORY. Values are never overridden; the only lab actor is DUEL.SIEGE, a Siege
-- that is braced from the start (Lua cannot issue the deploy order), so Siege fights are "defend a spot".
-- Output: "AIRLAB NOTE: DUEL|..." and "AIRLAB NOTE: BUILDING|..." lines parsed by the Python runner.
local p, blue
local ROWS, COLS = 4, 2
local GAP = 18 -- cells between the two start lines

local function arenaOrigin(slot)
    local r, c = (slot - 1) % ROWS, math.floor((slot - 1) / ROWS)
    return CPos.New(10 + c * 64, 14 + r * 30)
end

local function spawn(unit, owner, cell, facing, n)
    local kind = unit.siege and "duel.siege" or unit.id
    local out = {}
    local cols = math.max(1, math.ceil(math.sqrt(n)))
    for i = 1, n do
        local dx, dy = math.floor((i - 1) / cols), (i - 1) % cols - math.floor(cols / 2)
        local c = CPos.New(cell.X + (facing == Angle.East and -dx or dx), cell.Y + dy)
        local init = { Owner = owner, Location = c, Facing = facing }
        if unit.air then
            init.CenterPosition = Map.CenterOfCell(c) + WVec.New(0, 0, Actor.CruiseAltitude(kind))
        end
        out[#out + 1] = Actor.Create(kind, true, init)
    end
    return out
end

local function alive(group)
    local n = 0
    for _, a in ipairs(group) do if not a.IsDead then n = n + 1 end end
    return n
end

local function lost(group, cost)
    local v = 0
    for _, a in ipairs(group) do
        if a.IsDead then v = v + cost else v = v + cost * (1 - a.Health / a.MaxHealth) end
    end
    return math.floor(v + 0.5)
end

local function centroid(group, fallback)
    local x, y, n = 0, 0, 0
    for _, a in ipairs(group) do
        if not a.IsDead then x = x + a.Location.X; y = y + a.Location.Y; n = n + 1 end
    end
    if n == 0 then return fallback end
    return CPos.New(math.floor(x / n + 0.5), math.floor(y / n + 0.5))
end

local function clearArena(origin)
    local tl = Map.CenterOfCell(CPos.New(origin.X - 12, origin.Y - 12))
    local br = Map.CenterOfCell(CPos.New(origin.X + GAP + 12, origin.Y + 12))
    for _, a in ipairs(Map.ActorsInBox(tl, br)) do
        if (a.Owner == p or a.Owner == blue) and not a.IsDead then a.Destroy() end
    end
end

local function count(unit) return math.max(1, math.floor(BUDGET / unit.cost + 0.5)) end

-- Order the movers on one side: attack-move toward the enemy; idle ones are re-sent every 4 s so units
-- that walked past an enemy (or under aircraft they cannot shoot) keep engaging inside the arena only.
local function push(group, unit, enemies, fallback)
    if unit.siege then return end
    local goal = centroid(enemies, fallback)
    for _, a in ipairs(group) do
        if not a.IsDead and a.IsIdle then a.AttackMove(goal, 1) end
    end
end

local function fight(slot, A, B, done)
    local o = arenaOrigin(slot)
    local aStart, bStart = o, CPos.New(o.X + GAP, o.Y)
    local na, nb = count(A), count(B)
    local ga = spawn(A, p, aStart, Angle.East, na)
    local gb = spawn(B, blue, bStart, Angle.West, nb)
    local start = DateTime.GameTime
    local function tick()
        local la, lb = alive(ga), alive(gb)
        local elapsed = DateTime.GameTime - start
        if la == 0 or lb == 0 or elapsed >= DateTime.Seconds(TIMEOUT) then
            local winner = (la > 0 and lb == 0) and A.id or (lb > 0 and la == 0) and B.id or "draw"
            print(string.format("AIRLAB NOTE: DUEL|%s|%s|%d|%d|%d|%d|%d|%d|%d|%s|%d", A.id, B.id, na, nb,
                na * A.cost, nb * B.cost, lost(ga, A.cost), lost(gb, B.cost), elapsed, winner,
                (elapsed >= DateTime.Seconds(TIMEOUT)) and 1 or 0))
            clearArena(o)
            Trigger.AfterDelay(DateTime.Seconds(2), done)
            return
        end
        push(ga, A, gb, bStart); push(gb, B, ga, aStart)
        Trigger.AfterDelay(DateTime.Seconds(4), tick)
    end
    Trigger.AfterDelay(5, tick)
end

local function siegeBuilding(slot, A, done)
    local o = arenaOrigin(slot)
    local target = Actor.Create("fc.factory", true, { Owner = blue, Location = CPos.New(o.X + GAP, o.Y - 1) })
    local startCell = A.siege and CPos.New(o.X + GAP - 8, o.Y) or o
    local n = count(A)
    local g = spawn(A, p, startCell, Angle.East, n)
    local start = DateTime.GameTime
    local function order()
        for _, a in ipairs(g) do
            if not a.IsDead and a.IsIdle and not target.IsDead then a.Attack(target, not A.siege, true) end
        end
    end
    local function tick()
        local elapsed = DateTime.GameTime - start
        if target.IsDead or alive(g) == 0 or elapsed >= DateTime.Seconds(TIMEOUT) then
            local hp = target.IsDead and 0 or target.Health
            print(string.format("AIRLAB NOTE: BUILDING|%s|fc.factory|%d|%d|%d|%d|%d", A.id, n, n * A.cost,
                target.IsDead and 1 or 0, hp, elapsed))
            clearArena(o)
            Trigger.AfterDelay(DateTime.Seconds(2), done)
            return
        end
        order()
        Trigger.AfterDelay(DateTime.Seconds(4), tick)
    end
    Trigger.AfterDelay(5, function() order(); tick() end)
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    blue = Player.GetPlayer("Blue")
    Camera.Position = Map.CenterOfCell(CPos.New(40, 50))
    local jobs = {}
    for i = 1, #UNITS do
        for j = i + 1, #UNITS do
            if not (UNITS[i].siege and UNITS[j].siege) then
                jobs[#jobs + 1] = function(slot, done) fight(slot, UNITS[i], UNITS[j], done) end
            end
        end
    end
    for i = 1, #UNITS do
        jobs[#jobs + 1] = function(slot, done) siegeBuilding(slot, UNITS[i], done) end
    end
    print("AIRLAB NOTE: JOBS|" .. #jobs)
    local nextJob, running = 1, 0
    local function pump(slot)
        if nextJob > #jobs then
            if running == 0 then print("AIRLAB PASSED: suite complete") end
            return
        end
        local job = jobs[nextJob]; nextJob = nextJob + 1; running = running + 1
        job(slot, function() running = running - 1; pump(slot) end)
    end
    for s = 1, SLOTS do pump(s) end
end
