"""Validate the fc-sagger-death death burst static review (GitHub #25 follow-up) and compose offline boards.

Run after tools/sagger_death_visuals.py render --mode review (into art/sagger-death) and --mode verify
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
ASSET = 'sagger-death'
ART = MOD / 'art/sagger-death'
SOURCE = MOD / 'art/source/effects/sagger-death.blend'
RENDERERS = ('sagger_death_visuals.py', 'kiln_weapon_fx_visuals.py', 'refine_visuals.py', 'provenance.py')
SPECS = {ASSET: (12, 1, 128, 80)}
KEYS = (0, 2, 4, 6, 8, 11)
HERO = (0, 4)
VERIFY = [(ASSET, 0, 2), (ASSET, 0, 6)]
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
    with tempfile.TemporaryDirectory(prefix='sagger-death-review-') as tmp:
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

        death = lambda s: native(ART / k.rel(ASSET, 0, s), 128, key=f'death-{s}')

        # 1. Design review: key frames at in-game size on ash and concrete, 4x close-up.
        overview = ART / 'design-review.png'
        r.label_canvas(overview, 1240, 440, 'KILN DEATH BURST fc-sagger-death  (#25 follow-up, step S)',
                       'Sagger Troop Carrier "hull breach" - original artwork - key frames at in-game'
                       ' size (scale 0.5) - illustrative resize, not the engine')
        for row, key in enumerate(('ash', 'concrete')):
            y = 80 + row*140
            r.paste(overview, cell(f'strip-{key}.png', 6*74 + 10, 74, key), 20, y + 18)
            for col, s in enumerate(KEYS):
                r.paste(overview, death(s), 25 + col*74, y + 23)
                r.note(overview, f'frame {s}', 33 + col*74, y + 14, 10)
            r.note(overview, f'in-game size on {key}', 20, y + 110, 12)
        hero = tmp / 'hero.png'
        r.run('magick', ART / k.rel(ASSET, *HERO, True), '-background', k.GROUND, '-flatten', '-resize', '50%', hero)
        r.paste(overview, hero, 490, 80)
        r.note(overview, f'frame {HERO[1]} close-up (2x)', 490, 346, 11)
        notes = ['f0-2 white-hot flash inside the hull, light escaping at the seams, scorch;',
                 'f1-8 six ceramic / rust roof plates and iron pieces thrown up and outward,',
                 'tumbling and falling back to the ground;',
                 'f2-7 one amber fireball rising through the open roof, cooling to rust;',
                 'f4-11 a single column of dark smoke with a few embers, fades to nothing.',
                 '128 px canvas (64 px on screen), 12 frames x 80 ms, offset 0,0, 26.1 px/BU,',
                 'the same contract as the other vehicle deaths. The Slag Hauler sound stays.',
                 'Replaces the borrowed fc-hauler-death. Same for every direction. No ownership colour.']
        for i, text in enumerate(notes):
            r.note(overview, text, 770, 100 + i*22, 12)
        products.append(overview)

        # 2. In context: the burst over the Sagger wreck at in-game size, 1x and 2x.
        context = ART / 'in-context.png'
        r.label_canvas(context, 1320, 400, 'IN CONTEXT / OVER THE SAGGER WRECK AT IN-GAME SIZE',
                       'Sagger (step S frame, facing 4), then the death frames over its wreck - 1x top,'
                       ' 2x bottom - illustrative composite, not an engine capture')
        unit = native(reference('art/sagger/frames/04.png'), 128, key='unit')
        wreck = native(reference('art/sagger-runtime/wreck.png'), 128, 4*128, 0, key='wreck')
        # The engine draws the Sagger at Offset 0,-7 (sprite px, scale 0.5) and the burst at 0,0.
        strip = cell('context-strip.png', 8*80, 80)
        r.paste(strip, unit, 8, 5)
        for col, s in enumerate(KEYS):
            r.paste(strip, wreck, 88 + col*80, 5)
            r.paste(strip, death(s), 88 + col*80, 8)
        r.paste(strip, wreck, 88 + len(KEYS)*80, 5)
        r.paste(context, strip, 20, 80)
        r.note(context, 'unit, then frames ' + ', '.join(map(str, KEYS)) + ' over the wreck, then the wreck', 20, 166, 12)
        big = tmp / 'context-2x.png'
        r.run('magick', strip, '-filter', 'point', '-resize', '200%', big)
        r.paste(context, big, 20, 190)
        products.append(context)

        # 3. Borrowed vs new: fc-hauler-death (G placeholder) against fc-sagger-death, same frames.
        compare = ART / 'borrowed-vs-new.png'
        r.label_canvas(compare, 1240, 300, 'BORROWED vs NEW DEATH BURST (in-game size)',
                       'top: fc-hauler-death (placeholder used at step G) - bottom: fc-sagger-death - same frame'
                       ' numbers, 12 x 80 ms each')
        hauler = reference('art/motion-effects/hauler-death.png')
        top = cell('cmp-top.png', 6*80, 80)
        bottom = cell('cmp-bottom.png', 6*80, 80)
        for col, s in enumerate(KEYS):
            r.paste(top, native(hauler, 128, (s % 8)*128, (s // 8)*128, key=f'hauler-{s}'), 8 + col*80, 8)
            r.paste(bottom, death(s), 8 + col*80, 8)
        r.paste(compare, top, 20, 80)
        r.paste(compare, bottom, 20, 180)
        r.note(compare, 'frames ' + ', '.join(map(str, KEYS)), 520, 120, 12)
        products.append(compare)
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
        'asset': 'Kiln death burst fc-sagger-death', 'version': 1, 'issue': 25,
        'status': 'offline static artwork review only (gate S)',
        'source': str(SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                           ('review_sagger_death.py', 'review_kiln_weapon_fx.py', 'review_emplacement.py',
                            'provenance.py')},
        'contract': {'specs': {a: dict(zip(('frames', 'facings', 'frame_px', 'tick_ms'), v)) for a, v in SPECS.items()},
                     'scale': .5, 'offset': [0, 0], 'px_per_bu': status['px_per_bu'],
                     'used_by': ['FCSaggerDeath'], 'runtime_sequence': None},
        'frames': frames, 'boards': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'full_canvas_alpha_margin': True, 'no_ownership_mask_pixels': True,
                   'last_over_peak_alpha': fade, 'saved_source_rgba_matches': matches},
        'runtime_changed': False, 'in_game_verified': False,
        'limitations': ['Key frames only; full frame set, GIF and timing are gate A',
                        'Boards are illustrative composites, not engine captures',
                        'Sound stays the Slag Hauler\'s; runtime wiring is step G']}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_commit': doc.get('base_commit'), 'preexisting_files_checked': len(doc['files']),
        'changed': [], 'runtime_changed': False}, indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'reproduced': matches, 'fade': fade,
                      'preexisting_files_unchanged': len(doc['files']), 'boards': [p.name for p in products]}))


if __name__ == '__main__':
    main()
