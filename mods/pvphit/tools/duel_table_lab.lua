-- Private balance duel table (not shipped). check_duel_table.py prepends UNITS, BUDGET, TIMEOUT and SLOTS,
-- and with --only also ONLY, the one unit whose fights are run.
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

-- Count damage to `victims` dealt by anyone outside `own` (another fight's unit that wandered in).
local function watch(victims, own)
    local foreign = { hits = 0 }
    for _, v in ipairs(victims) do
        Trigger.OnDamaged(v, function(_, attacker, amount)
            if amount <= 0 then return end
            for _, a in ipairs(own) do if a == attacker then return end end
            -- A shot-down aircraft's falling husk belongs to the fight that downed it.
            if attacker and string.sub(attacker.Type, -5) == ".husk" then return end
            foreign.hits = foreign.hits + 1
            if foreign.hits <= 2 then
                print("AIRLAB NOTE: FOREIGN|" .. v.Type .. "|" .. (attacker and attacker.Type or "nil") .. "|"
                    .. (attacker and attacker.Owner.Name or "-") .. "|" .. amount .. "|" .. tostring(attacker and attacker.IsDead))
            end
        end)
    end
    return foreign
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

-- Remove a fight's own units wherever they are: units that chased out of the arena box (e.g. a Flue
-- following aircraft) would otherwise survive clearArena and shoot into a later fight in that slot.
-- Destroy() only queues RemoveSelf after the current activity, so busy units need Stop() first.
local function clearGroups(...)
    for _, group in ipairs({ ... }) do
        for _, a in ipairs(group) do if not a.IsDead then a.Stop(); a.Destroy() end end
    end
end

local function clearArena(origin)
    local tl = Map.CenterOfCell(CPos.New(origin.X - 12, origin.Y - 12))
    local br = Map.CenterOfCell(CPos.New(origin.X + GAP + 12, origin.Y + 12))
    for _, a in ipairs(Map.ActorsInBox(tl, br)) do
        if (a.Owner == p or a.Owner == blue) and not a.IsDead then a.Stop(); a.Destroy() end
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
    local both = {}
    for _, a in ipairs(ga) do both[#both + 1] = a end
    for _, a in ipairs(gb) do both[#both + 1] = a end
    local foreign = watch(both, both)
    local start = DateTime.GameTime
    local function tick()
        local la, lb = alive(ga), alive(gb)
        local elapsed = DateTime.GameTime - start
        if la == 0 or lb == 0 or elapsed >= DateTime.Seconds(TIMEOUT) then
            local winner = (la > 0 and lb == 0) and A.id or (lb > 0 and la == 0) and B.id or "draw"
            print(string.format("AIRLAB NOTE: DUEL|%s|%s|%d|%d|%d|%d|%d|%d|%d|%s|%d|%d", A.id, B.id, na, nb,
                na * A.cost, nb * B.cost, lost(ga, A.cost), lost(gb, B.cost), elapsed, winner,
                (elapsed >= DateTime.Seconds(TIMEOUT)) and 1 or 0, foreign.hits))
            clearGroups(ga, gb)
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
    local foreign = watch(g, {})  -- the factory has no weapon: any damage to the attackers is foreign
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
            print(string.format("AIRLAB NOTE: BUILDING|%s|fc.factory|%d|%d|%d|%d|%d|%d", A.id, n, n * A.cost,
                target.IsDead and 1 or 0, hp, elapsed, foreign.hits))
            clearGroups(g)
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
    -- Aircraft drift out of their arena and attack whatever they meet, and anti-air units shoot them down,
    -- so a job with aircraft runs alone. Jobs wait until they can start; foreign damage is still counted.
    local jobs = {}
    local function add(run, ...)
        local air, wanted = false, ONLY == nil
        for _, u in ipairs({ ... }) do air = air or u.air; wanted = wanted or u.id == ONLY end
        if not wanted then return end
        jobs[#jobs + 1] = { run = run, air = air }
    end
    for i = 1, #UNITS do
        for j = i + 1, #UNITS do
            if not (UNITS[i].siege and UNITS[j].siege) then
                add(function(slot, done) fight(slot, UNITS[i], UNITS[j], done) end, UNITS[i], UNITS[j])
            end
        end
    end
    for i = 1, #UNITS do
        add(function(slot, done) siegeBuilding(slot, UNITS[i], done) end, UNITS[i])
    end
    print("AIRLAB NOTE: JOBS|" .. #jobs)
    local running, airRunning, left = 0, 0, #jobs
    local function pump(slot)
        if left == 0 then
            if running == 0 then print("AIRLAB PASSED: suite complete") end
            return
        end
        local pick
        for _, job in ipairs(jobs) do
            if not job.started and not (job.air and running > 0) and airRunning == 0 then
                pick = job; break
            end
        end
        if not pick then Trigger.AfterDelay(25, function() pump(slot) end); return end
        pick.started = true; left = left - 1; running = running + 1
        if pick.air then airRunning = airRunning + 1 end
        pick.run(slot, function()
            running = running - 1
            if pick.air then airRunning = airRunning - 1 end
            pump(slot)
        end)
    end
    for s = 1, SLOTS do pump(s) end
end
