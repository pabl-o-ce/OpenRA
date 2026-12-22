"""Validate the Cinder/Lance weapon-effect animation (GitHub #26, gate A) and write native GIFs.

Run after the S-accepted tools/kiln_weapon_fx_visuals.py render --mode frames into
art/kiln-weapon-fx/animation and again into an isolated reproduction directory.
Checks: render receipt and renderer provenance (same scripts and source as the accepted S review),
exact inventory (72 frames), untrimmed alpha margins, no ownership-mask pixels, every accepted S key
frame reproduced byte-identically (decoded RGBA), no two consecutive frames identical, 32 distinct shot
facings, each animation fades out (last/peak alpha <= .25), full decoded-RGBA identity with the
reproduction, and the preservation baseline. tools/review_kiln_weapon_fx.py and
tools/review_emplacement.py are imported unchanged. Not a runtime packer.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import review_emplacement as r
import review_kiln_weapon_fx as s

MOD = r.MOD
ART = s.ART / 'animation'
SPECS = s.SPECS
LANCE_IMPACT = MOD / 'art/directorate-expansion-runtime/lance/impact.png'


def names():
    return {s.rel(a, f, k) for a, (count, facings, *_) in SPECS.items() for f in range(facings) for k in range(count)}


def validate(reproduction):
    reproduction = r.isolated_verification(reproduction, s.ART)
    accepted = json.loads((s.ART / 'export-manifest.json').read_text())
    status = json.loads((ART / 'frames-status.json').read_text())
    expected = names()
    s.check_receipt(status, len(expected))
    if status['source_sha256'] != accepted['source_sha256'] or status['scripts'] != accepted['renderer_scripts']:
        raise ValueError('Animation not rendered from the S-accepted source and scripts')
    if set(status['outputs']) != expected:
        raise ValueError('Unexpected render receipt')
    found = {str(p.relative_to(ART)) for p in (ART / 'frames').rglob('*.png')}
    if found != expected:
        raise ValueError('Unexpected frame files: ' + repr(found ^ expected))
    decoded, frames = {}, {}
    for name in sorted(expected):
        data, bounds = r.rgba(ART / name, SPECS[name.split('/')[1]][2])
        if s.mask_pixels(data):
            raise ValueError('Ownership-mask coloured pixels in an effect: ' + name)
        decoded[name] = data
        frames[name] = {'sha256': r.sha(ART / name), 'rgba_sha256': hashlib.sha256(data).hexdigest(),
                        'alpha_bounds': bounds, 'alpha_sum': sum(data[3::4])}
    keyframes = [n for n, v in accepted['frames'].items() if n.startswith('frames/')]
    for name in keyframes:
        if frames[name]['rgba_sha256'] != accepted['frames'][name]['rgba_sha256']:
            raise ValueError('Differs from the S-accepted key frame: ' + name)
    fades = {}
    for asset, (count, facings, *_) in SPECS.items():
        if count == 1:
            if len({decoded[s.rel(asset, f, 0)] for f in range(facings)}) != facings:
                raise ValueError('Duplicate shot facings')
            continue
        seq = [s.rel(asset, 0, k) for k in range(count)]
        for a, b in zip(seq, seq[1:]):
            if decoded[a] == decoded[b]:
                raise ValueError(f'Held frame: {a} == {b}')
        sums = [frames[n]['alpha_sum'] for n in seq]
        fades[asset] = round(sums[-1] / max(sums), 3)
        if fades[asset] > .25:
            raise ValueError(f'{asset} does not fade out: {fades[asset]}')
    receipt = json.loads((reproduction / 'frames-status.json').read_text())
    s.check_receipt(receipt, len(expected))
    if receipt['source_sha256'] != status['source_sha256'] or receipt['scripts'] != status['scripts']:
        raise ValueError('Reproduction source/scripts differ')
    for name in sorted(expected):
        if r.rgba(reproduction / name, SPECS[name.split('/')[1]][2])[0] != decoded[name]:
            raise ValueError('Reproduction RGBA mismatch: ' + name)
    return status, frames, fades, len(keyframes)


def gifs():
    products, references = [], {'art/environment/ground.png': r.sha(MOD / 'art/environment/ground.png'),
                                str(LANCE_IMPACT.relative_to(MOD)): r.sha(LANCE_IMPACT)}
    with tempfile.TemporaryDirectory(prefix='kiln-fx-anim-') as tmp:
        tmp = Path(tmp)
        tile = tmp / 'ash.png'
        r.run('magick', MOD / 'art/environment/ground.png', '-crop', '24x24+0+0', '+repage', tile)

        def ground(w, h):
            p = tmp / f'ground-{w}x{h}.png'
            if not p.exists():
                r.run('magick', '-size', f'{w}x{h}', 'tile:' + str(tile), p)
            return p

        def half(path, size, key, x=0, y=0):
            out = tmp / f'{key}.png'
            r.run('magick', path, '-crop', f'{size}x{size}+{x}+{y}', '+repage', '-resize', '50%', out)
            return out

        def gif(name, frames, delay_cs, hold_cs=40, zoom=2):
            """frames: composited PNG paths; written at 2x nearest, loops with a hold on empty ground."""
            out = s.ART / name
            args = ['magick', '-dispose', 'none']
            for p in frames:
                args += ['-delay', str(delay_cs), p]
            args += ['-delay', str(hold_cs), frames[-1] if hold_cs == 0 else frames[0].with_name('blank.png')]
            args += ['-scale', f'{zoom*100}%', '-loop', '0', out]
            r.run(*args)
            products.append(out)

        # Per-effect native GIFs (in-game size, x2 nearest), engine timing.
        for asset, (count, facings, size, ms) in SPECS.items():
            box = size // 2 + 16
            blank = tmp / f'{asset}-blank.png'
            r.run('magick', ground(box, box), blank)
            seq = []
            if count == 1:
                for f in range(facings):
                    p = tmp / f'{asset}-{f:02d}.png'
                    r.run('magick', ground(box, box), half(ART / s.rel(asset, f, 0), size, f'h-{asset}-{f}'),
                          '-geometry', '+8+8', '-composite', p)
                    seq.append(p)
                delay = 8
            else:
                for k in range(count):
                    p = tmp / f'{asset}-{k:02d}.png'
                    r.run('magick', ground(box, box), half(ART / s.rel(asset, 0, k), size, f'h-{asset}-{k}'),
                          '-geometry', '+8+8', '-composite', p)
                    seq.append(p)
                delay = ms // 10
            r.run('cp', blank, seq[0].with_name('blank.png'))
            gif(f'{asset}.gif', seq, delay, 0 if count == 1 else 50)

        # Lance flight: 40 ms engine ticks, slug at 1400 units/tick (24 px per 1024), a trail puff spawned
        # every tick and aged one frame per tick, then the accepted fc-lance-impact (8 frames, 40 ms).
        w, h, x0, y0 = 240, 72, 40, 36
        rng = 6656
        ticks = -(-rng // 1400)
        trail = [half(ART / s.rel('lance-trail', 0, k), 64, f'trail-{k}') for k in range(6)]
        slug = half(ART / s.rel('lance-shot', 8, 0), 128, 'slug-east')  # render facing 8 = +X = east
        impact = [half(LANCE_IMPACT, 128, f'impact-{k}', k*128, 0) for k in range(8)]
        seq, spawned = [], []
        for t in range(ticks + 8 + 6):
            p = tmp / f'flight-{t:02d}.png'
            r.run('cp', ground(w, h), p)
            for born, px in spawned:
                age = t - born
                if 0 <= age < 6:
                    r.paste(p, trail[age], round(px) - 16, y0 - 16)
            if t < ticks:
                px = x0 + min(rng, 1400*(t + 1))*24/1024
                r.paste(p, slug, round(px) - 32, y0 - 32)
                spawned.append((t, px))
            elif t - ticks < 8:
                # Engine draws the impact with the sequence offset 0,-7 at half scale (-3.5 px).
                r.paste(p, impact[t - ticks], round(x0 + rng*24/1024) - 32, y0 - 32 - 4)
            seq.append(p)
        r.run('cp', ground(w, h), seq[0].with_name('blank.png'))
        gif('lance-flight.gif', seq, 4, 60)
    return products, references


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reproduction-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    status, frames, fades, keyframes = validate(args.reproduction_dir)
    doc = s.preservation(args.baseline)
    products, references = gifs()
    manifest = {
        'asset': 'Cinder / Lance weapon effects', 'version': 1, 'issue': 26,
        'status': 'offline animation review only (gate A)',
        'source': str(s.SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                           ('review_kiln_weapon_fx_animation.py', 'review_kiln_weapon_fx.py',
                            'review_emplacement.py', 'provenance.py')},
        'contract': {a: dict(zip(('frames', 'facings', 'frame_px', 'tick_ms'), v)) for a, v in SPECS.items()},
        'frames': frames, 'gifs': {p.name: r.sha(p) for p in products}, 'reference_assets': references,
        'checks': {'frame_count': len(frames), 'accepted_keyframes_identical': keyframes,
                   'no_held_frames': True, 'distinct_shot_facings': 32, 'no_ownership_mask_pixels': True,
                   'last_over_peak_alpha': fades, 'full_reproduction_rgba_identical': len(frames)},
        'runtime_changed': False, 'in_game_verified': False,
        'limitations': ['GIFs are illustrative composites at 2x nearest, not engine captures',
                        'Trail spacing assumes Bullet Speed 1400 and TrailInterval 1 (proposed, not wired)',
                        'Weapon sounds remain placeholders (milestone 4, step S4)']}
    (ART / 'animation-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 'accepted_keyframes_identical': keyframes, 'fades': fades,
                      'reproduced': len(frames), 'preexisting_files_unchanged': len(doc['files']),
                      'gifs': [p.name for p in products]}))


if __name__ == '__main__':
    main()
