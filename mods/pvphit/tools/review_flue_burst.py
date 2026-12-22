"""Validate the fc-flue-burst airburst static review (GitHub #24) and compose offline boards.

Run after tools/flue_burst_visuals.py render --mode review (into art/flue-burst) and --mode verify
(into an isolated directory). Checks: render receipt and renderer provenance, exact inventory,
untrimmed alpha margins, no ownership-mask pixels (effects are never player-coloured), the last key
frame fades out, decoded-RGBA identity with the isolated reproduction, and the preservation
baseline. tools/review_kiln_weapon_fx.py (#26) and tools/review_emplacement.py are imported
unchanged; the #26 receipt/rel helpers are pointed at this asset. Not a runtime packer.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import review_emplacement as r
import review_kiln_weapon_fx as k

MOD = r.MOD
ASSET = 'flue-burst'
ART = MOD / 'art/flue-burst'
SOURCE = MOD / 'art/source/effects/flue-burst.blend'
RENDERERS = ('flue_burst_visuals.py', 'kiln_weapon_fx_visuals.py', 'refine_visuals.py', 'provenance.py')
SPECS = {ASSET: (8, 1, 64, 40)}
KEYS = (0, 1, 3, 5, 7)
HERO = (0, 2)
VERIFY = [(ASSET, 0, 0), (ASSET, 0, 3)]
k.SOURCE, k.RENDERERS, k.SPECS = SOURCE, RENDERERS, SPECS


def validate(verification):
    verification = r.isolated_verification(verification, ART)
    status = json.loads((ART / 'review-status.json').read_text())
    expected = {k.rel(ASSET, 0, s) for s in KEYS} | {k.rel(ASSET, *HERO, True)}
    k.check_receipt(status, len(expected))
    if set(status['outputs']) != expected:
        raise ValueError('Unexpected render receipt')
    found = {str(p.relative_to(ART)) for folder in ('frames', 'heroes') for p in (ART / folder).rglob('*.png')}
    if found != expected:
        raise ValueError('Unexpected frame files: ' + repr(found ^ expected))
    frames, decoded = {}, {}
    for name in sorted(expected):
        data, bounds = r.rgba(ART / name, SPECS[ASSET][2] * (4 if name.startswith('heroes') else 1))
        if k.mask_pixels(data):
            raise ValueError('Ownership-mask coloured pixels in an effect: ' + name)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds, 'alpha_sum': sum(data[3::4])}
    sums = [frames[k.rel(ASSET, 0, s)]['alpha_sum'] for s in KEYS]
    fade = round(sums[-1] / max(sums), 3)
    if fade > .25:
        raise ValueError(f'{ASSET} does not fade out: last/peak alpha {fade}')
    receipt = json.loads((verification / 'verify-status.json').read_text())
    k.check_receipt(receipt, len(VERIFY))
    if receipt['source_sha256'] != status['source_sha256'] or receipt['scripts'] != status['scripts']:
        raise ValueError('Reproduction source/scripts differ')
    matches = []
    for asset, f, s in VERIFY:
        name = k.rel(asset, f, s)
        if r.rgba(verification / name, SPECS[asset][2])[0] != decoded[name]:
            raise ValueError(f'Saved-source RGBA mismatch: {name}')
        matches.append(name)
    return status, frames, matches, fade


def boards():
    products, references = [], {}
    with tempfile.TemporaryDirectory(prefix='flue-burst-review-') as tmp:
        tmp = Path(tmp)
        ground = MOD / 'art/environment/ground.png'
        references['art/environment/ground.png'] = r.sha(ground)
        tiles = {}
        for key, index in (('ash', 0), ('concrete', 4)):
            tiles[key] = tmp / (key + '.png')
            r.run('magick', ground, '-crop', f'24x24+{index*24}+0', '+repage', tiles[key])

        def cell(name, w, h, key='ash'):
            p = tmp / name
            r.run('magick', '-size', f'{w}x{h}', 'tile:' + str(tiles[key]), p)
            return p

        def native(path, size, x=0, y=0, key=None):
            out = tmp / ((key or Path(path).stem) + f'-{x}-{y}.png')
            if not out.exists():
                r.run('magick', path, '-crop', f'{size}x{size}+{x}+{y}', '+repage', '-resize', '50%', out)
            return out

        def reference(path):
            path = MOD / path
            references[str(path.relative_to(MOD))] = r.sha(path)
            return path

        burst = lambda s: native(ART / k.rel(ASSET, 0, s), 64, key=f'burst-{s}')

        # 1. Design review: key frames at in-game size on ash and concrete, 4x close-up.
        overview = ART / 'design-review.png'
        r.label_canvas(overview, 1240, 400, 'KILN AIRBURST fc-flue-burst  (#24, step S)',
                       'Flue Battery Carrier and Flak Stack anti-air hits - original artwork - key frames at in-game'
                       ' size (scale 0.5) - illustrative resize, not the engine')
        for row, key in enumerate(('ash', 'concrete')):
            y = 80 + row*120
            r.paste(overview, cell(f'strip-{key}.png', 5*70 + 10, 70, key), 20, y + 18)
            for col, s in enumerate(KEYS):
                r.paste(overview, burst(s), 30 + col*70, y + 37)
                r.note(overview, f'frame {s}', 33 + col*70, y + 14, 10)
            r.note(overview, f'in-game size on {key}', 20, y + 106, 12)
        hero = tmp / 'hero.png'
        r.run('magick', ART / k.rel(ASSET, *HERO, True), '-background', k.GROUND, '-flatten', hero)
        r.paste(overview, hero, 420, 80)
        r.note(overview, f'frame {HERO[1]} close-up (4x)', 420, 352, 11)
        notes = ['f0 white-hot core flash; f1-2 amber fireball, cyan induction ring snapping out,',
                 'amber fragment sparks thrown in every direction (mid-air, no ground);',
                 'f3-5 ring fades, dark oxide smoke grows; f6-7 smoke thins to nothing.',
                 '64 px canvas (32 px on screen), 8 frames x 40 ms, offset 0,0, 26.1 px/BU.',
                 "Replaces Red Alert's small_explosion_air on FCFlueAA, FCFlueAG and the",
                 "Flak Stack's FCFlakGun (wiring at step G). No ownership colour."]
        for i, text in enumerate(notes):
            r.note(overview, text, 690, 100 + i*22, 12)
        products.append(overview)

        # 2. In context: shooter, muzzle and bursts at true range (24 px per cell) at 1x, and 2x.
        context = ART / 'in-context.png'
        r.label_canvas(context, 1240, 690, 'IN CONTEXT / TRUE RANGE AT IN-GAME SIZE',
                       'Flue range 7c0 (168 px), Flak Stack 8c0 (192 px); two shells per volley - left at 1x,'
                       ' right the Flue panel at 2x - illustrative composite, not an engine capture')
        flue = native(reference('art/flue/frames/04.png'), 128, key='flue')
        flak = native(reference('art/army-expansion-v2/flak/frames/intact/04.png'), 256, key='flak')
        muzzle = native(reference('art/motion-effects/scout-muzzle.png'), 128, 128, 0, key='muzzle')
        target = native(reference('art/aircraft-runtime/skimmer/idle.png'), 128, 0, 0, key='target')

        def scene(name, shooter, sx, sy, size, reach):
            p = cell(name, 300, 260)
            r.paste(p, shooter, sx, sy)
            cx, cy = sx + size//2, sy + size//2
            r.paste(p, muzzle, cx - 32 + 4, cy - 32 - size//4)
            d = round(reach / 2**.5)
            tx, ty = cx + d, cy - d
            r.paste(p, target, tx - 32, ty - 32)
            r.paste(p, burst(1), tx - 16 - 7, ty - 16 + 5)
            r.paste(p, burst(3), tx - 16 + 8, ty - 16 - 4)
            return p
        flue_scene = scene('scene-flue.png', flue, 30, 170, 64, 168)
        flak_scene = scene('scene-flak.png', flak, 10, 120, 128, 192)
        r.paste(context, flue_scene, 20, 80)
        r.note(context, 'Flue Battery Carrier -> illustrative target', 20, 360, 12)
        r.paste(context, flak_scene, 20, 390)
        r.note(context, 'Flak Stack v2 -> illustrative target', 20, 670, 12)
        big = tmp / 'scene-flue-2x.png'
        r.run('magick', flue_scene, '-filter', 'point', '-resize', '200%', big)
        r.paste(context, big, 360, 80)
        r.note(context, 'Flue panel at 2x (frames 1 and 3 of the burst; the Skimmer only stands in for an'
               ' enemy aircraft)', 360, 620, 12)
        products.append(context)
    return products, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    status, frames, matches, fade = validate(args.verification_dir)
    doc = k.preservation(args.baseline)
    products, references = boards()
    manifest = {
        'asset': 'Kiln airburst fc-flue-burst', 'version': 1, 'issue': 24,
        'status': 'offline static artwork review only (gate S)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                           ('review_flue_burst.py', 'review_kiln_weapon_fx.py', 'review_emplacement.py',
                            'provenance.py')},
        'contract': {'specs': {a: dict(zip(('frames', 'facings', 'frame_px', 'tick_ms'), v)) for a, v in SPECS.items()},
                     'scale': .5, 'offset': [0, 0], 'px_per_bu': status['px_per_bu'],
                     'used_by': ['FCFlueAA', 'FCFlueAG', 'FCFlakGun'], 'runtime_sequence': None},
        'frames': frames, 'boards': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'full_canvas_alpha_margin': True, 'no_ownership_mask_pixels': True,
                   'last_over_peak_alpha': fade, 'saved_source_rgba_matches': matches},
        'runtime_changed': False, 'in_game_verified': False,
        'limitations': ['Key frames only; full frame set, GIF and timing are gate A',
                        'Boards are illustrative composites, not engine captures',
                        'The Skimmer is only a stand-in target; AA weapon sounds remain placeholders']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_commit': doc.get('base_commit'), 'preexisting_files_checked': len(doc['files']),
        'changed': [], 'runtime_changed': False}, indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'reproduced': matches, 'fade': fade,
                      'preexisting_files_unchanged': len(doc['files']), 'boards': [p.name for p in products]}))


if __name__ == '__main__':
    main()
