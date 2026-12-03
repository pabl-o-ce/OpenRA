"""Validate slag lab evidence and retain native captures, rule comparisons and provenance.

Every input is checked before the new output directory is created. --integration
is a hand-assembled directory: yaml.log and sprites.log (saved outputs of
`OpenRA.Utility.dll pvphit --check-yaml` / `--check-missing-sprites`), resolved
World/Player/FC.HAULER/FC.PROCESSOR -before/-after.yaml dumps, baseline.json and
map-preservation.json. --systems-log is a saved systems-lab log.
The display runs (check_slag.py --kind display) make no in-game assertions;
their density pixels are asserted here by verify_strip().
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess

from pack_slag import MOD, REVIEW, OUT, pixels, sha, validate

ROOT = MOD.parents[1]


def verify_strip(capture, sheet):
    """Locate both native density rows and compare every opaque sprite pixel.

    Registration is determined from actual pixels, not assumed camera/UI offsets.
    Transparent pixels are checked against neighboring bare ground in each row.
    """
    width, height = map(int, subprocess.check_output(
        ['magick', 'identify', '-format', '%w %h', str(capture)], text=True).split())
    screen = subprocess.check_output(['magick', str(capture), '-depth', '8', 'RGB:-'])
    frames = [pixels(sheet, i) for i in range(12)]
    masks = [[(j % 24, j // 24, data[j*4:j*4+3]) for j, alpha in enumerate(data[3::4]) if alpha]
             for data in frames]
    def rgb(x, y):
        pos = (y * width + x) * 3
        return screen[pos:pos+3]
    def matches(x, y, mask):
        return 0 <= x <= width-24 and 0 <= y <= height-24 and all(rgb(x+dx, y+dy) == color for dx, dy, color in mask)
    ax, ay, anchor = masks[0][0]
    start = 0
    registrations = []
    while True:
        found = screen.find(anchor, start)
        if found < 0:
            break
        start = found + 1
        if found % 3:
            continue
        x, y = (found//3) % width - ax, (found//3) // width - ay
        if x < 48 or x + 11*48 + 24 > width or y+72 > height:
            continue
        if all(matches(x+i*48, y+dy, masks[i]) for dy in (0, 48) for i in range(12)):
            registrations.append((x, y))
    if len(registrations) != 1:
        raise ValueError(f'Expected one exact pair of twelve native density rows, got {registrations}')
    x, y = registrations[0]
    for dy in (0, 48):
        for i, data in enumerate(frames):
            for j, alpha in enumerate(data[3::4]):
                if alpha == 0 and rgb(x+i*48+j % 24, y+dy+j//24) != rgb(x-48+j % 24, y+dy+j//24):
                    raise ValueError('Transparent sprite pixels differ from empty ground')
        # Empty sample x-48 also matches its neighboring resource-free tile.
        if any(rgb(x-48+dx, y+dy+yy) != rgb(x-24+dx, y+dy+yy) for dx in range(24) for yy in range(24)):
            raise ValueError('Zero-density sample does not match bare ground')
    return {'first_density_frame_origin': [x, y], 'second_row_offset': [0, 48],
            'native_frame_dimensions': [24, 24], 'density_frames_matched': 24,
            'opaque_pixels_exact': True, 'transparent_pixels_and_zero_density_match_ground': True}


def trace(run):
    rows = (run / 'trace.txt').read_text().splitlines()
    rows = [row for row in rows if int(row.split('|', 1)[0]) <= 2500]
    ticks = [int(row.split('|', 1)[0]) for row in rows]
    # The free actor is inserted and discovered by AfterDelay(1) before Tick 3.
    # Require every observed tick from that exact lifecycle boundary onward.
    if ticks != list(range(3, 2501)):
        raise ValueError('Incomplete per-tick timeline')
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--display', type=Path, required=True)
    parser.add_argument('--baseline-display', type=Path, required=True)
    parser.add_argument('--integration', type=Path, required=True)
    parser.add_argument('--systems-log', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=MOD / 'docs/validation/slag')
    args = parser.parse_args()
    validate()
    # Every run, including the original-art display baseline, must have completed.
    for run in (args.baseline, args.candidate, args.display, args.baseline_display):
        checks = json.loads((run / 'checks.json').read_text())
        log = (run / 'game.log').read_text()
        if not checks['complete'] or 'SLAG PASSED: suite complete' not in log or any(s in log for s in ('FAILED:', 'Fatal Lua Error', 'Out of sync')):
            raise ValueError(f'Incomplete or failed run: {run}')
    baseline, candidate = trace(args.baseline), trace(args.candidate)
    if baseline != candidate:
        raise ValueError('Gameplay timeline changed')
    if not json.loads((args.baseline / 'checks.json').read_text()).get('clean_game_exit'):
        raise ValueError('Baseline replay was not finalized by a clean game exit')
    replay = next((args.baseline / 'support/Replays').rglob('*.orarep'))
    candidate_replay = Path(json.loads((args.candidate / 'checks.json').read_text())['replay'])
    if candidate_replay.resolve() != replay.resolve():
        raise ValueError('Candidate did not replay the supplied baseline')
    seeds = sorted(set(int(x) for x in re.findall(rb'RandomSeed: (-?\d+)', replay.read_bytes())))
    if len(seeds) != 1:
        raise ValueError('Expected a single retained replay seed')
    original_fixture = next((args.baseline / 'support/maps/pvphit/{DEV_VERSION}').iterdir())
    replay_fixture = next((args.candidate / 'support/maps/pvphit/{DEV_VERSION}').iterdir())
    for path in original_fixture.iterdir():
        if path.read_bytes() != (replay_fixture / path.name).read_bytes():
            raise ValueError('Replay fixture changed: '+path.name)
    for name in ('World', 'Player', 'FC.HAULER', 'FC.PROCESSOR'):
        if (args.integration / (name+'-before.yaml')).read_bytes() != (args.integration / (name+'-after.yaml')).read_bytes():
            raise ValueError('Resolved rule changed: '+name)
    systems = args.systems_log.read_text()
    if 'FURNACE CHECK PASSED: systems suite complete' not in systems or 'FAILED:' in systems:
        raise ValueError('Systems regression did not pass')
    preserved = json.loads((args.integration / 'baseline.json').read_text())
    map_files = {name: digest for name, digest in preserved.items() if name.startswith('mods/pvphit/maps/')}
    for name, digest in map_files.items():
        if sha(ROOT / name) != digest:
            raise ValueError('Existing map changed: '+name)
    rendered = verify_strip(args.display / 'density-and-ash.png', OUT / 'slag.png')
    original_rendered = verify_strip(args.baseline_display / 'density-and-ash.png', MOD / 'art/effects/slag.png')
    output = args.output
    # Check every copied input before creating output: a partial directory blocks reruns.
    needed = [run / (c['name'] + '.png') for run in (args.baseline, args.candidate, args.display)
              for c in json.loads((run / 'checks.json').read_text())['captures']]
    needed += [args.candidate / 'review.mkv', *(p / 'review.mkv' for p in (args.baseline, args.display))]
    needed += [args.integration / n for n in ('yaml.log', 'sprites.log', 'map-preservation.json')]
    needed += [args.integration / f'{n}-{s}.yaml' for n in ('World', 'Player', 'FC.HAULER', 'FC.PROCESSOR')
               for s in ('before', 'after')]
    needed += [run / 'concrete-ownership.png' for run in (args.display, args.baseline_display)]
    missing = [str(p) for p in needed if not p.is_file()]
    if missing:
        raise ValueError('Missing collector inputs: ' + ', '.join(missing))
    output.mkdir(parents=True, exist_ok=False)
    for run, prefix in ((args.baseline, 'baseline'), (args.candidate, 'candidate'), (args.display, 'display')):
        for capture in json.loads((run / 'checks.json').read_text())['captures']:
            name = capture['name'] + '.png'
            shutil.copy2(run / name, output / (prefix+'-'+name))
        log = (run / 'game.log').read_text()
        (output / (prefix+'-checks.log')).write_text('\n'.join(l for l in log.splitlines() if 'SLAG' in l and 'SLAG TRACE:' not in l)+'\n')
        map_dir = next((run / 'support/maps/pvphit/{DEV_VERSION}').iterdir())
        shutil.copytree(map_dir, output / (prefix+'-fixture'))
    (output / 'systems-checks.log').write_text('\n'.join(l for l in systems.splitlines() if 'FURNACE CHECK' in l or 'Power:' in l)+'\n')
    for name in ('World', 'Player', 'FC.HAULER', 'FC.PROCESSOR'):
        for state in ('before', 'after'):
            shutil.copy2(args.integration / (name+'-'+state+'.yaml'), output / (name+'-'+state+'.yaml'))
    for name in ('yaml.log', 'sprites.log'):
        shutil.copy2(args.integration / name, output / name)
    shutil.copy2(args.integration / 'map-preservation.json', output / 'map-preservation.json')
    (output / 'matched-timeline.txt').write_text('\n'.join(baseline)+'\n')
    # Native pixel crops only: no scaling, recoloring or image generation.
    panels = []
    for ground, capture, crop in (('ash', 'density-and-ash.png', '720x380+280+330'),
                                  ('concrete', 'concrete-ownership.png', '720x380+280+306')):
        for label, run in (('Original', args.baseline_display), ('Refined', args.display)):
            panel = output / f'{label.lower()}-{ground}-native.png'
            subprocess.run(['magick', str(run / capture), '-crop', crop, '+repage',
                '-background', '#252c2d', '-gravity', 'north', '-splice', '0x28',
                '-font', str(MOD.parent / 'common/FreeSans.ttf'), '-fill', '#e1dfd1',
                '-pointsize', '16', '-annotate', '+0+5', label+' / '+ground+' / native gameplay pixels',
                str(panel)], check=True)
            panels.append(panel)
    subprocess.run(['magick', 'montage', *map(str, panels), '-tile', '2x2', '-geometry', '+8+8',
                    '-background', '#252c2d', str(output / 'native-comparison.png')], check=True)
    times = {c['name']: c['wall_seconds'] for c in json.loads((args.candidate / 'checks.json').read_text())['captures']}
    subprocess.run(['ffmpeg', '-n', '-loglevel', 'error', '-ss', str(max(0, times['delivery-1']-8)),
        '-i', str(args.candidate / 'review.mkv'), '-t', '14',
        '-vf', 'fps=15,crop=300:270:490:340,split[a][b];[a]palettegen[p];[b][p]paletteuse',
        '-loop', '0', str(output / 'harvest-and-delivery.gif')], check=True)
    report = {'base_commit': subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip(),
              'runtime_manifest_sha256': sha(OUT / 'export-manifest.json'),
              'review_sheet_sha256': sha(REVIEW / 'slag.png'),
              'rendered_density_validation': rendered, 'identical_gameplay_ticks': len(baseline),
              'original_rendered_density_validation': original_rendered,
              'baseline_replay': {'path': str(replay.resolve().relative_to(MOD)), 'sha256': sha(replay), 'seed': seeds[0],
                                  'fixture_byte_identical_in_candidate': True},
              'timeline_fields': ['tick', 'hauler world position', 'hauler cell', 'cash', 'stored resources'],
              'resolved_rules_unchanged': ['World', 'Player', 'FC.HAULER', 'FC.PROCESSOR'],
              'existing_map_files_unchanged': map_files,
              'runs': {p.name: {'path': str(p.resolve().relative_to(MOD)), 'raw_log_sha256': sha(p/'game.log'),
                       'recording_sha256': sha(p/'review.mkv')} for p in (args.baseline,args.candidate,args.display)},
              'tools': {n: sha(MOD/'tools'/n) for n in ('pack_slag.py','check_slag.py','slag_lab.lua','collect_slag_evidence.py')},
              'engine': {p.name: sha(p) for p in sorted((ROOT/'bin').glob('OpenRA*.dll'))},
              'files': {str(p.relative_to(output)): sha(p) for p in sorted(output.rglob('*')) if p.is_file()},
              'limits': ['Single Linux machine, Xvfb/software rendering and null audio',
                         'Scripted single-player baseline and exact replay, not multiplayer or human balance acceptance',
                         'Exact-density display disables density recalculation only in that fixture',
                         'Display haulers omit harvesting/docking traits; functional hauler retains live rules',
                         'Step 7 remains incomplete; environment failure and unapplied patch preserved']}
    (output / 'checks.json').write_text(json.dumps(report, indent=2)+'\n')
    print(f'Retained {len(baseline)} identical ticks and exact pixels for 24 density samples: {output}')


if __name__ == '__main__':
    main()
