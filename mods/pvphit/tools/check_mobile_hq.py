"""Private lab for the mobile HQ (FC.HQ <-> FC.MHQ) and the 2026-12-15 building armour change.

Live rules; the generated map under .work only places a Tester base (HQ, power, Processor, Factory,
Refit) and nothing else. Checks: tank-shell damage on Wood buildings vs Concrete defences, HQ packs up,
drives, sets up again, Factory builds FC.MHQ for 2000. Refit repair speed is covered by
check_aircraft_gameplay.py. Runner: tools/check_aircraft_lab.py run().
"""
import argparse
import datetime
import struct

import check_aircraft_lab as lab
from check_aircraft_gameplay import utility_checks

MOD = lab.MOD


def fixture(path):
    path.mkdir(parents=True, exist_ok=False)
    size = 64; count = size*size
    tiles = b''.join(struct.pack('<HB', 60004 if 3 <= x <= 60 and 2 <= y <= 60 else 60000, 0)
                     for x in range(size) for y in range(size))
    (path/'map.bin').write_bytes(struct.pack('<BHHIII', 2, size, size, 17, 0, 17+count*3)+tiles+bytes(count*2))
    header = (MOD/'maps/foundry-visual-yard/map.yaml').read_text().split('Actors:')[0]
    header = header.replace('Industrial Visual Yard', 'Mobile HQ Laboratory').replace('48,48', '64,64') \
                   .replace('1,1,46,46', '1,1,62,62')
    blue = '\tPlayerReference@Blue:\n\t\tName: Blue\n\t\tNonCombatant: True\n'
    assert blue in header
    header = header.replace(blue, '\tPlayerReference@Blue:\n\t\tName: Blue\n\t\tEnemies: Tester\n') \
                   .replace('\t\tName: Tester\n', '\t\tName: Tester\n\t\tEnemies: Blue\n')
    actors = []
    for name, kind, x, y in (('HQ', 'fc.hq', 10, 10), ('Gen1', 'fc.generator', 15, 8), ('Gen2', 'fc.generator', 15, 11),
                             ('Gen3', 'fc.generator', 15, 14), ('Processor', 'fc.processor', 5, 10),
                             ('Factory', 'fc.factory', 10, 16), ('Refit', 'fc.refit', 20, 30)):
        actors.append(f'\t{name}: {kind}\n\t\tOwner: Tester\n\t\tLocation: {x},{y}\n')
    rules = '''Rules: pvphit|rules/slice.yaml
\tWorld:
\t\t-SpawnStartingUnits:
\t\t-MapStartingLocations:
\t\tLuaScript:
\t\t\tScripts: mobile-hq.lua
\t\tMissionData:
\t\t\tBriefing: Mobile HQ and building armour checks. Do not issue orders.
\tPlayer:
\t\t-ConquestVictoryConditions:
\t\tShroud:
\t\t\tFogCheckboxEnabled: false
\t\t\tExploredMapCheckboxEnabled: true
\t\t\tFogCheckboxLocked: true
\t\t\tExploredMapCheckboxLocked: true
FluentMessages: pvphit|fluent/slice.ftl
'''
    (path/'map.yaml').write_text(header + 'Actors:\n' + ''.join(actors) + rules)
    (path/'mobile-hq.lua').write_text((MOD/'tools/mobile_hq_lab.lua').read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':151')
    parser.add_argument('--seconds', type=int, default=240)
    args = parser.parse_args()
    work = MOD/'.work'/('mobile-hq-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    utility_checks(work)
    lab.run(work, 'mobile-hq-lab', fixture, args.display, args.seconds,
            {'scope': 'Private Linux Xvfb lab; live rules; owner decisions 2026-12-15 (mobile HQ, Wood armour)'})
    print(work/'checks.json')


if __name__ == '__main__': main()
