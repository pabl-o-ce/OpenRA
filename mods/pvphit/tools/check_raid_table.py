"""Private raid table: one of every Kiln combat unit destroys one Dynamo Hall and one Pressure Generator (not shipped;
nothing under rules/ or maps/ changes). Built for the Dynamo Hall playtest (GitHub #27 step T, 2026-12-29).

Wraps tools/check_duel_table.py unchanged, like tools/check_breach_table.py: same generated lab map, players, DUEL.SIEGE,
unit list and costs. Only the map's Lua is replaced by tools/raid_table_lab.lua. All 24 fights run at the same time.
Writes results.json and report.md. Runner: tools/check_aircraft_lab.py run().
"""
import argparse
import datetime
import json

import check_aircraft_lab as lab
import check_duel_table as dt
from check_aircraft_gameplay import utility_checks

MOD = lab.MOD
HALL, GENERATOR = 'fc.dynamo', 'fc.generator'
TARGETS = (HALL, GENERATOR)


def fixture_for(timeout, cost):
    base = dt.fixture_for(0, timeout, 1, cost)

    def fixture(path):
        base(path)
        units = ',\n'.join(f'  {{ id = "{u}", air = {str(u in dt.AIR).lower()}, '
                           f'siege = {str(u == "fc.siege").lower()} }}' for u in dt.UNITS)
        targets = ', '.join(f'"{t}"' for t in TARGETS)
        (path/'duel-table.lua').write_text(f'UNITS = {{\n{units}\n}}\nTARGETS = {{ {targets} }}\nTIMEOUT = {timeout}\n'
                                           + (MOD/'tools/raid_table_lab.lua').read_text())
    return fixture


def report(work, notes, timeout, cost):
    rows = {}
    for f in (n.split('|') for n in notes):
        if f[0] == 'RAID':
            hits, ticks, left, top, power = map(int, f[3:])
            if not hits or not ticks: raise RuntimeError(f'{f[1]} did not raid {f[2]}: {f}')
            seconds = ticks/25
            if left: seconds *= top/(top-left)
            rows[f[1], f[2]] = dict(unit=f[1], target=f[2], hits=hits, seconds=round(seconds, 1), estimated=left > 0,
                                    hp_left=left, max_hp=top, power=power)
    if len(rows) != len(dt.UNITS)*len(TARGETS): raise RuntimeError(f'only {len(rows)} results')
    (work/'results.json').write_text(json.dumps({'timeout_s': timeout, 'rows': list(rows.values())}, indent=2)+'\n')

    def time(r, times=1): return ('about ' if r['estimated'] else '') + f'{r["seconds"]*times:.0f} s'
    def rate(r): return f'{r["power"]*60/r["seconds"]:.0f}'
    lines = ['# Raid table: one unit against one generator building\n',
             'Time runs from the first to the last hit; nothing shoots back. "about" = still standing after '
             f'{timeout} game seconds, estimated from the damage done so far. Two generators = twice the time for one, '
             'without driving time.\n',
             '| unit | cost | Dynamo Hall (200 power) | one Pressure Generator (100) | two Generators (200) '
             '| power removed per minute: Hall | Generators |', '|---|---|---|---|---|---|---|']
    for u in dt.UNITS:
        h, g = rows[u, HALL], rows[u, GENERATOR]
        lines.append(f'| {dt.SHORT[u]} | {cost[u]} | {time(h)} | {time(g)} | {time(g, 2)} | {rate(h)} | {rate(g)} |')
    (work/'report.md').write_text('\n'.join(lines)+'\n')
    return work/'report.md'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':177')
    parser.add_argument('--seconds', type=int, default=400, help='wall-clock limit')
    parser.add_argument('--timeout', type=int, default=180, help='game seconds per fight')
    args = parser.parse_args()
    work = MOD/'.work'/('raid-table-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    utility_checks(work)
    cost = dt.costs()
    lab.run(work, 'raid-table-lab', fixture_for(args.timeout, cost), args.display, args.seconds,
            {'scope': 'Private raid table; live rules; DUEL.SIEGE braced; no rule changes', 'costs': cost})
    print(report(work, json.loads((work/'checks.json').read_text())['notes'], args.timeout, cost))


if __name__ == '__main__': main()
