"""Private breach table: one of every Kiln combat unit attacks one Baffle Wall or Kiln Fender segment (not shipped;
nothing under rules/ or maps/ changes). Built for the walls playtest (GitHub #23 step T, 2026-12-28).

Wraps tools/check_duel_table.py unchanged: same generated lab map, players, DUEL.SIEGE, unit list and costs. Only the
map's Lua is replaced by tools/breach_table_lab.lua. All fights run at the same time. Writes results.json and report.md.
Runner: tools/check_aircraft_lab.py run().
"""
import argparse
import datetime
import json

import check_aircraft_lab as lab
import check_duel_table as dt
from check_aircraft_gameplay import utility_checks

MOD = lab.MOD
WALLS = {'fc.baffle': 'Baffle Wall', 'fc.fender': 'Kiln Fender'}


def fixture_for(timeout, cost):
    base = dt.fixture_for(0, timeout, 1, cost)

    def fixture(path):
        base(path)
        units = ',\n'.join(f'  {{ id = "{u}", air = {str(u in dt.AIR).lower()}, '
                           f'siege = {str(u == "fc.siege").lower()} }}' for u in dt.UNITS)
        (path/'duel-table.lua').write_text(f'UNITS = {{\n{units}\n}}\nTIMEOUT = {timeout}\n'
                                           + (MOD/'tools/breach_table_lab.lua').read_text())
    return fixture


def report(work, notes, timeout, cost):
    rows = {}
    for f in (n.split('|') for n in notes):
        if f[0] == 'BREACH':
            hits, ticks, left, top = map(int, f[3:])
            rows[f[1], f[2]] = dict(unit=f[1], wall=f[2], hits=hits, seconds=ticks/25, hp_left=left, max_hp=top)
    if len(rows) != len(dt.UNITS)*len(WALLS): raise RuntimeError(f'only {len(rows)} results')
    (work/'results.json').write_text(json.dumps({'timeout_s': timeout, 'rows': list(rows.values())}, indent=2)+'\n')

    def cell(r):
        if not r['hits']: return "can't hurt it"
        if not r['hp_left']: return f'{r["hits"]} hits, {r["seconds"]:.0f} s'
        return f'about {r["seconds"]*r["max_hp"]/(r["max_hp"]-r["hp_left"]):.0f} s (estimated, {r["hp_left"]} HP left)'
    lines = ['# Breach table: one unit against one wall segment\n',
             f'Time runs from the first to the last hit. Fights longer than {timeout} game seconds are estimated from the '
             'damage done so far.\n',
             '| unit | cost | ' + ' | '.join(WALLS.values()) + ' |', '|---|---|---|---|']
    lines += [f'| {dt.SHORT[u]} | {cost[u]} | ' + ' | '.join(cell(rows[u, w]) for w in WALLS) + ' |' for u in dt.UNITS]
    (work/'report.md').write_text('\n'.join(lines)+'\n')
    return work/'report.md'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':176')
    parser.add_argument('--seconds', type=int, default=300, help='wall-clock limit')
    parser.add_argument('--timeout', type=int, default=120, help='game seconds per fight')
    args = parser.parse_args()
    work = MOD/'.work'/('breach-table-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    utility_checks(work)
    cost = dt.costs()
    lab.run(work, 'breach-table-lab', fixture_for(args.timeout, cost), args.display, args.seconds,
            {'scope': 'Private breach table; live rules; DUEL.SIEGE braced; no rule changes', 'costs': cost})
    print(report(work, json.loads((work/'checks.json').read_text())['notes'], args.timeout, cost))


if __name__ == '__main__': main()
