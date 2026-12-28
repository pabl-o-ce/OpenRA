"""Validate the fc-sagger-death animation (GitHub #25 follow-up, gate A) and write native GIFs.

Run after the S-accepted tools/sagger_death_visuals.py render --mode frames into
art/sagger-death/animation and again into an isolated reproduction directory.
The checks are the #26 gate-A checks, run by tools/review_kiln_weapon_fx_animation.validate()
imported unchanged, with its module globals pointed at this asset (through tools/review_sagger_death.py,
also unchanged): receipt and renderer provenance identical to the S-accepted review, exact inventory
(12 frames), untrimmed alpha margins, no ownership-mask pixels, every S key frame byte-identical
(decoded RGBA), no held frames, fade-out (last/peak alpha <= .25), full reproduction identity.
Then the preservation baseline. GIFs are written here (the #26 GIF code is Lance-specific).
"""
import argparse
import json
from pathlib import Path
import tempfile

import review_emplacement as r
import review_sagger_death as fb
import review_kiln_weapon_fx as k
import review_kiln_weapon_fx_animation as a

MOD = r.MOD
k.ART = fb.ART
a.ART = fb.ART / 'animation'
a.SPECS = fb.SPECS
ART = a.ART
COUNT, _, SIZE, TICK_MS = fb.SPECS[fb.ASSET]


def gifs():
    products = []
    with tempfile.TemporaryDirectory(prefix='sagger-death-gif-') as tmp:
        tmp = Path(tmp)
        tile = tmp / 'ash.png'
        r.run('magick', MOD / 'art/environment/ground.png', '-crop', '24x24+0+0', '+repage', tile)
        for zoom, name in ((1, 'sagger-death.gif'), (4, 'sagger-death-4x.gif')):
            frames = []
            for step in range(COUNT):
                p = tmp / f'{zoom}-{step}.png'
                r.run('magick', '-size', '80x80', 'tile:' + str(tile),
                      '(', ART / k.rel(fb.ASSET, 0, step), '-resize', '50%', ')',
                      '-gravity', 'center', '-compose', 'over', '-composite',
                      '-filter', 'point', '-resize', f'{zoom*100}%', p)
                frames.append(p)
            blank = tmp / f'{zoom}-blank.png'
            r.run('magick', '-size', '80x80', 'tile:' + str(tile), '-filter', 'point', '-resize', f'{zoom*100}%', blank)
            args = ['magick', '-loop', '0', '-dispose', 'previous']
            for p in frames:
                args += ['-delay', str(TICK_MS // 10), p]
            args += ['-delay', '50', blank]
            out = ART / name
            r.run(*args, out)
            products.append(out)
    return products


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    status, frames, fades, keyframes = a.validate(args.verification_dir)
    doc = k.preservation(args.baseline)
    products = gifs()
    manifest = {
        'asset': 'Kiln death burst fc-sagger-death', 'version': 1, 'issue': 25,
        'status': 'offline animation review only (gate A)',
        'source': str(fb.SOURCE.relative_to(MOD)), 'source_sha256': status['source_sha256'],
        'renderer_scripts': status['scripts'], 'blender': status['blender'],
        'review_scripts': {n: r.sha(MOD / 'tools' / n) for n in
                           ('review_sagger_death_animation.py', 'review_sagger_death.py', 'review_kiln_weapon_fx.py',
                            'review_kiln_weapon_fx_animation.py', 'review_emplacement.py', 'provenance.py')},
        'contract': {'frames': COUNT, 'frame_px': SIZE, 'tick_ms': TICK_MS, 'scale': .5, 'offset': [0, 0],
                     'used_by': ['FCSaggerDeath'], 'runtime_sequence': None},
        'frames': frames, 'gifs': {p.name: r.sha(p) for p in products},
        'checks': {'s_key_frames_identical': keyframes, 'no_held_frames': True, 'fades': fades,
                   'no_ownership_mask_pixels': True, 'reproduction_rgba_identical': True},
        'runtime_changed': False, 'in_game_verified': False}
    (ART / 'export-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ART / 'preservation.json').write_text(json.dumps({
        'baseline': str(args.baseline), 'baseline_sha256': r.sha(args.baseline),
        'baseline_commit': doc.get('base_commit'), 'preexisting_files_checked': len(doc['files']),
        'changed': [], 'runtime_changed': False}, indent=2) + '\n')
    print(json.dumps({'validated_frames': len(frames), 's_key_frames_identical': keyframes, 'fades': fades,
                      'preexisting_files_unchanged': len(doc['files']), 'gifs': [p.name for p in products]}))


if __name__ == '__main__':
    main()
