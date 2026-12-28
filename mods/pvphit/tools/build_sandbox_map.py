"""Build the private "Kiln Sandbox" playtest map in the user map folder (not shipped, maps/ is untouched).

Copies maps/pressure-station-nine and changes it into a one-player sandbox:
- you spawn west (HQ only), 20000 cash, debug menu on by default (instant build, give cash, etc.);
- an "Enemy" Kiln base in the east with every building, three Flak Stacks, two Crucible Spires and a defending army;
  Baffle Walls shield the Spires and Flak Stacks, a Kiln Fender line with gaps runs in front of the army;
- optional attack waves (lobby dropdown "Enemy waves": off / light / heavy) that rotate through every
  Kiln combat unit (the Sagger arrives loaded and drops its Troopers near your base), first wave at 5 minutes, then every 3 minutes, growing each cycle;
- wave units that are stuck outside a walled-in base break the nearest wall segment.
Default target: ~/.config/openra-pvphit/maps/pvphit/{DEV_VERSION}/kiln-sandbox
"""
import argparse
import os
import re
from pathlib import Path
import shutil

MOD = Path(__file__).resolve().parents[1]
SRC = MOD/'maps/pressure-station-nine'
DEFAULT = Path(os.environ.get('XDG_CONFIG_HOME', Path.home()/'.config'))/'openra-pvphit/maps/pvphit/{DEV_VERSION}/kiln-sandbox'

ENEMY_BASE = [  # (actor, x, y) top-left cells; footprints checked by hand to not overlap
    ('fc.hq', 82, 46), ('fc.processor', 82, 41), ('fc.factory', 82, 51), ('fc.muster', 77, 51),
    ('fc.liftdeck', 87, 52), ('fc.refit', 87, 56), ('fc.lab', 82, 56),
    ('fc.generator', 87, 42), ('fc.generator', 87, 45), ('fc.generator', 87, 48), ('fc.generator', 90, 45),
    ('fc.generator', 90, 48),  # 5th generator so the base stays powered with the Spires (520 vs 490)
    ('fc.flak', 78, 44), ('fc.flak', 78, 48), ('fc.flak', 80, 58),
    ('fc.spire', 79, 46), ('fc.spire', 80, 55),  # Crucible Spire (#22 step G)
]
ENEMY_ARMY = [
    ('fc.tank', 74, 45), ('fc.tank', 74, 48), ('fc.tank', 74, 51),
    ('fc.lance', 76, 47), ('fc.lance', 76, 55),
    ('fc.flue', 76, 43), ('fc.flue', 76, 51),
    ('fc.sagger', 76, 41), ('fc.sagger', 76, 58),  # Sagger Troop Carrier (#25 step T)
    ('fc.cinder', 73, 54), ('fc.cinder', 73, 42),
    ('fc.siege', 79, 39), ('fc.siege', 79, 61),
    ('fc.trooper', 72, 46), ('fc.trooper', 72, 47), ('fc.trooper', 72, 48), ('fc.trooper', 72, 49),
    ('fc.trooper', 72, 50), ('fc.trooper', 72, 51),
    ('fc.breacher', 71, 44), ('fc.breacher', 71, 48), ('fc.breacher', 71, 52),
    ('fc.skimmer', 86, 60), ('fc.skimmer', 89, 61),
]

# Walls (#23 step T). The Spire's bolt and the Flak Stack's shells aren't stopped by a Baffle. The enemy can't crush
# its own Fenders, so the line leaves two gaps for the waves (y 46-47 and 53-54).
ENEMY_WALLS = [('fc.baffle', 77, y) for y in range(43, 50)] + [('fc.baffle', 78, y) for y in range(55, 60)] + \
              [('fc.fender', 69, y) for y in (*range(40, 46), *range(48, 53), *range(55, 59))]


def check_overlaps():
    """Stop if two enemy actors would share a cell (building sizes come from the rules files)."""
    size = {}
    for f in sorted((MOD/'rules').glob('*.yaml')):
        for name, body in re.findall(r'^(FC\.[\w.]+):\n((?:[\t#].*\n|\n)*)', f.read_text(), re.M):
            m = re.search(r'^\t\tDimensions: (\d+),(\d+)', body, re.M)
            if m: size[name.lower()] = (int(m[1]), int(m[2]))
    missing = {k for k, _, _ in ENEMY_BASE} - set(size)
    if missing: raise RuntimeError(f'no Dimensions found for {missing}')
    taken = {}
    for kind, x, y in ENEMY_BASE + ENEMY_WALLS + ENEMY_ARMY:
        w, h = size.get(kind, (1, 1))
        for cell in ((x+i, y+j) for i in range(w) for j in range(h)):
            if cell in taken: raise RuntimeError(f'{kind} and {taken[cell]} share cell {cell}')
            taken[cell] = kind


LUA = '''-- Kiln Sandbox waves. Lobby option "waves": off / light / heavy.
local WAVES = {
    { "fc.sagger", cargo = { "fc.trooper", "fc.trooper", "fc.trooper", "fc.trooper" } },
    { "fc.tank", "fc.tank", "fc.flue", "fc.trooper", "fc.trooper", "fc.trooper" },
    { "fc.cinder", "fc.cinder", "fc.breacher", "fc.breacher", "fc.breacher" },
    { "fc.lance", "fc.lance", "fc.tank", "fc.flue", "fc.scout" },
    { "fc.skimmer", "fc.skimmer", "fc.anvil" },
}
local ENTRY = { CPos.New(94, 44), CPos.New(94, 48), CPos.New(94, 52) }
local PLAYER_START = CPos.New(14, 48)
local BUILDINGS = { "fc.hq", "fc.generator", "fc.processor", "fc.factory", "fc.muster", "fc.liftdeck", "fc.refit",
    "fc.lab", "fc.flak", "fc.gatewatch", "fc.spire" }

-- A point 6 cells short of the human player's nearest building, on the line toward the transport.
local function dropPoint(from)
    local goal, best = PLAYER_START, nil
    for _, b in ipairs(Player.GetPlayer("Multi0").GetActorsByTypes(BUILDINGS)) do
        local d = (b.Location - from).Length
        if best == nil or d < best then goal, best = b.Location, d end
    end
    local d = from - goal
    local len = math.max(1, d.Length)
    return CPos.New(goal.X + math.floor(d.X * 6 / len + 0.5), goal.Y + math.floor(d.Y * 6 / len + 0.5))
end

-- Hunting ignores walls when it picks a target, so units can end up outside a walled-in base. If a unit hasn't moved
-- for 10 s and nothing of yours around it lost health in that time, it attacks the nearest wall segment and then hunts
-- on. Other units standing nearby join in on the same segment. A transport first unloads where it stands.
local breach
local function breakIn(unit)
    local human = Player.GetPlayer("Multi0")
    local lastCell, lastHealth, still, quiet, joined = nil, 0, 0, 0, nil
    local function watch()
        if unit.IsDead then return end
        local health, wall, best, breachNear = 0, nil, nil, false
        for _, a in ipairs(Map.ActorsInCircle(unit.CenterPosition, WDist.FromCells(10))) do
            if a.Owner == human and not a.IsDead and a.HasProperty("Health") then
                health = health + a.Health
                if a.Type == "fc.baffle" or a.Type == "fc.fender" then
                    local d = (a.Location - unit.Location).Length
                    if best == nil or d < best then wall, best = a, d end
                    if a == breach then breachNear = true end
                end
            end
        end
        still = unit.Location == lastCell and still + 1 or 0
        quiet = health >= lastHealth and quiet + 1 or 0
        lastCell, lastHealth = unit.Location, health
        if still >= 2 and wall and (quiet >= 2 or breachNear and joined ~= breach) then
            still, quiet = 0, 0
            unit.Stop()
            if unit.HasProperty("HasPassengers") and unit.HasPassengers then
                unit.UnloadPassengers()
            else
                if not breachNear then breach = wall end
                joined = breach
                unit.Attack(breach, true, true)
            end
            unit.Hunt()
        end
        Trigger.AfterDelay(DateTime.Seconds(5), watch)
    end
    watch()
end

-- Fill the transport, send it to the drop point, unload, then everyone attacks.
local function dropTroops(transport, kinds, owner)
    for _, kind in ipairs(kinds) do
        transport.LoadPassenger(Actor.Create(kind, false, { Owner = owner }))
    end
    Trigger.OnPassengerExited(transport, function(_, passenger)
        Trigger.AfterDelay(25, function() if not passenger.IsDead then passenger.Hunt(); breakIn(passenger) end end)
    end)
    transport.UnloadPassengers(dropPoint(transport.Location), 2)
    transport.Hunt()
end

WorldLoaded = function()
    local enemy = Player.GetPlayer("Enemy")
    local mode = Map.LobbyOption("waves")
    if mode == "off" then return end
    local scale = mode == "heavy" and 2 or 1
    local n = 0
    local function wave()
        n = n + 1
        local kinds = WAVES[(n - 1) % #WAVES + 1]
        local cycle = math.floor((n - 1) / #WAVES)
        local units, aboard = {}, 0
        for r = 1, scale + cycle do
            for i, kind in ipairs(kinds) do
                local cell = ENTRY[(i + r) % #ENTRY + 1]
                local init = { Owner = enemy, Location = cell, Facing = Angle.West }
                if kind == "fc.skimmer" or kind == "fc.anvil" then
                    init.CenterPosition = Map.CenterOfCell(cell) + WVec.New(0, 0, Actor.CruiseAltitude(kind))
                end
                local unit = Actor.Create(kind, true, init)
                units[#units + 1] = unit
                if kind == "fc.sagger" and kinds.cargo then
                    aboard = aboard + #kinds.cargo
                    dropTroops(unit, kinds.cargo, enemy)
                else
                    unit.Hunt()
                end
                if init.CenterPosition == nil then breakIn(unit) end
            end
        end
        Media.DisplayMessage("Enemy wave " .. n .. ": " .. (#units + aboard) .. " units incoming from the east.", "Sandbox")
        Trigger.AfterDelay(DateTime.Minutes(3), wave)
    end
    Trigger.AfterDelay(DateTime.Minutes(5), wave)
end
'''

FTL = '''dropdown-sandbox-waves =
    .label = Enemy waves
    .description = Timed enemy attack waves (first at 5 min, then every 3 min, growing).
sandbox-waves-off = Off
sandbox-waves-light = Light
sandbox-waves-heavy = Heavy
'''

RULES = '''
World:
	ScriptLobbyDropdown@WAVES:
		ID: waves
		Label: dropdown-sandbox-waves.label
		Description: dropdown-sandbox-waves.description
		Values:
			off: sandbox-waves-off
			light: sandbox-waves-light
			heavy: sandbox-waves-heavy
		Default: light
		DisplayOrder: 20
	LuaScript:
		Scripts: sandbox.lua
	MissionData:
		Briefing: Kiln balance sandbox. Debug menu is on (bottom-right menu > Debug): instant build, give cash, show map. The east base and its army defend behind Baffle Walls and a Kiln Fender line; waves (lobby option) rotate through every Kiln combat unit and break in if you wall yourself in.
Player:
	PlayerResources:
		SelectableCash: 5000, 10000, 20000, 50000
		DefaultCash: 20000
	DeveloperMode:
		CheckboxEnabled: True
'''


def build(dest):
    check_overlaps()
    if dest.exists(): shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for name in ('map.bin', 'map.png'):
        shutil.copy2(SRC/name, dest/name)
    text = (SRC/'map.yaml').read_text()
    text = text.replace('Furnace Covenant — Pressure Station Nine', 'Kiln Sandbox (private playtest)')
    multi1 = '''\tPlayerReference@Multi1:
\t\tName: Multi1
\t\tPlayable: True
\t\tAllowBots: false
\t\tLockFaction: True
\t\tFaction: kiln
'''
    assert multi1 in text, 'Pressure Station Nine players changed; update build_sandbox_map.py'
    text = text.replace(multi1, '''\tPlayerReference@Enemy:
\t\tName: Enemy
\t\tFaction: kiln
\t\tColor: 2050C8
\t\tEnemies: Multi0
''')
    text = text.replace('\t\tName: Multi0\n', '\t\tName: Multi0\n\t\tEnemies: Enemy\n', 1)
    east = '\tEastSpawn: mpspawn\n\t\tOwner: Neutral\n\t\tLocation: 83,48\n'
    assert east in text
    actors = ''.join(f'\tSandbox{i}: {kind}\n\t\tOwner: Enemy\n\t\tLocation: {x},{y}\n'
                     + ('\t\tFacing: 256\n' if (kind, x, y) in ENEMY_ARMY else '')
                     for i, (kind, x, y) in enumerate(ENEMY_BASE + ENEMY_ARMY + ENEMY_WALLS))
    text = text.replace(east, actors)
    text = text.replace('Rules: pvphit|rules/slice.yaml, pvphit|rules/environment.yaml',
                        'Rules: pvphit|rules/slice.yaml, pvphit|rules/environment.yaml, sandbox-rules.yaml')
    text = text.replace('FluentMessages: pvphit|fluent/slice.ftl', 'FluentMessages: pvphit|fluent/slice.ftl, sandbox.ftl')
    assert 'sandbox-rules.yaml' in text and 'sandbox.ftl' in text
    (dest/'map.yaml').write_text(text)
    (dest/'sandbox-rules.yaml').write_text(RULES.lstrip())
    (dest/'sandbox.lua').write_text(LUA)
    (dest/'sandbox.ftl').write_text(FTL)
    return dest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dest', type=Path, default=DEFAULT)
    print(build(parser.parse_args().dest))
