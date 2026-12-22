"""Check the #26 Cinder/Lance weapon-effect wiring (step G). Read-only; writes only --output.

Asserts, on the engine-resolved definitions (OpenRA.Utility --resolved-weapons/--resolved-rules):
  FCCinderProjector impact = fc-cinder-impact; FCLanceDriver slug = fc-lance-shot with
  TrailImage fc-lance-trail, TrailInterval 1; FC.CINDER/FC.LANCE die with FCCinderDeath/FCLanceDeath,
  whose images are fc-cinder-death/fc-lance-death and whose sound is still the K-6 death sound;
  no borrowed fc-scout-*/fc-tank-* image remains on either unit's weapons; every fc-* image
  referenced resolves in sequences/kiln-weapon-fx.yaml or the existing Lance impact; and
  --check-missing-sprites passes. Values (damage, range, speed, reload) must equal the baseline dump.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[1]
EXPECT = {
    'FCCinderProjector': {'Image': ['fc-cinder-impact']},
    'FCLanceDriver': {'Image': ['fc-lance-shot', 'fc-lance-impact'], 'TrailImage': ['fc-lance-trail'],
                      'TrailInterval': ['1']},
    'FCCinderDeath': {'Image': ['fc-cinder-death']},
    'FCLanceDeath': {'Image': ['fc-lance-death']},
}
DEATH_SOUND = 'pvphit|audio/presentation/death-tank.wav'
VALUE_KEYS = ('ReloadDelay', 'Range', 'Speed', 'Spread', 'Damage', 'FireDelay')


def utility(*args):
    env = dict(os.environ, ENGINE_DIR=str(ROOT), XDG_CONFIG_HOME=str(MOD/'.work/config'))
    return subprocess.run([str(MOD/'.work/dotnet/dotnet'), str(ROOT/'bin/OpenRA.Utility.dll'), 'pvphit', *args],
                          cwd=ROOT, env=env, capture_output=True, text=True)


def fields(text, key):
    return re.findall(rf'^\s*{key}: (.+)$', text, re.M)


def values(text):
    return {k: fields(text, k) for k in VALUE_KEYS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True, help='expansion_preservation baseline directory')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report, failures = {}, []
    sequences = (MOD/'sequences/kiln-weapon-fx.yaml').read_text() + (MOD/'sequences/expansion-vehicles.yaml').read_text()
    for weapon, want in EXPECT.items():
        text = utility('--resolved-weapons', weapon).stdout
        got = {k: fields(text, k) for k in want}
        report[weapon] = got
        for k, v in want.items():
            if sorted(got[k]) != sorted(v):
                failures.append(f'{weapon}.{k}: {got[k]} != {v}')
        for image in fields(text, 'Image') + fields(text, 'TrailImage'):
            if re.match(r'fc-(scout|tank)-', image):
                failures.append(f'{weapon}: borrowed image {image}')
            if not re.search(rf'^{re.escape(image)}:$', sequences, re.M):
                failures.append(f'{weapon}: image {image} has no sequence')
        if weapon.endswith('Death') and fields(text, 'ImpactSounds') != [DEATH_SOUND]:
            failures.append(f'{weapon}: death sound changed: {fields(text, "ImpactSounds")}')
    for actor, death in (('FC.CINDER', 'FCCinderDeath'), ('FC.LANCE', 'FCLanceDeath')):
        text = utility('--resolved-rules', actor).stdout
        block = re.split(r'\n\S', text.split('FireWarheadsOnDeath:', 1)[1], 1)[0] if 'FireWarheadsOnDeath:' in text else ''
        got = fields(block, 'Weapon') + fields(block, 'EmptyWeapon')
        report[actor] = got
        if got != [death, death]:
            failures.append(f'{actor}: death weapon {got}')
    # Gameplay values unchanged: compare the two weapons against a fresh dump at the baseline commit.
    base = json.loads((args.baseline/'baseline.json').read_text())['base_commit']
    for weapon in ('FCCinderProjector', 'FCLanceDriver'):
        now = values(utility('--resolved-weapons', weapon).stdout)
        old_file = subprocess.run(['git', 'show', f'{base}:mods/pvphit/weapons/expansion-vehicles.yaml'],
                                  cwd=ROOT, capture_output=True, text=True, check=True).stdout
        old_block = old_file.split(weapon + ':', 1)[1].split('\n\n', 1)[0]
        old = values(old_block)
        report[weapon + ' values'] = now
        if now != old:
            failures.append(f'{weapon}: values changed {old} -> {now}')
    sprites = utility('--check-missing-sprites')
    report['check_missing_sprites'] = sprites.returncode
    if sprites.returncode:
        failures.append('--check-missing-sprites failed: ' + (sprites.stdout + sprites.stderr)[-400:])
    report['failures'] = failures
    report['passed'] = not failures
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'passed': not failures, 'failures': failures}))
    raise SystemExit(1 if failures else 0)


if __name__ == '__main__':
    main()
