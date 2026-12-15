"""Infantry Phase 2: validate the offline Line Trooper animation and compose native-size reviews.

  python3 tools/review_infantry_animation.py --verification-dir VERIFY_DIR --baseline BASELINE_JSON

Reads the render in art/army-expansion-infantry-animation/trooper (frames/ + render-status.json),
writes boards, GIFs, the 64x48 icon, export-manifest.json and preservation.json there. Uses the
standard library, ImageMagick and the accepted review helpers (imported unchanged). Not a runtime
packer; ownership colours use the offline HSV mask helper, not PlayerColorShift.
"""
from pathlib import Path
import argparse
import hashlib
import json
import tempfile

import review_emplacement as r
import review_infantry_sizing as sizing

MOD = r.MOD
ART = MOD/'art/army-expansion-infantry-animation/trooper'
SOURCE = MOD/'art/source/army-expansion-infantry/trooper-animated.blend'
STATIC = MOD/'art/source/army-expansion-infantry/trooper.blend'
PHASE1_REST = MOD/'.work/infantry-design-20261203/render-r2/trooper/rest'
FRAME, ICON_RENDER = 64, 192
DEATHS = ('die1', 'die2', 'die3', 'die-crushed')
DEATH_TITLES = {'die1': 'Shot / explosion', 'die2': 'Burned', 'die3': 'Electrocuted', 'die-crushed': 'Crushed'}


def path(clip, facing, step):
    return f'frames/{clip}/{facing}/{step:02d}.png'


def expected(clips):
    out = {path(c, f, k) for c, v in clips.items() for f in v['facings'] for k in range(v['length'])}
    return out | {'icon-render.png'}


def portrait(path):
    """The icon render is a head-and-shoulders crop: it runs off the bottom edge on purpose, so it
    is decoded without the 2 px margin rule that every 64 px frame must meet."""
    d = r.run('magick', path, '-depth', '8', 'RGBA:-')
    if len(d) != ICON_RENDER*ICON_RENDER*4 or not any(d[3::4]):
        raise ValueError('Unexpected icon render: '+str(path))
    return d, None


def _has_mask(data):
    try:
        r.recolor(data, r.COLORS['red'])
        return True
    except ValueError:
        return False


def bright(data):
    """Muzzle-flash pixels: hot yellow-white, unlike the orange work lamp or the pale ceramic."""
    return sum(1 for i in range(0, len(data), 4)
               if data[i+3] > 128 and data[i] > 235 and data[i+1] > 190 and data[i+2] > 110)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    # Checked before anything is read or written: the boards below write into ART.
    r.isolated_verification(args.verification_dir, ART)

    receipt = json.loads((ART/'render-status.json').read_text())
    clips = receipt['clips']
    if not sizing.receipt_ok(receipt, len(expected(clips))) or set(receipt['outputs']) != expected(clips):
        raise ValueError('Incomplete or unexpected render batch')
    if receipt['source_sha256'] != r.sha(SOURCE) or receipt['static_source_sha256'] != r.sha(STATIC):
        raise ValueError('Animated or static source changed since rendering')
    for name, digest in receipt['scripts'].items():
        if r.sha(MOD/'tools'/name) != digest:
            raise ValueError('Renderer dependency changed: '+name)

    data, frames, masks = {}, {}, {}
    for name in sorted(expected(clips)):
        # Every 64 px frame must keep the 2 px margin (r.rgba raises otherwise).
        d, bounds = portrait(ART/name) if name == 'icon-render.png' else r.rgba(ART/name, FRAME)
        data[name] = d
        frames[name] = {'sha256': r.sha(ART/name), 'rgba_sha256': hashlib.sha256(d).hexdigest(),
                        'alpha_bounds': bounds}
        clip = name.split('/')[1] if name.startswith('frames/') else None
        if clip and clip not in DEATHS:
            masks[name] = r.recolor(d, r.COLORS['red'])[1]   # raises if the ownership mask is missing

    checks = {}
    # The animated rest must be the accepted Phase 1 still, pixel for pixel.
    checks['stand_matches_phase1'] = all(data[path('stand', f, 0)] == r.rgba(PHASE1_REST/f'{f}.png', FRAME)[0]
                                         for f in range(8))
    if not checks['stand_matches_phase1']:
        raise ValueError('Animated stand differs from the accepted Phase 1 rest renders')
    for f in range(8):
        steps = [data[path('run', f, k)] for k in range(clips['run']['length'])]
        if len(set(steps)) != len(steps):
            raise ValueError(f'Run frames repeat at facing {f}')
        if data[path('shoot', f, clips['shoot']['length']-1)] != data[path('stand', f, 0)]:
            raise ValueError(f'Shoot does not end on rest at facing {f}')
    for idle in ('idle1', 'idle2'):
        n = clips[idle]['length']
        if data[path(idle, 0, 0)] != data[path('stand', 0, 0)] or data[path(idle, 0, n-1)] != data[path('stand', 0, 0)]:
            raise ValueError(idle+' does not start and end on rest')
        if len({data[path(idle, 0, k)] for k in range(n)}) < n//2:
            raise ValueError(idle+' barely moves')
    flash_steps = set(receipt['flash_steps'])
    flash = {}
    for f in range(8):
        counts = [bright(data[path('shoot', f, k)]) for k in range(clips['shoot']['length'])]
        flash[str(f)] = {'flash_pixels_by_step': counts,
                         'visible': min(counts[k] for k in flash_steps) >
                                    max(c for k, c in enumerate(counts) if k not in flash_steps)}
    checks['flash_visible_facings'] = sum(v['visible'] for v in flash.values())
    if not checks['flash_visible_facings']:
        raise ValueError('Muzzle flash not found on firing frames')
    stand_h = frames[path('stand', 0, 0)]['alpha_bounds']
    stand_h = stand_h[3]-stand_h[1]
    collapse = {}
    for clip in DEATHS:
        last = frames[path(clip, 0, clips[clip]['length']-1)]['alpha_bounds']
        collapse[clip] = round((last[3]-last[1])/stand_h, 2)
        if collapse[clip] > .7:
            raise ValueError(clip+' does not end collapsed')
    checks['death_end_height_vs_stand'] = collapse

    verify = json.loads((args.verification_dir/'render-status.json').read_text())
    if not verify['verify'] or verify['running'] or verify['error'] or verify['done'] != verify['total']:
        raise ValueError('Incomplete saved-source reproduction')
    if any(verify[k] != receipt[k] for k in ('source_sha256', 'static_source_sha256', 'scripts', 'clips', 'anchor_px')):
        raise ValueError('Verification inputs differ')
    reproduced = []
    for name in verify['outputs']:
        fresh = portrait if name == 'icon-render.png' else (lambda q: r.rgba(q, FRAME))
        if fresh(args.verification_dir/name)[0] != data[name]:
            raise ValueError('Saved-source render differs: '+name)
        reproduced.append(name)

    icon = ART/'icon.png'   # the expansion-vehicle cameo recipe (pack_expansion_vehicles.icon)
    r.run('magick', ART/'icon-render.png', '-trim', '+repage', '-resize', '60x44', '-gravity', 'center',
          '-background', '#20272c', '-extent', '64x48', 'PNG32:'+str(icon))

    reference_inputs = {'art/environment/ground.png': r.sha(MOD/'art/environment/ground.png')}
    products = [icon]
    with tempfile.TemporaryDirectory(prefix='infantry-anim-') as temporary:
        tmp = Path(temporary)
        tiles = []
        for index in (0, 4):
            tile = tmp/f'ground-{index}.png'
            r.run('magick', MOD/'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            tiles.append(tile)

        def native(name, rgb=r.COLORS['red'], key='n'):
            d = data[name]
            if rgb:
                try:
                    d, _ = r.recolor(d, rgb)
                except ValueError:   # charred death frames carry no ownership mask, by design
                    if name.split('/')[1] not in DEATHS:
                        raise
            p = tmp/f'{key}.png'
            r.write_png(p, d, FRAME)
            r.run('magick', p, '-resize', '50%', p)
            return p

        def strip(cells, width=40):
            out = tmp/'strip.png'
            r.run('magick', '-size', f'{width*cells}x{width}', 'tile:'+str(tiles[0]), out)
            return out

        def gif(stills, dest, tick, hold=60):
            delay = str(round(tick/10))
            r.run('magick', '-delay', delay, *stills[:-1], '-delay', str(hold), stills[-1], '-loop', '0', dest)
            products.append(dest)

        for clip in ('run', 'shoot'):
            stills = []
            for k in range(clips[clip]['length']):
                s = strip(8)
                for f in range(8):
                    r.paste(s, native(path(clip, f, k)), 4+f*40, 4)
                frame = tmp/f'{clip}-{k}.png'
                r.run('magick', s, frame)
                stills.append(frame)
            gif(stills, ART/f'native-{clip}.gif', clips[clip]['tick_ms'], clips[clip]['tick_ms'] if clip == 'run' else 40)

        stills = []
        for idle in ('idle1', 'idle2'):
            for k in range(clips[idle]['length']):
                s = strip(1)
                r.paste(s, native(path(idle, 0, k)), 4, 4)
                frame = tmp/f'{idle}-{k}.png'
                r.run('magick', s, frame)
                stills.append(frame)
        gif(stills, ART/'native-idle.gif', clips['idle1']['tick_ms'], 40)

        stills = []
        longest = max(clips[c]['length'] for c in DEATHS)
        for k in range(longest):
            s = strip(4)
            for i, clip in enumerate(DEATHS):
                step = min(k, clips[clip]['length']-1)   # shorter deaths hold their final frame
                r.paste(s, native(path(clip, 0, step)), 4+i*40, 4)
            frame = tmp/f'death-{k}.png'
            r.run('magick', s, frame)
            stills.append(frame)
        gif(stills, ART/'native-deaths.gif', clips['die1']['tick_ms'], 150)

        phases = ART/'native-phases.png'
        rows = [(c, clips[c]['length'], 0 if c not in ('run', 'shoot') else 2)
                for c in ('run', 'shoot', 'idle1', 'idle2', *DEATHS)]
        r.label_canvas(phases, 40+170+12*68, 80+len(rows)*72, 'LINE TROOPER / ANIMATION PHASES',
                       'Every frame at 2x native for reading; facing 2 for run and shoot, facing 0 otherwise - '
                       'red ownership - offline')
        for row, (clip, n, f) in enumerate(rows):
            title = DEATH_TITLES.get(clip, clip)
            r.note(phases, f'{title} ({n} @ {clips[clip]["tick_ms"]} ms)', 20, 115+row*72, 12)
            for k in range(n):
                d = data[path(clip, f, k)]
                if _has_mask(d):   # charred death frames have none; all other frames were checked above
                    d = r.recolor(d, r.COLORS['red'])[0]
                p = tmp/'phase.png'
                r.write_png(p, d, FRAME)
                r.run('magick', '-size', '64x64', 'xc:#3a4142', p, '-compose', 'over', '-composite', p)
                r.paste(phases, p, 210+k*68, 72+row*72)
        products.append(phases)

        ownership = ART/'native-ownership.png'
        r.label_canvas(ownership, 700, 300, 'LINE TROOPER / OWNERSHIP IN MOTION',
                       'Offline HSV recolour (not PlayerColorShift) - run and firing frames, ash and concrete')
        for col, (color, rgb) in enumerate(r.COLORS.items()):
            r.note(ownership, color, 30+col*165, 82, 12)
            for row, (clip, f, k) in enumerate((('run', 1, 2), ('shoot', 3, 1))):
                cell, left, right = tmp/'cell.png', tmp/'left.png', tmp/'right.png'
                r.run('magick', '-size', '70x80', 'tile:'+str(tiles[0]), left)
                r.run('magick', '-size', '70x80', 'tile:'+str(tiles[1]), right)
                r.run('magick', left, right, '+append', cell)
                p = native(path(clip, f, k), rgb, 'own')
                for x in (19, 89):
                    r.paste(cell, p, x, 22)
                r.paste(ownership, cell, 25+col*165, 90+row*95)
        products.append(ownership)

        roster = ART/'native-roster.png'
        r.label_canvas(roster, 560, 230, 'LINE TROOPER / BESIDE THE CURRENT ROSTER',
                       'Native scale 0.5, aligned on the ground anchor, on ash - offline composite')
        s = tmp/'roster-strip.png'
        r.run('magick', '-size', '520x130', 'tile:'+str(tiles[0]), s)
        x = 20
        for label, name in (('Relay Scout', 'scout'), ('K-6 Tank', 'tank')):
            p, size, anchor_y, inputs = sizing.reference(tmp, name)
            reference_inputs.update(inputs)
            q = tmp/'ref.png'
            r.run('magick', p, '-resize', '50%', q)
            r.paste(s, q, x, round(95-anchor_y/2))
            r.note(roster, label, 20+x, 98, 12)
            x += size//2+60
        for label, (clip, f, k) in (('Trooper stand', ('stand', 1, 0)), ('Trooper run', ('run', 2, 1)),
                                    ('Trooper firing', ('shoot', 2, 1))):
            r.paste(s, native(path(clip, f, k)), x, round(95-receipt['anchor_px'][1]/2))
            r.note(roster, label, 10+x, 98, 12)
            x += 100
        r.paste(roster, s, 20, 105)
        products.append(roster)

        preview = ART/'icon-preview.png'
        r.label_canvas(preview, 520, 170, 'LINE TROOPER / BUILD ICON',
                       '64x48 cameo, green mask kept for IconPaletteIsPlayerPalette - beside existing icons')
        icons = [('Line Trooper', icon), ('Relay Scout', MOD/'art/vehicles/scout/icon.png'),
                 ('Cinder', MOD/'art/directorate-expansion-runtime/cinder/icon.png'),
                 ('Lance', MOD/'art/directorate-expansion-runtime/lance/icon.png')]
        for i, (label, p) in enumerate(icons):
            if p != icon:
                reference_inputs[str(p.relative_to(MOD))] = r.sha(p)
            r.paste(preview, p, 30+i*120, 80)
            r.note(preview, label, 30+i*120, 150, 12)
        products.append(preview)

    changed = sizing.compare(args.baseline)
    (ART/'preservation.json').write_text(json.dumps({'baseline': str(args.baseline),
                                                      'scope': 'git-tracked files under mods/pvphit',
                                                      'preexisting_files_changed': changed}, indent=2)+'\n')
    manifest = {'status': 'offline Line Trooper animation candidate (Phase 2); not wired into the live mod',
                'decisions': '2.2 BU soldier, 64x64, 8 facings, no prone, single-facing idles, '
                             '3 deaths + crushed, muzzle flash drawn into shoot (owner, 2026-12-03)',
                'source': str(SOURCE.relative_to(MOD)), 'source_sha256': receipt['source_sha256'],
                'static_source_sha256': receipt['static_source_sha256'], 'blender': receipt['blender'],
                'renderer_scripts': receipt['scripts'],
                'review_scripts': {n: r.sha(MOD/'tools'/n) for n in ('review_infantry_animation.py',
                                   'review_infantry_sizing.py', 'review_emplacement.py')},
                'clips': clips, 'flash_steps': receipt['flash_steps'], 'flash_by_facing': flash,
                'anchor_px': receipt['anchor_px'], 'checks': checks, 'frames': frames,
                'ownership_mask_pixels': masks, 'saved_source_samples_reproduced': reproduced,
                'reference_inputs': reference_inputs, 'products': {p.name: r.sha(p) for p in products},
                'preexisting_files_changed': changed, 'runtime_changed': False,
                'in_game_verified': False, 'balance_values_defined': False}
    (ART/'export-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps({'frames': len(frames), 'reproduced': len(reproduced), 'changed_preexisting': changed,
                      'checks': checks, 'flash_visible_by_facing': {f: v['visible'] for f, v in flash.items()}},
                     indent=1))
    if changed:
        raise SystemExit('Pre-existing files changed: '+', '.join(changed))


if __name__ == '__main__':
    main()
