"""Private gameplay lab for FC.SKIMMER, FC.ANVIL and FC.BARGE (production, cost, damage, range, flak,
husks, Barge cargo, Refit repair, Lab gate).

Uses the live rules (rules/fc-aircraft.yaml, weapons/fc-aircraft.yaml, listed in mod.yaml with
the owner's approval 2026-12-03) and only adds target dummies in the generated map, under
.work. Expected numbers are the owner-accepted table in
docs/army-expansion/aircraft-values-proposal.md. It saves --check-yaml / --check-missing-sprites
output first. Runner: tools/check_aircraft_lab.py run().
"""
import argparse
import datetime
import os
from pathlib import Path
import struct
import subprocess

import check_aircraft_lab as lab

MOD, ROOT = lab.MOD, lab.ROOT


def fixture(path):
    path.mkdir(parents=True, exist_ok=False)
    size = 64; count = size*size
    tiles = b''.join(struct.pack('<HB', 60004 if 3 <= x <= 60 and 2 <= y <= 60 else 60000, 0)
                     for x in range(size) for y in range(size))
    (path/'map.bin').write_bytes(struct.pack('<BHHIII', 2, size, size, 17, 0, 17+count*3)+tiles+bytes(count*2))
    header = (MOD/'maps/foundry-visual-yard/map.yaml').read_text().split('Actors:')[0]
    header = header.replace('Industrial Visual Yard', 'Aircraft Gameplay Laboratory').replace('48,48', '64,64') \
                   .replace('1,1,46,46', '1,1,62,62')
    # Blue is a neutral non-combatant in the source header; the flak test needs it hostile.
    blue = '\tPlayerReference@Blue:\n\t\tName: Blue\n\t\tNonCombatant: True\n'
    assert blue in header
    header = header.replace(blue, '\tPlayerReference@Blue:\n\t\tName: Blue\n\t\tEnemies: Tester\n') \
                   .replace('\t\tName: Tester\n', '\t\tName: Tester\n\t\tEnemies: Blue\n')
    actors = []

    def add(name, kind, x, y, owner='Tester'):
        actors.append(f'\t{name}: {kind}\n\t\tOwner: {owner}\n\t\tLocation: {x},{y}\n')
    add('HQ', 'fc.hq', 4, 14)
    add('Generator', 'fc.generator', 8, 14)
    add('Generator2', 'fc.generator', 8, 10)
    add('Factory', 'fc.factory', 4, 19)
    add('LiftDeck', 'fc.liftdeck', 14, 16)
    add('BlueGenerator', 'fc.generator', 56, 46, 'Blue')
    add('Flak', 'fc.flak', 52, 40, 'Blue')
    rules = '''Rules: pvphit|rules/slice.yaml
\tAIRLAB.TARGET-LIGHT:
\t\tInherits: FC.SCOUT
\t\t-Buildable:
\t\tHealth:
\t\t\tHP: 1000000
\t\tAutoTarget:
\t\t\tInitialStance: HoldFire
\t\tMapEditorData:
\t\t\tCategories: System
\tAIRLAB.TARGET-HEAVY:
\t\tInherits: AIRLAB.TARGET-LIGHT
\t\tArmor:
\t\t\tType: Heavy
\tWorld:
\t\t-SpawnStartingUnits:
\t\t-MapStartingLocations:
\t\tLuaScript:
\t\t\tScripts: aircraft-gameplay.lua
\t\tMissionData:
\t\t\tBriefing: Aircraft production, damage, range, flak and husk checks. Do not issue orders.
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
    flag = 'SUPPORT = ' + ('true' if support_buildings() else 'false') + '\n'
    (path/'aircraft-gameplay.lua').write_text(flag + (MOD/'tools/aircraft_gameplay_lab.lua').read_text())


def support_buildings():
    """True when a rules file listed in mod.yaml defines both FC.REFIT and FC.LAB."""
    listed = [l.strip().split('|', 1)[1] for l in (MOD/'mod.yaml').read_text().splitlines()
              if l.strip().startswith('pvphit|rules/')]
    text = ''.join((MOD/f).read_text() for f in listed if (MOD/f).is_file())
    return '\nFC.REFIT:' in '\n' + text and '\nFC.LAB:' in '\n' + text


def utility_checks(work):
    env = dict(os.environ, ENGINE_DIR=str(ROOT), XDG_CONFIG_HOME=str(MOD/'.work/config'))
    for name, flag in (('yaml', '--check-yaml'), ('sprites', '--check-missing-sprites')):
        result = subprocess.run([str(MOD/'.work/dotnet/dotnet'), str(ROOT/'bin/OpenRA.Utility.dll'), 'pvphit', flag],
                                cwd=ROOT, env=env, capture_output=True, text=True)
        (work/f'{name}.log').write_text(result.stdout+result.stderr)
        if result.returncode != 0:
            raise RuntimeError(f'{flag} failed; see {work/(name+".log")}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':143')
    parser.add_argument('--seconds', type=int, default=300)
    args = parser.parse_args()
    work = MOD/'.work'/('aircraft-gameplay-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    utility_checks(work)
    support = support_buildings()
    anvil = (MOD/'rules/fc-aircraft.yaml').read_text().split('FC.ANVIL:', 1)[1].split('\n\n', 1)[0]
    if support and '\t\tPrerequisites: ~fc.aircraft, fc.lab\n' not in anvil:
        raise RuntimeError('FC.LAB exists: FC.ANVIL must require ~fc.aircraft and fc.lab')
    lab.run(work, 'aircraft-gameplay-lab', fixture, args.display, args.seconds, {
        'values': 'docs/army-expansion/aircraft-values-proposal.md (owner accepted 2026-12-03)',
        'support_buildings_checked': support,
        'scope': 'Private Linux Xvfb lab; live rules; dummy targets only; no human balance run'})


if __name__ == '__main__': main()
