"""Pack the accepted Draft Skimmer, Anvil Gunship and Lift Barge animations into engine sheets +
sequences.

  pack             validate the accepted frames, write art/aircraft-runtime/<unit>/ sheets (engine
                   PNG metadata via OpenRA.Utility --png-sheet-import), icons, export-manifest.json
                   and sequences/fc-aircraft.yaml
  --validate-only  decode the written sheets and compare every cell; write nothing
  --only UNIT      write only these units' sheets; the others are validated cell by cell (the
                   sequences file is always written for all units)
  check            run the engine's --check-missing-sprites and --check-yaml against a scratch copy
                   of the mod in .work that lists sequences/fc-aircraft.yaml (mods/pvphit/mod.yaml
                   is not edited - owner decision 2026-12-03); the result must add no new messages
                   over the same check on an unmodified scratch copy

Frames are validated with the accepted reviewers (imported unchanged) and every frame hash must
equal the accepted export-manifest.json. Facing order follows tools/pack_expansion_vehicles.py:
engine facing i uses source facing (16+i) % 32 (source 0 faces the camera). Rotor and muzzle
sprites are centred on the sprite origin, so every sequence uses Offset 0,-7 at Scale 0.5.
Rotor ticks follow Red Alert's defaults (no Tick = 40 ms); slow-rotor uses 80 ms. No rules: the
images are unused until aircraft actors exist; offsets in the receipts stay unverified.
"""
from pathlib import Path
import argparse
import difflib
import hashlib
import json
import os
import shutil
import struct
import subprocess
import tempfile

import provenance
import review_aircraft_animation as skimmer_review
import review_anvil_animation as anvil_review
import review_barge_animation as barge_review
from review_emplacement import sha

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[1]
RUNTIME = MOD / 'art/aircraft-runtime'
SEQUENCES = MOD / 'sequences/fc-aircraft.yaml'
WORK = MOD / '.work/aircraft-pack-20261203'
DIRECTIONS = [*range(16, 32), *range(16)]
MUZZLE_DIRECTIONS = [DIRECTIONS[i*4]//4 for i in range(8)]   # engine dir j -> source muzzle index
UNITS = {'skimmer': (skimmer_review, 128), 'anvil': (anvil_review, 192), 'barge': (barge_review, 192)}
UNLOAD_STEPS = 4      # Barge rear ramp: closed (= idle) -> resting on the ground
RAMP_OPEN = UNLOAD_STEPS - 1
ICON_FACING = 4


def run(*args, **kwargs):
    return subprocess.run(list(map(str, args)), check=True, **kwargs)


def metadata(path, size, count):
    raw = path.read_bytes()
    offset, fields = 8, {}
    while offset < len(raw):
        length = struct.unpack('>I', raw[offset:offset + 4])[0]
        if raw[offset + 4:offset + 8] == b'tEXt':
            key, value = raw[offset + 8:offset + 8 + length].split(b'\0', 1)
            fields[key.decode()] = value.decode()
        offset += length + 12
    if fields.get('FrameSize') != f'{size},{size}' or fields.get('FrameAmount') != str(count):
        raise ValueError('Missing engine PNG metadata: ' + str(path))


def cells_match(sheet, expected, size, columns=8):
    """montage zeroes RGB under fully transparent pixels: alpha exact, RGB exact where alpha > 0."""
    for i, want in enumerate(expected):
        got = subprocess.check_output(['magick', str(sheet), '-crop', f'{size}x{size}+{i % columns*size}+{i//columns*size}',
                                       '+repage', '-depth', '8', 'RGBA:-'])
        if len(got) != len(want) or got[3::4] != want[3::4] or any(
                got[p:p + 3] != want[p:p + 3] for p in range(0, len(want), 4) if want[p + 3]):
            raise ValueError(f'Packed pixels changed: {sheet.name} cell {i}')


def validate(unit):
    review, size = UNITS[unit]
    art = review.ART
    manifest = json.loads((art / 'export-manifest.json').read_text())
    receipt = json.loads((art / 'render-status.json').read_text())
    if receipt['source_sha256'] != sha(review.SOURCE) or manifest['source_sha256'] != receipt['source_sha256']:
        raise ValueError(f'{unit}: animated source differs from the accepted export')
    for name, digest in receipt['scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError(f'{unit}: renderer changed since export: {name}')
    _, decoded = review.validate_directory(art, review.inventory())
    if set(decoded) != set(manifest['frames']):
        raise ValueError(f'{unit}: frame inventory differs from the accepted manifest')
    for name, data in decoded.items():   # reviewer pixels (idle/assembled recoloured): rgba_sha256
        if (hashlib.sha256(data).hexdigest() != manifest['frames'][name]['rgba_sha256']
                or sha(art / name) != manifest['frames'][name]['sha256']):
            raise ValueError(f'{unit}: frame differs from the accepted manifest: {name}')
    paths = {
        'idle': [art / f'frames/idle/{f:02d}/00.png' for f in range(32)],
        'rotor': [art / f'frames/rotor/{k:02d}.png' for k in range(4)],
        'slow-rotor': [art / f'frames/slow-rotor/{k:02d}.png' for k in range(4)],
        'muzzle': [art / f'frames/muzzle/{f:02d}/{k:02d}.png' for f in range(0, 32, 4) for k in range(3)],
    }
    if (art / 'frames/unload').is_dir():
        paths['unload'] = [art / f'frames/unload/{f:02d}/{k:02d}.png' for f in range(32) for k in range(UNLOAD_STEPS)]
    pixels = {layer: [subprocess.check_output(['magick', str(p), '-depth', '8', 'RGBA:-']) for p in ps]
              for layer, ps in paths.items()}   # raw file pixels (unrecoloured) for the cell comparison
    if any(len(x) != size*size*4 for ps in pixels.values() for x in ps):
        raise ValueError(f'{unit}: unexpected frame size')
    return {'size': size, 'art': art, 'paths': paths, 'pixels': pixels, 'manifest': manifest, 'receipt': receipt}


def icon(data, destination):
    run('magick', data['art'] / f'frames/assembled/{ICON_FACING:02d}/00.png', '-trim', '+repage', '-resize', '60x44',
        '-gravity', 'center', '-background', '#20272c', '-extent', '64x48', 'PNG32:' + str(destination))


def sequence_lines(unit, size, unloads=()):
    def seq(name, sheet, length, facings, order=None, tick=None):
        lines = [f'\t{name}:', f'\t\tFilename: pvphit|art/aircraft-runtime/{unit}/{sheet}.png',
                 '\t\tScale: 0.5', '\t\tOffset: 0,-7']
        if facings > 1:
            lines += [f'\t\tFacings: {facings}', '\t\tUseClassicFacings: false',
                      '\t\tFrames: ' + ','.join(str(f*length + k) for f in order for k in range(length))]
        lines.append(f'\t\tLength: {length}')
        if tick:
            lines.append(f'\t\tTick: {tick}')
        return lines
    lines = ['', f'fc-{unit}:', *seq('idle', 'idle', 1, 32, DIRECTIONS),
             *seq('rotor', 'rotor', 4, 1), *seq('slow-rotor', 'slow-rotor', 4, 1, tick=80),
             *seq('muzzle', 'muzzle', 3, 8, MUZZLE_DIRECTIONS)]
    if unit in unloads:
        # unload: the 4-step ramp per facing; ramp-open: its last step only (landed with cargo).
        lines += seq('unload', 'unload', UNLOAD_STEPS, 32, DIRECTIONS)
        lines += ['\tramp-open:', f'\t\tFilename: pvphit|art/aircraft-runtime/{unit}/unload.png',
                  '\t\tScale: 0.5', '\t\tOffset: 0,-7', '\t\tFacings: 32', '\t\tUseClassicFacings: false',
                  '\t\tFrames: ' + ','.join(str(f*UNLOAD_STEPS + RAMP_OPEN) for f in DIRECTIONS), '\t\tLength: 1']
    return lines + ['\ticon:', f'\t\tFilename: pvphit|art/aircraft-runtime/{unit}/icon.png']


def pack(unit, data, dotnet, validate_only):
    out, size = RUNTIME / unit, data['size']
    if validate_only:
        for layer, pixels in data['pixels'].items():
            metadata(out / f'{layer}.png', size, len(pixels))
            cells_match(out / f'{layer}.png', pixels, size)
        return
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ENGINE_DIR=str(ROOT))
    with tempfile.TemporaryDirectory(prefix='.pack-', dir=out) as tmp:
        stage = Path(tmp)
        for layer, paths in data['paths'].items():
            sheet = stage / f'{layer}.png'
            run('magick', 'montage', *paths, '-background', 'none', '-tile', '8x', '-geometry', f'{size}x{size}+0+0',
                'PNG32:' + str(sheet))
            sheet.with_suffix('.yaml').write_text(f'FrameSize: {size},{size}\nFrameAmount: {len(paths)}\n')
            run(dotnet, ROOT / 'bin/OpenRA.Utility.dll', 'pvphit', '--png-sheet-import', sheet, env=env, cwd=ROOT,
                stdout=subprocess.DEVNULL)
            metadata(sheet, size, len(paths))
            cells_match(sheet, data['pixels'][layer], size)
        icon(data, stage / 'icon.png')
        for p in stage.iterdir():
            os.replace(p, out / p.name)
    manifest = {
        'unit': unit, 'status': 'packed for gameplay (sequences/fc-aircraft.yaml, rules/fc-aircraft.yaml)',
        'accepted_export': str(data['art'].relative_to(MOD)),
        'accepted_export_manifest_sha256': sha(data['art'] / 'export-manifest.json'),
        'source_sha256': data['receipt']['source_sha256'], 'packer_sha256': sha(Path(__file__)),
        'sheets': {p.name: sha(p) for p in sorted(out.glob('*.png'))},
        'proposed_offsets': data['receipt']['proposed_offsets'],
        'contract': {'frame_size': [size, size], 'scale': .5, 'offset': [0, -7], 'idle_facings': 32,
                     'engine_source_facings': DIRECTIONS, 'muzzle_facings': 8,
                     'engine_source_muzzle_indices': MUZZLE_DIRECTIONS, 'ordering': 'facing-major',
                     'rotor': '1 x 4, Tick 40 (Red Alert default)', 'slow-rotor': '1 x 4, Tick 80',
                     'icon_source': f'assembled facing {ICON_FACING}'},
        'unverified': ['rotor/muzzle offsets and ZOffsets need an actor in a lab map',
                       'muzzle flash draws over the hull when facing away']}
    if 'unload' in data['paths']:
        manifest['contract'].update({'unload': f'32 x {UNLOAD_STEPS}, facing-major',
                                     'ramp-open': f'unload step {RAMP_OPEN} per facing'})
    (out / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')


def scratch_mod(with_aircraft):
    """A scratch copy of the mod (symlinks) whose mod.yaml optionally lists fc-aircraft.yaml."""
    base = WORK / ('modcheck-aircraft' if with_aircraft else 'modcheck-baseline')
    if base.exists():
        shutil.rmtree(base)
    target = base / 'pvphit'
    target.mkdir(parents=True)
    for entry in MOD.iterdir():
        if entry.name not in ('mod.yaml', '.work'):
            (target / entry.name).symlink_to(entry)
    text = (MOD / 'mod.yaml').read_text()
    if with_aircraft:
        lines = text.split('\n')
        start = lines.index('Sequences:')
        end = start + 1
        while end < len(lines) and lines[end].startswith('\t'):
            end += 1
        lines.insert(end, '\tpvphit|sequences/fc-aircraft.yaml')
        text = '\n'.join(lines)
    (target / 'mod.yaml').write_text(text)
    return base


def check(dotnet):
    WORK.mkdir(parents=True, exist_ok=True)
    mod_sha = sha(MOD / 'mod.yaml')
    results = {}
    for label, flag in (('baseline', False), ('aircraft', True)):
        base = scratch_mod(flag)
        env = dict(os.environ, ENGINE_DIR=str(ROOT), MOD_SEARCH_PATHS=str(base),
                   XDG_CONFIG_HOME=str(MOD / '.work/config'))
        for command in ('--check-missing-sprites', '--check-yaml'):
            p = subprocess.run([dotnet, str(ROOT / 'bin/OpenRA.Utility.dll'), 'pvphit', command], cwd=ROOT, env=env,
                               capture_output=True, text=True)
            results[(label, command)] = (p.returncode, (p.stdout + p.stderr).replace(str(base), '<scratch>'))
    if sha(MOD / 'mod.yaml') != mod_sha:
        raise RuntimeError('mod.yaml changed during the check (another session?); rerun')
    report = {}
    for command in ('--check-missing-sprites', '--check-yaml'):
        (b_code, b_out), (a_code, a_out) = results[('baseline', command)], results[('aircraft', command)]
        added = [l for l in difflib.ndiff(b_out.splitlines(), a_out.splitlines()) if l.startswith('+ ')]
        report[command] = {'baseline_exit': b_code, 'aircraft_exit': a_code, 'new_lines': added}
        (WORK / f'check{command.replace("--check", "")}-baseline.txt').write_text(b_out)
        (WORK / f'check{command.replace("--check", "")}-aircraft.txt').write_text(a_out)
    (WORK / 'check-report.json').write_text(json.dumps({'mod_yaml_sha256': mod_sha, **report}, indent=2) + '\n')
    for command, r in report.items():
        if r['new_lines'] or r['aircraft_exit'] != r['baseline_exit']:
            raise SystemExit(f'{command}: aircraft sequences add problems: {json.dumps(r, indent=2)}')
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('pack', 'check'))
    p.add_argument('--dotnet', default=str(MOD / '.work/dotnet/dotnet'))
    p.add_argument('--validate-only', action='store_true')
    p.add_argument('--only', action='append', choices=tuple(UNITS))
    a = p.parse_args()
    if a.mode == 'check':
        print(json.dumps(check(a.dotnet), indent=2))
        return
    lines = ['# Generated by tools/pack_aircraft.py from the accepted aircraft animations.',
             '# Used by rules/fc-aircraft.yaml (listed in mod.yaml).']
    for unit in UNITS:
        data = validate(unit)
        print(f'{unit}: validated {sum(len(v) for v in data["pixels"].values())} runtime frames against the accepted manifest',
              flush=True)
        pack(unit, data, a.dotnet, a.validate_only or (a.only and unit not in a.only))
        lines += sequence_lines(unit, data['size'], ('barge',) if 'unload' in data['paths'] else ())
    if a.validate_only:
        if SEQUENCES.read_text() != '\n'.join(lines) + '\n':
            raise SystemExit('sequences/fc-aircraft.yaml differs from the generated text')
        print('Validated sheets cell by cell and the sequences file.')
    else:
        SEQUENCES.write_text('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
