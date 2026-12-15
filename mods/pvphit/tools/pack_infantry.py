"""Pack the accepted Kiln Warden animations into runtime sprite sheets (not wired into the mod).

  python3 tools/pack_infantry.py pack [--dotnet PATH]
  python3 tools/pack_infantry.py pack --validate-only

Reads the owner-accepted frames in art/army-expansion-infantry-animation/warden/<unit>/frames (each
checked against that unit's export-manifest.json), and writes to art/army-expansion-infantry-runtime/:
  <unit>/<sequence>.png + .yaml   facing-major sheets with engine PNG metadata (OpenRA.Utility
                                  --png-sheet-import, as tools/pack_expansion_vehicles.py does)
  <unit>/icon.png                 the accepted 64x48 cameo
  <unit>/export-manifest.json
and sequences/fc-infantry.yaml (loaded by mod.yaml since the owner accepted the values, 2026-12-03).

Facings: the renders rotate the ground root by facing*45 degrees like every pvphit renderer, and the
vehicle packer maps engine facing i to source facing (i + half a turn), so 8 facings use [4..7, 0..3].
Offset: (anchor_y - frame/2) * scale, the vehicle rule, gives 0,-12 for the 80 px frame.
Deaths keep Red Alert's DeathTypes mapping (die1 Default, die2 Bullet, die3 SmallExplosion,
die4 Explosion, die5 Fire, die6 Electricity) by aliasing: shot/explosion art for 1-4, burned art for
5 (FireDeath, Cinder weapons), electrocuted art for 6 (ElectricityDeath, Lance and coil weapons).
"""
from pathlib import Path
import argparse
import json
import os
import struct
import subprocess
import tempfile

from review_emplacement import rgba, sha

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[1]
ACCEPTED = MOD/'art/army-expansion-infantry-animation/warden'
RUNTIME = MOD/'art/army-expansion-infantry-runtime'
UNITS = ('trooper', 'breacher', 'engineer')
SIZE, SCALE = 80, .5
DIRECTIONS = [4, 5, 6, 7, 0, 1, 2, 3]   # engine facing i -> source facing
# sheet name -> source clip; sequence name -> sheet (RA death numbering kept by aliasing)
SEQUENCES = {'stand': 'stand', 'stand2': 'stand', 'run': 'run', 'shoot': 'shoot', 'idle1': 'idle1',
             'idle2': 'idle2', 'die1': 'die1', 'die2': 'die1', 'die3': 'die1', 'die4': 'die1', 'die5': 'die2',
             'die6': 'die3', 'die-crushed': 'die-crushed'}
DEATH_ART = {'die1': 'shot / explosion', 'die2': 'burned', 'die3': 'electrocuted'}


def run(*args, **kwargs):
    return subprocess.run(list(map(str, args)), check=True, **kwargs)


def png_fields(path):
    raw = path.read_bytes()
    offset, fields = 8, {}
    while offset < len(raw):
        size = struct.unpack('>I', raw[offset:offset+4])[0]
        if raw[offset+4:offset+8] == b'tEXt':
            key, value = raw[offset+8:offset+8+size].split(b'\0', 1)
            fields[key.decode()] = value.decode()
        offset += size+12
    return fields


def cells_match(sheet, expected, columns):
    """montage may zero RGB under fully transparent pixels: alpha exact, RGB exact where alpha > 0."""
    for i, want in enumerate(expected):
        got = subprocess.check_output(['magick', str(sheet), '-crop', f'{SIZE}x{SIZE}+{i % columns*SIZE}+'
                                       f'{i//columns*SIZE}', '+repage', '-depth', '8', 'RGBA:-'])
        if len(got) != len(want) or got[3::4] != want[3::4] or any(
                got[p:p+3] != want[p:p+3] for p in range(0, len(want), 4) if want[p+3]):
            raise ValueError(f'Packed pixels changed: {sheet} cell {i}')


def validate(unit):
    """The accepted frames, checked against the reviewed manifest; returns clips, paths and pixels."""
    base = ACCEPTED/unit
    manifest = json.loads((base/'export-manifest.json').read_text())
    clips = manifest['clips']
    paths, pixels = {}, {}
    for clip, c in clips.items():
        paths[clip] = [base/f'frames/{clip}/{f}/{k:02d}.png' for f in c['facings'] for k in range(c['length'])]
        pixels[clip] = []
        for p in paths[clip]:
            rel = str(p.relative_to(base))
            if sha(p) != manifest['frames'][rel]['sha256']:
                raise ValueError('Accepted frame changed since review: '+rel)
            pixels[clip].append(rgba(p, SIZE)[0])   # also re-checks the 2 px margin
    if sha(base/'icon.png') != manifest['products']['icon.png']:
        raise ValueError(unit+': accepted icon changed since review')
    return manifest, clips, paths, pixels


def sequence(unit, name, sheet, clip):
    facings = len(clip['facings'])
    length = clip['length']
    order = [f*length+k for f in DIRECTIONS for k in range(length)] if facings == 8 else list(range(length))
    lines = [f'\t{name}:', f'\t\tFilename: pvphit|art/army-expansion-infantry-runtime/{unit}/{sheet}.png',
             f'\t\tScale: {SCALE}', '\t\tOffset: 0,-12', f'\t\tFacings: {facings}', '\t\tUseClassicFacings: false',
             '\t\tFrames: '+','.join(map(str, order)), f'\t\tLength: {length}']
    if clip['tick_ms']:
        lines.append(f'\t\tTick: {clip["tick_ms"]}')
    return lines


def pack(unit, dotnet, validate_only, lines):
    manifest, clips, paths, pixels = validate(unit)
    art = RUNTIME/unit
    sheets = [c for c in clips]
    if validate_only:
        for clip in sheets:
            cells_match(art/f'{clip}.png', pixels[clip], 8)
            if png_fields(art/f'{clip}.png').get('FrameAmount') != str(len(paths[clip])):
                raise ValueError(f'Missing engine metadata: {unit}/{clip}')
        print(f'{unit}: {len(sheets)} sheets match the accepted frames cell by cell')
        return
    art.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ENGINE_DIR=str(ROOT))
    with tempfile.TemporaryDirectory(prefix='.pack-', dir=art) as tmp:
        stage = Path(tmp)
        for clip in sheets:
            out = stage/f'{clip}.png'
            run('magick', 'montage', *paths[clip], '-background', 'none', '-tile', '8x', '-geometry',
                f'{SIZE}x{SIZE}+0+0', 'PNG32:'+str(out))
            out.with_suffix('.yaml').write_text(f'FrameSize: {SIZE},{SIZE}\nFrameAmount: {len(paths[clip])}\n')
            run(dotnet, ROOT/'bin/OpenRA.Utility.dll', 'pvphit', '--png-sheet-import', out, env=env, cwd=ROOT,
                stdout=subprocess.DEVNULL)
            fields = png_fields(out)
            if fields.get('FrameSize') != f'{SIZE},{SIZE}' or fields.get('FrameAmount') != str(len(paths[clip])):
                raise ValueError(f'Missing engine PNG metadata: {unit}/{clip}')
            cells_match(out, pixels[clip], 8)
        run('cp', ACCEPTED/unit/'icon.png', stage/'icon.png')
        for p in stage.iterdir():
            os.replace(p, art/p.name)
    seqs = {name: sheet for name, sheet in SEQUENCES.items() if sheet in clips}
    lines += ['', f'fc-{unit}:']
    for name, sheet in seqs.items():
        lines += sequence(unit, name, sheet, clips[sheet])
    lines += ['\ticon:', f'\t\tFilename: pvphit|art/army-expansion-infantry-runtime/{unit}/icon.png']
    out = {'unit': unit, 'status': 'runtime sheets packed from the accepted animation; loaded via sequences/fc-infantry.yaml',
           'accepted_manifest_sha256': sha(ACCEPTED/unit/'export-manifest.json'),
           'source_sha256': manifest['source_sha256'], 'packer_sha256': sha(Path(__file__)),
           'sheets': {p.name: sha(p) for p in sorted(art.glob('*.png'))},
           'contract': {'frame_size': [SIZE, SIZE], 'scale': SCALE, 'offset': [0, -12], 'facings': 8,
                        'engine_source_facings': DIRECTIONS, 'ordering': 'facing-major, 8 columns',
                        'anchor_px': manifest['anchor_px'],
                        'sequences': {n: {'sheet': s, 'length': clips[s]['length'], 'facings': len(clips[s]['facings']),
                                          'tick_ms': clips[s]['tick_ms']} for n, s in seqs.items()},
                        'death_art': {n: DEATH_ART.get(s, s) for n, s in seqs.items() if n.startswith('die')}},
           'in_game_verified': False}
    (art/'export-manifest.json').write_text(json.dumps(out, indent=2)+'\n')
    print(f'{unit}: packed {len(sheets)} sheets ({sum(len(p) for p in paths.values())} frames)')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', choices=('pack',))
    p.add_argument('--dotnet', default=str(MOD/'.work/dotnet/dotnet'))
    p.add_argument('--validate-only', action='store_true')
    a = p.parse_args()
    lines = ['# Kiln Warden infantry. Generated by tools/pack_infantry.py from the owner-accepted animation.',
             '# Deaths keep Red Alert numbering: 1-4 shot/explosion art, 5 burned (FireDeath), 6 electrocuted',
             '# (ElectricityDeath). stand2 aliases stand for ^Soldier StandSequences.']
    for unit in UNITS:
        pack(unit, a.dotnet, a.validate_only, lines)
    if not a.validate_only:
        (MOD/'sequences/fc-infantry.yaml').write_text('\n'.join(lines)+'\n')


if __name__ == '__main__':
    main()
