"""Validate and compose Gatewatch offline review boards. Never packs runtime art.

Uses Python standard library and ImageMagick. Run after emplacement_visuals review.
--verification-dir compares fresh saved-source renders against the main export; it must
be an isolated reproduction directory outside the reviewed art directory.
"""
from pathlib import Path
import argparse
import colorsys
import hashlib
import json
import struct
import subprocess
import tempfile
import zlib

import provenance

MOD = Path(__file__).resolve().parents[1]
ART = MOD / 'art/emplacements/gatewatch-sentry'
SOURCE = MOD / 'art/source/emplacements/gatewatch-sentry.blend'
FONT = MOD.parent / 'common/FreeSans.ttf'
FACINGS = tuple(range(0, 32, 4))
COLORS = {'red': (205, 48, 42), 'blue': (61, 116, 222),
          'yellow': (232, 202, 49), 'purple': (177, 77, 204)}


def run(*args):
    return subprocess.check_output(list(map(str, args)))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def isolated_verification(path, art):
    """Reject a reproduction directory that is (or is inside) the reviewed art."""
    if not provenance.isolated(path, art):
        raise ValueError(f'Verification directory must be outside {art}: {Path(path).resolve()}')
    return Path(path)


def rgba(path, size):
    actual = run('magick', 'identify', '-format', '%wx%h %[channels]', path).decode()
    if not actual.startswith(f'{size}x{size} ') or 'a' not in actual.split()[1]:
        raise ValueError(f'Unexpected RGBA canvas: {path}: {actual}')
    data = run('magick', path, '-depth', '8', 'RGBA:-')
    if len(data) != size*size*4:
        raise ValueError(f'Invalid decoded size: {path}')
    opaque = [i for i, a in enumerate(data[3::4]) if a]
    if not opaque:
        raise ValueError(f'Empty image: {path}')
    bounds = [min(i % size for i in opaque), min(i // size for i in opaque),
              max(i % size for i in opaque), max(i // size for i in opaque)]
    if min(bounds[:2]) < 2 or max(bounds[2:]) > size-3:
        raise ValueError(f'Clipped image: {path}: {bounds}')
    return data, bounds


def write_png(path, data, size):
    def chunk(kind, payload):
        return (struct.pack('>I', len(payload)) + kind + payload +
                struct.pack('>I', zlib.crc32(kind+payload) & 0xffffffff))
    rows = b''.join(b'\0'+data[y*size*4:(y+1)*size*4] for y in range(size))
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n' +
                          chunk(b'IHDR', struct.pack('>2I5B', size, size, 8, 6, 0, 0, 0)) +
                          chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b''))


def recolor(data, rgb):
    """Illustrative HSV recoloring of the established green mask only.

    This is deliberately labeled offline; it does not certify PlayerColorShift.
    """
    hue, sat, _ = colorsys.rgb_to_hsv(*(v/255 for v in rgb))
    result = bytearray(data)
    selected = []
    for i in range(0, len(data), 4):
        h, s, v = colorsys.rgb_to_hsv(*(c/255 for c in data[i:i+3]))
        if data[i+3] and .27 <= h <= .42 and s > .15:
            result[i:i+3] = bytes(round(c*255) for c in colorsys.hsv_to_rgb(hue, sat, v))
            selected.append(i)
    if not selected:
        raise ValueError('No ownership mask found')
    allowed = set(selected)
    if result[3::4] != data[3::4]:
        raise ValueError('Recoloring changed alpha')
    if any(result[i:i+3] != data[i:i+3] for i in range(0, len(data), 4) if i not in allowed):
        raise ValueError('Recoloring changed a non-mask pixel')
    return bytes(result), len(selected)


def label_canvas(path, width, height, title, subtitle=''):
    run('magick', '-size', f'{width}x{height}', 'xc:#252c2d', '-font', FONT,
        '-fill', '#e1dfd1', '-pointsize', '21', '-annotate', '+20+31', title,
        '-fill', '#aeb8b5', '-pointsize', '13', '-annotate', '+20+53', subtitle, path)


def paste(canvas, item, x, y):
    run('magick', canvas, item, '-geometry', f'+{x}+{y}', '-compose', 'over', '-composite', canvas)


def note(canvas, text, x, y, size=12):
    run('magick', canvas, '-font', FONT, '-fill', '#d6d9cc', '-pointsize', size,
        '-annotate', f'+{x}+{y}', text, canvas)


def validate(verification):
    status = json.loads((ART / 'review-status.json').read_text())
    if status.get('running') or status.get('error') or status.get('done') != 18 or status.get('total') != 18:
        raise ValueError('Review batch incomplete')
    if status['source_sha256'] != sha(SOURCE):
        raise ValueError('Source changed since rendering')
    if not provenance.accepted('emplacement_visuals.py', status['script_sha256']):
        raise ValueError('Renderer changed since rendering')
    expected = {f'frames/{s}/{f:02d}.png' for s in ('intact', 'damaged') for f in FACINGS}
    expected |= {f'heroes/{s}/28.png' for s in ('intact', 'damaged')}
    if set(status['outputs']) != expected:
        raise ValueError('Unexpected render receipt')
    if {str(p.relative_to(ART)) for folder in ('frames', 'heroes')
            for p in (ART / folder).rglob('*.png')} != expected:
        raise ValueError('Unexpected frame files')
    frames, decoded = {}, {}
    for name in sorted(expected):
        data, bounds = rgba(ART / name, 768 if name.startswith('heroes') else 256)
        decoded[name] = data
        frames[name] = {'sha256': sha(ART / name),
                        'rgba_sha256': hashlib.sha256(data).hexdigest(), 'alpha_bounds': bounds}
    for facing in FACINGS:
        if decoded[f'frames/intact/{facing:02d}.png'] == decoded[f'frames/damaged/{facing:02d}.png']:
            raise ValueError(f'Damage state unchanged: {facing}')
    for state in ('intact', 'damaged'):
        if len({decoded[f'frames/{state}/{f:02d}.png'] for f in FACINGS}) != 8:
            raise ValueError(f'Duplicate aiming directions: {state}')
    matches = []
    if verification:
        verification = isolated_verification(verification, ART)
        receipt = json.loads((verification / 'verify-status.json').read_text())
        if receipt.get('running') or receipt.get('error') or receipt.get('done') != 3:
            raise ValueError('Reproduction batch incomplete')
        if receipt['source_sha256'] != status['source_sha256'] or not provenance.same_tool(
                'emplacement_visuals.py', receipt['script_sha256'], status['script_sha256']):
            raise ValueError('Reproduction source/script differs')
        for f in (0, 8, 16):
            name = f'frames/intact/{f:02d}.png'
            data, _ = rgba(verification / name, 256)
            if data != decoded[name]:
                raise ValueError(f'Saved-source RGBA mismatch: {name}')
            matches.append(name)
    return frames, decoded, matches


def boards(decoded):
    products = []
    with tempfile.TemporaryDirectory(prefix='gatewatch-review-') as tmp:
        tmp = Path(tmp)
        overview = ART / 'design-review.png'
        label_canvas(overview, 1000, 660, 'GATEWATCH / TWIN BALLISTIC SENTRY',
                     'Kiln Directorate - original artwork study - no gameplay integration')
        for i, state in enumerate(('intact', 'damaged')):
            hero = tmp / f'{state}.png'
            run('magick', ART / 'heroes' / state / '28.png', '-trim', '+repage',
                '-resize', '440x440', '-gravity', 'center', '-background', 'none',
                '-extent', '480x480', hero)
            paste(overview, hero, 10+i*490, 67)
            note(overview, state.upper(), 30+i*490, 555, 17)
        note(overview, 'Ceramic armor / iron turntable / oxide heat shields / protected ammunition feeds', 30, 595, 15)
        note(overview, 'Damage study: broken right cheek, exposed mechanism, bent heat shield. No animation or balance claim.', 30, 624, 13)
        products.append(overview)

        directions = ART / 'native-directions.png'
        label_canvas(directions, 1056, 390, 'EIGHT AIMING DIRECTIONS / NATIVE SIZE',
                     '128 px canvases at 0.5 scale - fixed foundation - green export masks - no trimming')
        for row, state in enumerate(('intact', 'damaged')):
            for col, f in enumerate(FACINGS):
                p = tmp / f'{state}-{f}.png'
                run('magick', ART / 'frames' / state / f'{f:02d}.png', '-resize', '50%', p)
                paste(directions, p, 16+128*col, 62+148*row)
                note(directions, f'{f*11.25:g} deg', 56+128*col, 195+148*row)
        note(directions, 'Intact above / damaged below. These are rendered samples, not in-game captures.', 20, 375)
        products.append(directions)

        ownership = ART / 'native-ownership.png'
        label_canvas(ownership, 840, 450, 'OWNERSHIP / ASH AND CONCRETE',
                     'Offline color previews - native 0.5 scale, building offset (0,-14) - engine palette acceptance pending')
        for row, (ground, index) in enumerate((('ash', 0), ('concrete', 4))):
            tile = tmp / (ground+'.png')
            run('magick', MOD / 'art/environment/ground.png', '-crop',
                f'24x24+{index*24}+0', '+repage', tile)
            for col, (color, rgb) in enumerate(COLORS.items()):
                raw, _ = recolor(decoded['frames/intact/04.png'], rgb)
                p = tmp / f'{ground}-{color}.png'
                write_png(p, raw, 256)
                run('magick', p, '-resize', '50%', p)
                cell = tmp / 'cell.png'
                run('magick', '-size', '192x148', 'tile:'+str(tile), cell)
                paste(cell, p, 32, 10)  # Nominal +24 placement minus the building's 14 px offset.
                paste(ownership, cell, 20+202*col, 76+180*row)
                note(ownership, f'{color} / {ground}', 25+202*col, 242+180*row)
        products.append(ownership)

        comparison = ART / 'native-roster-comparison.png'
        label_canvas(comparison, 720, 280, 'SCALE AND SILHOUETTE / NATIVE SIZE',
                     'Existing K-6 and Generator references - Gatewatch targets a two-cell-square visual base only')
        tank = tmp / 'tank.png'
        turret = tmp / 'turret.png'
        gen = tmp / 'generator.png'
        run('magick', MOD / 'art/motion/tank/body.png', '-crop', '128x128+512+0', '+repage', tank)
        run('magick', MOD / 'art/motion/tank/turret.png', '-crop', '128x128+512+0', '+repage', turret)
        run('magick', tank, turret, '-compose', 'over', '-composite', '-resize', '50%', tank)
        run('magick', MOD / 'art/core-buildings/generator/idle.png', '-crop',
            '256x256+0+0', '+repage', '-resize', '50%', gen)
        sentry = tmp / 'sentry.png'
        run('magick', ART / 'frames/intact/04.png', '-resize', '50%', sentry)
        # Measured building ground anchor: (128,157.035) at 256 px. At native
        # size this is (64,78.517); the vehicle family is half that. These top
        # positions include offsets -7 / -14 and align ground within one pixel.
        paste(comparison, tank, 72, 151)
        paste(comparison, sentry, 285, 111)
        paste(comparison, gen, 525, 111)
        for title, x in [('K-6 / existing', 60), ('Gatewatch / concept', 280), ('Generator / existing', 525)]:
            note(comparison, title, x, 251, 14)
        products.append(comparison)
    return products


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path)
    parser.add_argument('--validate-only', action='store_true')
    args = parser.parse_args()
    frames, decoded, matches = validate(args.verification_dir)
    mask_counts = {name: recolor(data, COLORS['red'])[1] for name, data in decoded.items()
                   if name.startswith('frames/')}
    if args.validate_only:
        print(json.dumps({'validated_frames': len(frames), 'reproduced_views': matches,
                          'ownership_mask_pixels': mask_counts}, indent=2))
        return
    products = boards(decoded)
    manifest = {
        'asset': 'Gatewatch Twin Sentry', 'status': 'offline artwork review only',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': sha(SOURCE),
        'scripts': {str(p.relative_to(MOD)): sha(p) for p in
                    (Path(__file__), MOD/'tools/emplacement_visuals.py', MOD/'tools/refine_visuals.py')},
        'renderer': {'blender': '5.2.2 LTS', 'engine': 'Cycles CPU', 'samples': 24, 'seed': 91},
        'contract': {'frame_size': [256, 256], 'scale': .5, 'offset': [0, -14],
                     'ortho_scale': 9.8, 'forward': '-Y', 'rotation_axis': '+Z',
                     'sample_source_facings': FACINGS, 'foundation': 'fixed',
                     'hero_frame_size': [768, 768], 'hero_ortho_scale': 6.6, 'hero_source_facing': 28,
                     'runtime_sequence': None, 'gameplay_footprint': None},
        'frames': frames, 'boards': {p.name: sha(p) for p in products},
        'reference_assets': {str(p.relative_to(MOD)): sha(p) for p in
                             (MOD/'art/environment/ground.png', MOD/'art/motion/tank/body.png',
                              MOD/'art/motion/tank/turret.png', MOD/'art/core-buildings/generator/idle.png')},
        'checks': {'full_canvas_alpha_margin': True, 'eight_distinct_aims_per_state': True,
                   'all_damage_states_differ': True, 'mask_only_recoloring': True,
                   'mask_pixel_counts': mask_counts, 'saved_source_rgba_matches': matches},
        'limitations': ['No in-game evidence or engine palette acceptance',
                        'Ownership boards use illustrative HSV recoloring, not engine PlayerColorShift',
                        'No construction, firing, or operating animation; no runtime packing',
                        'No gameplay, balance, hardware, human, or release acceptance'],
    }
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(f'Validated {len(frames)} renders; built {len(products)} boards; {len(matches)} reproduced views.')


if __name__ == '__main__':
    main()
