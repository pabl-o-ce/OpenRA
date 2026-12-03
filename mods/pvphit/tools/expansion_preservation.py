"""Capture and compare a preservation baseline for the Cinder/Lance gameplay integration.

capture DIR   Hash every mod file outside .work and dump the resolved definitions that
              must not change. DIR must not exist yet.
compare DIR   Re-hash and re-dump. Resolved definitions must be byte-identical (no
              ignored lines). Changed files must be listed with --intentional; any other
              change or missing file fails. Writes the result to --output.
"""
import argparse
import datetime
import hashlib
import json
import os
import subprocess
from pathlib import Path

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[1]
WEAPONS = ('FCInduction', 'FCScoutGun', 'FCMortar', 'FCGatewatchGun')
ACTORS = ('FC.TANK', 'FC.TANK.HUSK', 'FC.GATEWATCH')


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def files():
    out = {}
    for path in sorted(MOD.rglob('*')):
        rel = path.relative_to(MOD)
        if path.is_file() and rel.parts[0] != '.work' and '__pycache__' not in rel.parts:
            out[rel.as_posix()] = sha(path)
    return out


def resolved():
    env = dict(os.environ, ENGINE_DIR=str(ROOT), XDG_CONFIG_HOME=str(MOD/'.work/config'))
    run = lambda *a: subprocess.check_output([str(MOD/'.work/dotnet/dotnet'), str(ROOT/'bin/OpenRA.Utility.dll'),
                                              'pvphit', *a], cwd=ROOT, env=env)
    out = {f'weapon-{w}.yaml': run('--resolved-weapons', w) for w in WEAPONS}
    out.update({f'rules-{a}.yaml': run('--resolved-rules', a) for a in ACTORS})
    return out


def capture(directory):
    directory.mkdir(parents=True, exist_ok=False)
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    data = {'created_utc': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'base_commit': commit, 'files': files()}
    (directory/'baseline.json').write_text(json.dumps(data, indent=2, sort_keys=True)+'\n')
    for name, body in resolved().items():
        (directory/name).write_bytes(body)
    print(f"captured {len(data['files'])} files and {len(WEAPONS)+len(ACTORS)} resolved definitions at {commit}")


def compare(directory, intentional, output):
    base = json.loads((directory/'baseline.json').read_text())
    now = files()
    changed = sorted(p for p, h in base['files'].items() if p in now and now[p] != h)
    missing = sorted(p for p in base['files'] if p not in now)
    added = sorted(p for p in now if p not in base['files'])
    defs = {}
    for name, body in resolved().items():
        defs[name] = (directory/name).read_bytes() == body
    result = {
        'baseline': str(directory.relative_to(MOD)), 'baseline_created_utc': base['created_utc'],
        'baseline_commit': base['base_commit'], 'baseline_files': len(base['files']),
        'unchanged_files': len(base['files'])-len(changed)-len(missing),
        'intentional_changed_files': [p for p in changed if p in intentional],
        'unexpected_changed_files': [p for p in changed if p not in intentional],
        'missing_files': missing, 'added_files': added,
        'resolved_definitions_byte_identical': defs,
    }
    text = json.dumps(result, indent=2)+'\n'
    if output:
        output.write_text(text)
    print(text, end='')
    if result['unexpected_changed_files'] or missing or not all(defs.values()):
        raise SystemExit('preservation failed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('capture', 'compare'))
    p.add_argument('directory', type=Path)
    p.add_argument('--intentional', nargs='*', default=[])
    p.add_argument('--output', type=Path)
    a = p.parse_args()
    d = a.directory.resolve()
    capture(d) if a.mode == 'capture' else compare(d, set(a.intentional), a.output)


if __name__ == '__main__':
    main()
