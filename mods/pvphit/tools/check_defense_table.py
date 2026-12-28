"""Private defense table: every Kiln combat unit attacks a powered Kiln defense (not shipped; nothing under
rules/ or maps/ changes). Built for the Crucible Spire playtest (GitHub #22 step T, 2026-12-24).

Wraps tools/check_duel_table.py unchanged: same generated 128x128 lab map, players, DUEL.SIEGE, fastest game
speed and unit list/costs. Only the map's Lua is replaced by tools/defense_table_lab.lua. For each defense
(FC.SPIRE, with FC.GATEWATCH and FC.FLAK as references) and each unit type, ~BUDGET credits of that unit
attack one defense that has its own generator. Writes results.json and report.md next to the run.
--only and --base work as in check_duel_table.py. --defense runs one defense only; --shield puts 5 Baffle Walls (one
200-credit placement) between the attackers and the defense (GitHub #23 step T).
Runner: tools/check_aircraft_lab.py run().
"""
import argparse
import datetime
import json
import re

import check_aircraft_lab as lab
import check_duel_table as dt
from check_aircraft_gameplay import utility_checks

MOD = lab.MOD
DEFENSES = ['fc.spire', 'fc.gatewatch', 'fc.flak']
DEF_SHORT = {'fc.spire': 'Spire', 'fc.gatewatch': 'Gatewatch', 'fc.flak': 'Flak'}


def defense_costs():
    found = {}
    for text in dt.rules_text():   # later files override earlier ones, like the engine merge
        for d in DEFENSES:
            m = re.search(r'^' + re.escape(d.upper()) + r':\n((?:[\t#].*\n|\n)*?)(?=^\S|\Z)', text, re.M)
            if m:
                c = re.search(r'^\t\tCost: (\d+)', m.group(1), re.M)
                if c: found[d] = int(c.group(1))
    missing = [d for d in DEFENSES if d not in found]
    if missing: raise RuntimeError(f'no Cost found for {missing}')
    return found


SHIELD_COST = 200   # one Baffle placement fills the whole line


def fixture_for(budget, timeout, slots, cost, dcost, only=None, shield=False):
    base = dt.fixture_for(budget, timeout, slots, cost)

    def fixture(path):
        base(path)
        units = ',\n'.join(f'  {{ id = "{u}", cost = {cost[u]}, air = {str(u in dt.AIR).lower()}, '
                           f'siege = {str(u == "fc.siege").lower()} }}' for u in dt.UNITS)
        defs = ',\n'.join(f'  {{ id = "{d}", cost = {dcost[d]} }}' for d in DEFENSES)
        prefix = (f'UNITS = {{\n{units}\n}}\nDEFENSES = {{\n{defs}\n}}\n'
                  f'BUDGET = {budget}\nTIMEOUT = {timeout}\nSLOTS = {slots}\n' + dt.lua_only(only)
                  + ('SHIELD = true\n' if shield else ''))
        (path/'duel-table.lua').write_text(prefix + (MOD/'tools/defense_table_lab.lua').read_text())
    return fixture


def report(work, notes, budget, timeout, dcost, only=None, base=None, shield=False):
    rows = []
    for n in notes:
        f = n.split('|')
        if f[0] != 'DEFENSE': continue
        d, u, cnt, value, killed, hp, lost, ticks, foreign = f[1:10]
        rows.append(dict(defense=d, unit=u, n=int(cnt), value=int(value), killed=killed == '1', hp_left=int(hp),
                         attacker_lost=int(lost), seconds=round(int(ticks)/25, 1),
                         timeout=int(ticks) >= timeout*25, foreign_hits=int(foreign),
                         **({'walls_lost': int(f[10])} if shield else {})))
    rows = dt.merge({'rows': rows}, base, lambda r: (r['unit'],), only, 'rows', budget, timeout)
    (work/'results.json').write_text(json.dumps({'budget': budget, 'timeout_s': timeout, 'defense_costs': dcost,
                                                 'rows': rows}, indent=2)+'\n')
    lines = [f'# Kiln defense table: ~{budget} credits of each unit attack one powered defense '
             f'(timeout {timeout} game s)\n',
             'Each defense has its own generator. "Trade" = attacker value destroyed by the defense ÷ the '
             'defense\'s cost if it died (higher is better for the defense; ∞ = it survived having killed '
             'something). ⏱ = timeout, ⚠ = damage from another arena (row not trustworthy).\n',
             *(['**Shielded:** 5 Baffle Walls stand between the attackers and the defense. "Trade" includes their 200 '
                'credits.\n'] if shield else []),
             *dt.source_line(only, base)]
    for d in DEFENSES:
        lines += [f'## {DEF_SHORT[d]} ({dcost[d]})', '',
                  '| attacker | count | value | defense | attacker value lost | trade | seconds |' + (' walls lost |' if shield else ''),
                  '|---|---|---|---|---|---|---|' + ('---|' if shield else '')]
        for r in (r for r in rows if r['defense'] == d):
            res = 'destroyed' if r['killed'] else f'survived, HP {r["hp_left"]}'
            trade = (f'{r["attacker_lost"]/(dcost[d] + (SHIELD_COST if shield else 0)):.2f}' if r['killed']
                     else ('∞' if r['attacker_lost'] else '–'))
            lines.append(f'| {dt.SHORT[r["unit"]]} | {r["n"]} | {r["value"]} | {res} | {r["attacker_lost"]} | '
                         f'{trade} | {r["seconds"]}' + (' ⏱' if r['timeout'] else '') +
                         (' ⚠' if r['foreign_hits'] else '') + ' |'
                         + (f' {r["walls_lost"]} |' if shield else ''))
        lines.append('')
    if {'fc.spire', 'fc.gatewatch'} <= set(DEFENSES): lines += ['## Spire vs Gatewatch per attacker', '']
    by = {(r['defense'], r['unit']): r for r in rows}
    for u in dt.UNITS:
        s, g = by.get(('fc.spire', u)), by.get(('fc.gatewatch', u))
        if not (s and g): continue
        def say(r):
            return ('holds' if not r['killed'] else f'falls in {r["seconds"]} s') + f', kills {r["attacker_lost"]}'
        lines.append(f'- {dt.SHORT[u]}: Spire {say(s)}; Gatewatch {say(g)}')
    (work/'report.md').write_text('\n'.join(lines)+'\n')
    return work/'report.md'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':149')
    parser.add_argument('--seconds', type=int, default=2400, help='wall-clock limit')
    parser.add_argument('--budget', type=int, default=2400)
    parser.add_argument('--timeout', type=int, default=150, help='game seconds per assault')
    parser.add_argument('--slots', type=int, default=8)
    dt.add_partial_arguments(parser)
    parser.add_argument('--defense', choices=DEFENSES, help='run only this defense')
    parser.add_argument('--shield', action='store_true', help='5 Baffle Walls in front of the defense')
    args = parser.parse_args()
    if args.base and (args.defense or args.shield): parser.error('--base needs a run of every defense without --shield')
    if args.defense: DEFENSES[:] = [args.defense]
    if args.base and not args.only: parser.error('--base needs --only')
    work = MOD/'.work'/('defense-table-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    utility_checks(work)
    cost, dcost = dt.costs(), defense_costs()
    lab.run(work, 'defense-table-lab', fixture_for(args.budget, args.timeout, args.slots, cost, dcost, args.only,
                                                         args.shield),
            args.display, args.seconds,
            {'scope': 'Private defense table; live rules; DUEL.SIEGE braced; no rule changes',
             'costs': cost, 'defense_costs': dcost, 'only': args.only, 'shield': args.shield,
             'base': str(args.base) if args.base else None})
    notes = json.loads((work/'checks.json').read_text())['notes']
    print(report(work, notes, args.budget, args.timeout, dcost, args.only, args.base, args.shield))


if __name__ == '__main__': main()
