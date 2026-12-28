"""Private balance duel table for every Kiln combat unit (not shipped; nothing under rules/ or maps/ changes).

Generates a 128x128 lab map under .work (8 parallel arenas, game speed fastest) that loads the live
rules. Every unordered pair of combat units fights at ~BUDGET credits a side, then each unit type attacks
a lone FC.FACTORY. Costs are read from the rules files listed in mod.yaml. The only lab actor is
DUEL.SIEGE (FC.SIEGE braced from the start, because Lua cannot issue the deploy order).
--only UNIT runs just the fights with that unit; --base RESULTS takes every other result from an earlier
results.json (only sound if no value of those units changed since). The report names both sources.
Writes results.json and report.md next to the run. Runner: tools/check_aircraft_lab.py run().
"""
import argparse
import datetime
import json
from pathlib import Path
import re
import struct

import check_aircraft_lab as lab
from check_aircraft_gameplay import utility_checks

MOD = lab.MOD
UNITS = ['fc.trooper', 'fc.breacher', 'fc.scout', 'fc.tank', 'fc.cinder', 'fc.lance', 'fc.siege', 'fc.flue',
         'fc.sagger', 'fc.skimmer', 'fc.anvil', 'fc.barge']
AIR = {'fc.skimmer', 'fc.anvil', 'fc.barge'}
SHORT = {u: u.split('.')[1].capitalize() for u in UNITS}
SIZE = 128


def rules_text():
    listed = [l.strip().split('|', 1)[1] for l in (MOD/'mod.yaml').read_text().splitlines()
              if l.strip().startswith('pvphit|rules/')]
    return [(MOD/f).read_text() for f in listed if (MOD/f).is_file()]


def costs():
    found = {}
    for text in rules_text():   # later files override earlier ones, like the engine merge
        for unit in UNITS:
            m = re.search(r'^' + re.escape(unit.upper()) + r':\n((?:[\t#].*\n|\n)*?)(?=^\S|\Z)', text, re.M)
            if m:
                c = re.search(r'^\t\tCost: (\d+)', m.group(1), re.M)
                if c: found[unit] = int(c.group(1))
    missing = [u for u in UNITS if u not in found]
    if missing: raise RuntimeError(f'no Cost found for {missing}')
    return found


def add_partial_arguments(parser):
    parser.add_argument('--only', choices=UNITS, help='run only the fights with this unit')
    parser.add_argument('--base', type=lambda p: Path(p).resolve(), help='earlier results.json for all other fights')


def merge(new, base, key, only, name, budget, timeout):
    """Rows of `base` without `only`, unchanged, plus the new rows."""
    if not base: return new[name]
    old = json.loads(base.read_text())
    if (old['budget'], old['timeout_s']) != (budget, timeout):
        raise RuntimeError(f'{base} used another budget or timeout')
    kept = [r for r in old[name] if only not in key(r)]
    if any(only not in key(r) for r in new[name]): raise RuntimeError(f'{name}: a fight without {only} was run')
    return kept + new[name]


def source_line(only, base):
    if not only: return []
    rest = f'every other result is copied from {base.parent.name}' if base else 'no other fight was run'
    return [f'Partial run: only the fights with {SHORT[only]} are new; {rest}.\n']


def lua_only(only):
    return f'ONLY = "{only}"\n' if only else ''


def fixture_for(budget, timeout, slots, cost, only=None):
    def fixture(path):
        path.mkdir(parents=True, exist_ok=False)
        count = SIZE*SIZE
        tiles = b''.join(struct.pack('<HB', 60004 if 3 <= x <= SIZE-4 and 2 <= y <= SIZE-4 else 60000, 0)
                         for x in range(SIZE) for y in range(SIZE))
        (path/'map.bin').write_bytes(struct.pack('<BHHIII', 2, SIZE, SIZE, 17, 0, 17+count*3)+tiles+bytes(count*2))
        header = (MOD/'maps/foundry-visual-yard/map.yaml').read_text().split('Actors:')[0]
        header = header.replace('Industrial Visual Yard', 'Duel Table Laboratory') \
                       .replace('48,48', f'{SIZE},{SIZE}').replace('1,1,46,46', f'1,1,{SIZE-2},{SIZE-2}')
        blue = '\tPlayerReference@Blue:\n\t\tName: Blue\n\t\tNonCombatant: True\n'
        assert blue in header
        header = header.replace(blue, '\tPlayerReference@Blue:\n\t\tName: Blue\n\t\tEnemies: Tester\n') \
                       .replace('\t\tName: Tester\n', '\t\tName: Tester\n\t\tEnemies: Blue\n')
        rules = '''Rules: pvphit|rules/slice.yaml
\tDUEL.SIEGE:
\t\tInherits: FC.SIEGE
\t\t-Buildable:
\t\t-GrantConditionOnDeploy:
\t\tGrantCondition@BRACED:
\t\t\tCondition: braced
\t\tMapEditorData:
\t\t\tCategories: System
\tWorld:
\t\t-SpawnStartingUnits:
\t\t-MapStartingLocations:
\t\tMapOptions:
\t\t\tGameSpeed: fastest
\t\tLuaScript:
\t\t\tScripts: duel-table.lua
\t\tMissionData:
\t\t\tBriefing: Balance duel table. Do not issue orders.
\tPlayer:
\t\t-ConquestVictoryConditions:
\t\tShroud:
\t\t\tFogCheckboxEnabled: false
\t\t\tExploredMapCheckboxEnabled: true
\t\t\tFogCheckboxLocked: true
\t\t\tExploredMapCheckboxLocked: true
FluentMessages: pvphit|fluent/slice.ftl
'''
        (path/'map.yaml').write_text(header + 'Actors:\n' + rules)
        units = ',\n'.join(f'  {{ id = "{u}", cost = {cost[u]}, air = {str(u in AIR).lower()}, '
                           f'siege = {str(u == "fc.siege").lower()} }}' for u in UNITS)
        prefix = f'UNITS = {{\n{units}\n}}\nBUDGET = {budget}\nTIMEOUT = {timeout}\nSLOTS = {slots}\n' + lua_only(only)
        (path/'duel-table.lua').write_text(prefix + (MOD/'tools/duel_table_lab.lua').read_text())
    return fixture


def report(work, notes, budget, timeout, only=None, base=None):
    duels, buildings = [], []
    for n in notes:
        f = n.split('|')
        if f[0] == 'DUEL':
            a, b = f[1], f[2]
            na, nb, va, vb, la, lb, ticks, winner, timed, foreign = f[3:13]
            duels.append(dict(a=a, b=b, na=int(na), nb=int(nb), value_a=int(va), value_b=int(vb), lost_a=int(la),
                              lost_b=int(lb), seconds=round(int(ticks)/25, 1), winner=winner, timeout=timed == '1',
                              foreign_hits=int(foreign)))
        elif f[0] == 'BUILDING':
            buildings.append(dict(unit=f[1], n=int(f[3]), value=int(f[4]), killed=f[5] == '1', hp_left=int(f[6]),
                                  seconds=round(int(f[7])/25, 1), foreign_hits=int(f[8])))
    new = {'duels': duels, 'buildings': buildings}
    duels = merge(new, base, lambda r: (r['a'], r['b']), only, 'duels', budget, timeout)
    buildings = merge(new, base, lambda r: (r['unit'],), only, 'buildings', budget, timeout)
    (work/'results.json').write_text(json.dumps({'budget': budget, 'timeout_s': timeout, 'duels': duels,
                                                 'buildings': buildings}, indent=2)+'\n')

    def cell(row, col):
        for d in duels:
            if (d['a'], d['b']) in ((row, col), (col, row)):
                me = 'a' if d['a'] == row else 'b'; them = 'b' if me == 'a' else 'a'
                mine, theirs = d['lost_'+me], d['lost_'+them]
                ratio = '∞' if mine == 0 and theirs else ('0' if theirs == 0 else f'{theirs/mine:.1f}' if mine else '–')
                tag = 'W' if d['winner'] == row else 'L' if d['winner'] == col else 'D'
                return f'{tag} {ratio}x {d["seconds"]:.0f}s' + (' ⏱' if d['timeout'] else '') + \
                    (' ⚠' if d['foreign_hits'] else '')
        return '—'
    lines = [f'# Kiln duel table — budget ~{budget} credits a side, timeout {timeout} game s\n',
             'Cell = result for the **row** unit: W/L/D, then value-trade ratio (enemy value destroyed ÷ own value '
             'lost; >1 is a good trade), then fight length. ⏱ = hit the timeout. Siege rows are braced Sieges '
             'defending their spot. ⚠ = a unit from another fight dealt damage (cell not trustworthy).\n',
             *source_line(only, base),
             '| row vs col | ' + ' | '.join(SHORT[u] for u in UNITS) + ' |',
             '|---|' + '---|'*len(UNITS)]
    for r in UNITS:
        lines.append(f'| **{SHORT[r]}** | ' + ' | '.join('·' if r == c else cell(r, c) for c in UNITS) + ' |')
    lines += ['', '## Group counts per fight', '',
              ', '.join(f'{SHORT[u]} ×{max(1, int(budget/c + 0.5))}' for u, c in costs().items()), '',
              '## vs a lone Vehicle Factory', '', '| unit | count | value | result | seconds |', '|---|---|---|---|---|']
    for b in buildings:
        lines.append(f'| {SHORT[b["unit"]]} | {b["n"]} | {b["value"]} | '
                     f'{"destroyed" if b["killed"] else "survived, HP " + str(b["hp_left"])} | {b["seconds"]} |'
                     + (' ⚠' if b['foreign_hits'] else ''))
    lines += ['', '## Overall trade score (mean log2 trade ratio across all duels; >0 = wins trades)', '']
    import math
    score = {}
    for u in UNITS:
        vals = []
        for d in duels:
            if u in (d['a'], d['b']):
                me = 'a' if d['a'] == u else 'b'; them = 'b' if me == 'a' else 'a'
                vals.append(math.log2((d['lost_'+them] + 50) / (d['lost_'+me] + 50)))
        score[u] = sum(vals)/len(vals) if vals else 0
    for u, s in sorted(score.items(), key=lambda kv: -kv[1]):
        lines.append(f'- {SHORT[u]}: {s:+.2f}')
    (work/'report.md').write_text('\n'.join(lines)+'\n')
    return work/'report.md'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':147')
    parser.add_argument('--seconds', type=int, default=2400, help='wall-clock limit')
    parser.add_argument('--budget', type=int, default=5000)
    parser.add_argument('--timeout', type=int, default=150, help='game seconds per fight')
    parser.add_argument('--slots', type=int, default=8)
    add_partial_arguments(parser)
    args = parser.parse_args()
    if args.base and not args.only: parser.error('--base needs --only')
    work = MOD/'.work'/('duel-table-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    utility_checks(work)
    cost = costs()
    lab.run(work, 'duel-table-lab', fixture_for(args.budget, args.timeout, args.slots, cost, args.only), args.display,
            args.seconds, {'scope': 'Private balance duel table; live rules; DUEL.SIEGE braced; no rule changes',
                           'costs': cost, 'only': args.only, 'base': str(args.base) if args.base else None})
    notes = json.loads((work/'checks.json').read_text())['notes']
    print(report(work, notes, args.budget, args.timeout, args.only, args.base))


if __name__ == '__main__': main()
