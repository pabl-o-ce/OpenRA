-- Private generated laboratory for the packed Skimmer and Anvil sprites (offline lab only).
-- Lab actors use the proposed offsets from art/aircraft-runtime/*/export-manifest.json and
-- placeholder weapons; nothing here is a gameplay value.
local p, blue
local failed = false
local spawned = {}

local function check(ok, message)
    if failed then return end
    if not ok then failed = true; FatalError("AIRLAB FAILED: " .. message); return end
    print("AIRLAB PASSED: " .. message)
end
local function later(seconds, action)
    Trigger.AfterDelay(DateTime.Seconds(seconds), function() if not failed then action() end end)
end
local function capture(name) print("AIRLAB CAPTURE: " .. name) end
local function clear()
    for _, a in ipairs(spawned) do if not a.IsDead then a.Stop(); a.Destroy() end end
    spawned = {}
end
local function create(kind, cell, facing, airborne, owner)
    local init = { Owner = owner or p, Location = cell, Facing = facing }
    if airborne then
        init.CenterPosition = Map.CenterOfCell(cell) + WVec.New(0, 0, Actor.CruiseAltitude(kind))
    end
    local a = Actor.Create(kind, true, init)
    spawned[#spawned + 1] = a
    return a
end

-- 32 engine facings (i*32), 8 columns x 4 rows, `step` cells apart, starting at (x0, y0).
local function grid(kind, x0, y0, step, airborne)
    local units = {}
    for i = 0, 31 do
        local cell = CPos.New(x0 + (i % 8) * step, y0 + math.floor(i / 8) * step)
        units[#units + 1] = create(kind, cell, Angle.New(i * 32), airborne)
    end
    return units
end

local function facingsCheck(kind, units, airborne)
    local ok = true
    for i, a in ipairs(units) do
        if a.Facing.Angle ~= (i - 1) * 32 or (a.CenterPosition.Z > 0) ~= airborne then ok = false end
    end
    check(ok, kind .. (airborne and " airborne" or " landed") .. " grid holds 32 facings and altitude")
end

-- Eight hovering attackers, one per 45 degrees, each 2 cells from a dummy target.
local DIRS = { { 0, -1 }, { -1, -1 }, { -1, 0 }, { -1, 1 }, { 0, 1 }, { 1, 1 }, { 1, 0 }, { 1, -1 } }
local function firing(kind, nextStep)
    clear()
    local hits = {}
    for j, d in ipairs(DIRS) do
        local origin = CPos.New(6 + ((j - 1) % 4) * 9, 10 + math.floor((j - 1) / 4) * 10)
        local target = create("airlab.target", CPos.New(origin.X + 2 * d[1], origin.Y + 2 * d[2]), Angle.North, false, blue)
        local unit = create(kind, origin, Angle.New((j - 1) * 128), true)
        Trigger.OnDamaged(target, function(_, attacker, amount)
            if attacker == unit and amount > 0 then hits[j] = (hits[j] or 0) + 1 end
        end)
        Trigger.AfterDelay(1, function() if not failed then unit.Attack(target, false, true) end end)
    end
    Camera.Position = Map.CenterOfCell(CPos.New(20, 15))
    for k = 0, 5 do later(3 + k * 0.4, function() capture(kind .. "-firing-" .. k) end) end
    later(9, function()
        local all, text = true, ""
        for j = 1, 8 do all = all and (hits[j] or 0) > 0; text = text .. " " .. (hits[j] or 0) end
        check(all, kind .. " hits from each of the eight directions (per direction:" .. text .. ")")
        nextStep()
    end)
end

WorldLoaded = function()
    p = Player.GetPlayer("Tester")
    blue = Player.GetPlayer("Blue")
    -- Page 1: Skimmer, 4 cells apart, airborne rows above landed rows.
    local air = grid("airlab.skimmer", 4, 6, 4, true)
    local ground = grid("airlab.skimmer", 4, 24, 4, false)
    Camera.Position = Map.CenterOfCell(CPos.New(20, 21))
    later(3, function()
        facingsCheck("airlab.skimmer", air, true)
        facingsCheck("airlab.skimmer", ground, false)
        capture("skimmer-facings")
    end)
    later(7, function()
        clear()
        -- Pages 2 and 3: Anvil, 5 cells apart.
        air = grid("airlab.anvil", 3, 6, 5, true)
        Camera.Position = Map.CenterOfCell(CPos.New(24, 15))
        later(3, function()
            facingsCheck("airlab.anvil", air, true)
            capture("anvil-airborne")
        end)
        later(7, function()
            clear()
            ground = grid("airlab.anvil", 3, 6, 5, false)
            later(3, function()
                facingsCheck("airlab.anvil", ground, false)
                capture("anvil-landed")
            end)
            later(7, function()
                firing("airlab.skimmer", function()
                    firing("airlab.anvil", function()
                        clear()
                        print("AIRLAB PASSED: suite complete")
                    end)
                end)
            end)
        end)
    end)
end
