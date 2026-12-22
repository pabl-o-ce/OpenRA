"""Validate the Cinder/Lance weapon-effect static review (GitHub #26, gate S) and compose offline boards.

Run after tools/kiln_weapon_fx_visuals.py render --mode review (into art/kiln-weapon-fx) and
--mode verify (into an isolated directory). Checks: render receipt and renderer provenance, exact
inventory, untrimmed alpha margins, eight distinct shot facings, no ownership-mask pixels (effects
are never player-coloured), the last key frame fades out, decoded-RGBA identity with the isolated
reproduction, and the preservation baseline. Helpers come from tools/review_emplacement.py,
imported unchanged. Not a runtime packer.
"""
import argparse
import colorsys
import hashlib
import json
from pathlib import Path
import tempfile

import provenance
import review_emplacement as r

MOD = r.MOD
ART = MOD / 'art/kiln-weapon-fx'
SOURCE = MOD / 'art/source/effects/kiln-weapon-fx.blend'
RENDERERS = ('kiln_weapon_fx_visuals.py', 'refine_visuals.py', 'provenance.py')
SPECS = {'cinder-impact': (10, 1, 128, 60), 'lance-shot': (1, 32, 128, 40), 'lance-trail': (6, 1, 64, 40),
         'cinder-death': (12, 1, 128, 80), 'lance-death': (12, 1, 128, 80)}
REVIEW = {'cinder-impact': [(0, k) for k in (0, 2, 4, 6, 9)],
          'lance-shot': [(f, 0) for f in range(0, 32, 4)],
          'lance-trail': [(0, k) for k in (0, 2, 5)],
          'cinder-death': [(0, k) for k in (0, 3, 6, 9, 11)],
          'lance-death': [(0, k) for k in (0, 2, 5, 8, 11)]}
HERO = {'cinder-impact': (0, 3), 'lance-shot': (28, 0), 'lance-trail': (0, 1),
        'cinder-death': (0, 3), 'lance-death': (0, 2)}
VERIFY = [('cinder-impact', 0, 4), ('lance-shot', 8, 0), ('lance-death', 0, 2)]
GROUND = '#5a5444'


def rel(asset, facing, step, hero=False):
    return f"{'heroes' if hero else 'frames'}/{asset}/{facing*SPECS[asset][0] + step:03d}.png"


def check_receipt(status, total):
    if status.get('running') or status.get('error') or status.get('done') != total or status.get('total') != total:
        raise ValueError('Render batch incomplete')
    if status['source_sha256'] != r.sha(SOURCE):
        raise ValueError('Source changed since rendering')
    if set(status['scripts']) != set(RENDERERS):
        raise ValueError('Unexpected renderer dependency set')
    for name, digest in status['scripts'].items():
        if not provenance.accepted(name, digest):
            raise ValueError('Renderer changed since rendering: ' + name)


def mask_pixels(data):
    """Visible pixels in the ownership mask hue band; effects must have none.

    Near-transparent (alpha < 32), near-black (value <= .12) or near-grey (saturation <= .3)
    denoiser speckle is not a mask; the team green is strongly saturated.
    """
    count = 0
    for i in range(0, len(data), 4):
        if data[i+3] >= 32:
            h, s, v = colorsys.rgb_to_hsv(*(c/255 for c in data[i:i+3]))
            count += .27 <= h <= .42 and s > .3 and v > .12
    return count


def validate(verification):
    verification = r.isolated_verification(verification, ART)
    status = json.loads((ART / 'review-status.json').read_text())
    expected = {rel(a, f, k) for a, keys in REVIEW.items() for f, k in keys} | \
               {rel(a, f, k, True) for a, (f, k) in HERO.items()}
    check_receipt(status, len(expected))
    if set(status['outputs']) != expected:
        raise ValueError('Unexpected render receipt')
    found = {str(p.relative_to(ART)) for folder in ('frames', 'heroes') for p in (ART / folder).rglob('*.png')}
    if found != expected:
        raise ValueError('Unexpected frame files: ' + repr(found ^ expected))
    frames, decoded = {}, {}
    for name in sorted(expected):
        size = SPECS[name.split('/')[1]][2] * (4 if name.startswith('heroes') else 1)
        data, bounds = r.rgba(ART / name, size)
        if mask_pixels(data):
            raise ValueError('Ownership-mask coloured pixels in an effect: ' + name)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds, 'alpha_sum': sum(data[3::4])}
    if len({decoded[rel('lance-shot', f, 0)] for f, _ in REVIEW['lance-shot']}) != 8:
        raise ValueError('Duplicate shot facings')
    fades = {}
    for asset, keys in REVIEW.items():
        if SPECS[asset][0] == 1:
            continue
        sums = [frames[rel(asset, f, k)]['alpha_sum'] for f, k in keys]
        fades[asset] = round(sums[-1] / max(sums), 3)
        if fades[asset] > .25:
            raise ValueError(f'{asset} does not fade out: last/peak alpha {fades[asset]}')
    receipt = json.loads((verification / 'verify-status.json').read_text())
    check_receipt(receipt, len(VERIFY))
    if receipt['source_sha256'] != status['source_sha256'] or receipt['scripts'] != status['scripts']:
        raise ValueError('Reproduction source/scripts differ')
    matches = []
    for asset, f, k in VERIFY:
        name = rel(asset, f, k)
        if r.rgba(verification / name, SPECS[asset][2])[0] != decoded[name]:
            raise ValueError(f'Saved-source RGBA mismatch: {name}')
        matches.append(name)
    return status, frames, matches, fades


def preservation(baseline):
    doc = json.loads(baseline.read_text())
    altered = [n for n, h in doc['files'].items() if not (MOD / n).is_file() or r.sha(MOD / n) != h]
    if altered:
        raise ValueError('Preexisting files changed: ' + repr(altered))
    return doc


def boards():
    products, references = [], {}
    with tempfile.TemporaryDirectory(prefix='kiln-fx-review-') as tmp:
        tmp = Path(tmp)
        ground = MOD / 'art/environment/ground.png'
        references['art/environment/ground.png'] = r.sha(ground)
        tile = tmp / 'ash.png'
        r.run('magick', ground, '-crop', '24x24+0+0', '+repage', tile)

        def cell(name, w, h):
            p = tmp / name
            r.run('magick', '-size', f'{w}x{h}', 'tile:' + str(tile), p)
            return p

        def native(path, size, x=0, y=0, key=None):
            """One frame cropped from a sheet (or a whole frame file), at in-game size (scale 0.5)."""
            out = tmp / ((key or Path(path).stem) + f'-{x}-{y}.png')
            if not out.exists():
                r.run('magick', path, '-crop', f'{size}x{size}+{x}+{y}', '+repage', '-resize', '50%', out)
            return out

        def sheet(path, size, index, per_row=None):
            path = MOD / path
            references[str(path.relative_to(MOD))] = r.sha(path)
            per_row = per_row or 1024 // size
            return native(path, size, (index % per_row)*size, (index // per_row)*size, path.parent.name + path.stem)

        ours = lambda name: native(ART / name, SPECS[name.split('/')[1]][2], key=name.replace('/', '-')[:-4])

        # 1. Design review: key frames at in-game size on ash, plus the 4x close-ups.
        overview = ART / 'design-review.png'
        r.label_canvas(overview, 1240, 780, 'CINDER / LANCE WEAPON EFFECTS  (#26, step S)',
                       'Kiln Directorate - original artwork - static key frames at in-game size (scale 0.5) on ash'
                       ' - illustrative resize, not the engine')
        labels = {'cinder-impact': 'Cinder impact  vapor burst + scorch  128 px  10 f  60 ms',
                  'lance-shot': 'Lance shot  cyan induction slug  128 px  32 facings',
                  'lance-trail': 'Lance trail  ionised puff  64 px  6 f  40 ms',
                  'cinder-death': 'Cinder death  vapor tank rupture  128 px  12 f  80 ms',
                  'lance-death': 'Lance death  coil discharge then iron fire  128 px  12 f  80 ms'}
        for row, (asset, keys) in enumerate(REVIEW.items()):
            y = 80 + row*138
            strip = cell(f'strip-{asset}.png', 8*74 + 10, 84)
            r.paste(overview, strip, 20, y + 18)
            for col, (f, k) in enumerate(keys):
                item = ours(rel(asset, f, k))
                off = 10 if SPECS[asset][2] == 128 else 26
                r.paste(overview, item, 25 + col*74, y + 28 + off - 10)
                r.note(overview, f'facing {f}' if asset == 'lance-shot' else f'frame {k}', 28 + col*74, y + 14, 10)
            r.note(overview, labels[asset], 20, y + 118, 13)
            hero = tmp / f'hero-{asset}.png'
            r.run('magick', ART / rel(asset, *HERO[asset], True), '-trim', '+repage', '-resize', '230x118>',
                  '-gravity', 'center', '-background', GROUND, '-extent', '240x124', hero)
            r.paste(overview, hero, 640 + (row % 2)*290, 80 + (row // 2)*150 if row < 4 else 380)
        heroes = list(HERO)
        for i, asset in enumerate(heroes):
            r.note(overview, f'{asset} close-up (4x)', 640 + (i % 2)*290, 216 + (i // 2)*150 if i < 4 else 516, 11)
        notes = ['Cinder impact: white-amber flash, steam rolling out and greying, oxide embers, a short scorch',
                 'ring that cools and fades. Lance shot: iron dart, white-hot tip, cyan sheath and rear glow.',
                 'Lance trail: one cyan puff per tick behind the slug (TrailInterval 1 proposed).',
                 'Deaths: Cinder vents its vapor tanks (amber flare, steam blast, ceramic and rust shards);',
                 'Lance discharges its coils (cyan arc ring and crackle), then burns as iron fire.',
                 'All centred on the engine position, offset 0,0, vehicle world scale (26.1 px/BU).',
                 'Muzzles stay in the accepted Cinder fire / Lance attack animations; wrecks unchanged.']
        for i, text in enumerate(notes):
            r.note(overview, text, 640, 560 + i*20, 12)
        products.append(overview)

        # 2. In context: shooter, projectile path and target at true engine distances (24 px per cell).
        context = ART / 'in-context.png'
        r.label_canvas(context, 1240, 730, 'IN CONTEXT / TRUE RANGE AT IN-GAME SIZE',
                       'Cinder range 3c0 (72 px), Lance range 6c512 (156 px), trail every 1400 units (~33 px)'
                       ' - left at 1x, right at 2x - illustrative composite, not an engine capture')
        panel = cell('panel.png', 300, 200)
        cinder_fire = sheet('art/directorate-expansion-runtime/cinder/fire.png', 128, 8*12 + 5)
        lance_attack = sheet('art/directorate-expansion-runtime/lance/attack.png', 128, 8*20 + 13)
        lance_impact = sheet('art/directorate-expansion-runtime/lance/impact.png', 128, 2)
        cinder_wreck = sheet('art/directorate-expansion-runtime/cinder/wreck.png', 128, 8)
        lance_wreck = sheet('art/directorate-expansion-runtime/lance/wreck.png', 128, 8)
        scenes = []
        a = tmp / 'scene-cinder.png'
        r.run('magick', panel, a)
        r.paste(a, cinder_fire, 40, 40)
        r.paste(a, ours(rel('cinder-impact', 0, 4)), 40 + 72, 40)
        scenes.append((a, 'Cinder firing east: impact frame 4 at 3c0'))
        bl = tmp / 'scene-lance.png'
        r.run('magick', panel, bl)
        r.paste(bl, lance_attack, 0, 60)
        shot = ours(rel('lance-shot', 8, 0))
        for i, k in enumerate((5, 5, 2, 2, 0)):  # key frames only at gate S
            r.paste(bl, ours(rel('lance-trail', 0, k)), 52 + i*24, 76)
        r.paste(bl, shot, 150, 60)
        r.paste(bl, lance_impact, 0 + 156, 60)
        scenes.append((bl, 'Lance east: slug with trail, impact at 6c512'))
        c = tmp / 'scene-death.png'
        r.run('magick', panel, c)
        r.paste(c, cinder_wreck, 20, 50)
        r.paste(c, ours(rel('cinder-death', 0, 3)), 20, 50)
        r.paste(c, lance_wreck, 160, 50)
        r.paste(c, ours(rel('lance-death', 0, 2)), 160, 50)
        scenes.append((c, 'Deaths over their wrecks: Cinder f3, Lance f2'))
        for i, (p, label) in enumerate(scenes):
            y = 70 + i*215
            crop = tmp / f'crop-{i}.png'
            r.run('magick', p, '-crop', '300x100+0+30', '+repage', crop)
            r.paste(context, crop, 20, y)
            big = tmp / f'big-{i}.png'
            r.run('magick', crop, '-scale', '200%', big)
            r.paste(context, big, 360, y)
            r.note(context, label, 20, y + 120, 12)
        products.append(context)

        # 3. Borrowed placeholders vs the new art, same frames, same size.
        compare = ART / 'borrowed-vs-new.png'
        r.label_canvas(compare, 1000, 560, 'BORROWED PLACEHOLDER vs NEW',
                       'Top of each pair: what the units use today - bottom: the #26 candidate - in-game size, x2 nearest')
        pairs = [('fc-scout-impact -> Cinder impact',
                  [sheet('art/motion-effects/scout-impact.png', 128, k) for k in (0, 2, 4, 6, 9)],
                  [ours(rel('cinder-impact', 0, k)) for k in (0, 2, 4, 6, 9)]),
                 ('fc-tank-shot -> Lance shot',
                  [sheet('art/motion-effects/tank-shot.png', 128, f) for f in (0, 4, 8, 12, 16)],
                  [ours(rel('lance-shot', f, 0)) for f in (0, 4, 8, 12, 16)]),
                 ('fc-tank-death -> Cinder death',
                  [sheet('art/motion-effects/tank-death.png', 128, k) for k in (0, 3, 6, 9, 11)],
                  [ours(rel('cinder-death', 0, k)) for k in (0, 3, 6, 9, 11)]),
                 ('fc-tank-death -> Lance death',
                  [sheet('art/motion-effects/tank-death.png', 128, k) for k in (0, 2, 5, 8, 11)],
                  [ours(rel('lance-death', 0, k)) for k in (0, 2, 5, 8, 11)])]
        for i, (label, old, new) in enumerate(pairs):
            x0, y0 = 20 + (i % 2)*490, 70 + (i // 2)*240
            strip = cell(f'pair-{i}.png', 5*64, 128)
            for j, (o, n) in enumerate(zip(old, new)):
                r.paste(strip, o, j*64, 0)
                r.paste(strip, n, j*64, 64)
            r.run('magick', strip, '-scale', '140%', strip)
            r.paste(compare, strip, x0, y0)
            r.note(compare, label, x0, y0 + 200, 13)
        products.append(compare)
    return products, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    status, frames, matches, fades = validate(args.verification_dir)
    doc = preservation(args.baseline)
    products, references = boards()
    manifest = {
        'asset': 'Cinder / Lance weapon effects', 'version': 1, 'issue': 26,
        'status': 'offline static artwork review only (gate S)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                           ('review_kiln_weapon_fx.py', 'review_emplacement.py', 'provenance.py')},
        'contract': {'specs': {a: dict(zip(('frames', 'facings', 'frame_px', 'tick_ms'), v)) for a, v in SPECS.items()},
                     'scale': .5, 'offset': [0, 0], 'px_per_bu': status['px_per_bu'], 'forward': '-Y',
                     'classic_facings': False, 'runtime_sequence': None},
        'frames': frames, 'boards': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'full_canvas_alpha_margin': True, 'eight_distinct_shot_facings': True,
                   'no_ownership_mask_pixels': True, 'last_over_peak_alpha': fades,
                   'saved_source_rgba_matches': matches},
        'runtime_changed': False, 'in_game_verified': False,
        'limitations': ['Key frames only; full frame sets, GIFs and timing are gate A',
                        'Boards are illustrative composites, not engine captures',
                        'Weapon sounds remain placeholders (milestone 4, step S4)']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline / 'baseline.json'
                                                                    if args.baseline.is_dir() else args.baseline),
        'baseline_commit': doc.get('base_commit'), 'preexisting_files_checked': len(doc['files']),
        'changed': [], 'runtime_changed': False}, indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'reproduced': matches, 'fades': fades,
                      'preexisting_files_unchanged': len(doc['files']), 'boards': [p.name for p in products]}))


if __name__ == '__main__':
    main()
