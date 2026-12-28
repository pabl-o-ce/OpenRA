-- Private defense table (not shipped). check_defense_table.py prepends UNITS, DEFENSES, BUDGET, TIMEOUT
-- and SLOTS. Every Kiln combat unit type, at ~BUDGET credits, attacks one powered Blue defense
-- (Crucible Spire, with the Gatewatch and Flak Stack as references) in its own arena. Each defense has its
-- own Blue generator, so the shared Blue power pool never goes low. Values are never overridden.
-- Helpers are copied from tools/duel_table_lab.lua (Lua maps have no module system).
-- With SHIELD, 5 Baffle Walls stand two cells in front of the defense.
-- Output: "AIRLAB NOTE: DEFENSE|..." lines parsed by the Python runner.
local p, blue
local ROWS, COLS = 4, 2
local GAP = 18 -- cells between the attackers' start line and the defense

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
            if attacker and string.sub(attacker.Type, -5) == ".husk" then return end
            foreign.hits = foreign.hits + 1
            if foreign.hits <= 2 then
                print("AIRLAB NOTE: FOREIGN|" .. v.Type .. "|" .. (attacker and attacker.Type or "nil") .. "|"
                    .. (attacker and attacker.Owner.Name or "-") .. "|" .. amount)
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

local function assault(slot, D, A, done)
    local o = arenaOrigin(slot)
    local defense = Actor.Create(D.id, true, { Owner = blue, Location = CPos.New(o.X + GAP, o.Y) })
    local gen = Actor.Create("fc.generator", true, { Owner = blue, Location = CPos.New(o.X + GAP + 3, o.Y - 1) })
    local startCell = A.siege and CPos.New(o.X + GAP - 8, o.Y) or o
    local walls = {}
    if SHIELD then
        for dy = -2, 2 do
            walls[#walls + 1] = Actor.Create("fc.baffle", true,
                { Owner = blue, Location = CPos.New(o.X + GAP - 2, o.Y + dy) })
        end
    end
    local n = count(A)
    local g = spawn(A, p, startCell, Angle.East, n)
    local victims, own = { defense }, { defense, gen }
    for _, a in ipairs(g) do victims[#victims + 1] = a; own[#own + 1] = a end
    local foreign = watch(victims, own)
    local start = DateTime.GameTime
    local function order()
        for _, a in ipairs(g) do
            if not a.IsDead and a.IsIdle and not defense.IsDead then a.Attack(defense, not A.siege, true) end
        end
    end
    local function tick()
        local elapsed = DateTime.GameTime - start
        if defense.IsDead or alive(g) == 0 or elapsed >= DateTime.Seconds(TIMEOUT) then
            local hp = defense.IsDead and 0 or defense.Health
            print(string.format("AIRLAB NOTE: DEFENSE|%s|%s|%d|%d|%d|%d|%d|%d|%d|%d", D.id, A.id, n, n * A.cost,
                defense.IsDead and 1 or 0, hp, lost(g, A.cost), elapsed, foreign.hits,
                #walls - alive(walls)))
            clearGroups(g, { defense, gen }, walls)
            clearArena(o)
            Trigger.AfterDelay(DateTime.Seconds(2), done)
            return
        end
        order()
        Trigger.AfterDelay(DateTime.Seconds(4), tick)
    end
    -- Let the generator come online and the defense finish its make animation before the attack.
    Trigger.AfterDelay(DateTime.Seconds(3), function() order(); tick() end)
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    blue = Player.GetPlayer("Blue")
    Camera.Position = Map.CenterOfCell(CPos.New(40, 50))
    local jobs = {}
    for _, D in ipairs(DEFENSES) do
        for _, A in ipairs(UNITS) do
            if ONLY == nil or A.id == ONLY then
                jobs[#jobs + 1] = { run = function(slot, done) assault(slot, D, A, done) end, air = A.air }
            end
        end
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
