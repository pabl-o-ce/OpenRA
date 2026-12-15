"""Kiln Warden Phase C: validate the three Warden animations and compose native-size reviews.

  python3 tools/review_infantry_warden_animation.py --render-root RENDER_ROOT --verify-root VERIFY_ROOT \
      --baseline BASELINE_JSON

RENDER_ROOT/UNIT and VERIFY_ROOT/UNIT come from tools/infantry_warden_animation.py (render, render
--verify) for trooper, breacher and engineer. Writes per-unit frames, GIFs, boards, the 64x48 icon and
export-manifest.json to art/army-expansion-infantry-animation/warden/UNIT/, plus a shared roster GIF,
roster board and preservation.json in art/army-expansion-infantry-animation/warden/. Standard library,
ImageMagick and the accepted review helpers (imported unchanged). Ownership colours use the offline
HSV mask helper, not PlayerColorShift. Not a runtime packer.
"""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import tempfile

import review_emplacement as r
import review_infantry_sizing as sizing

MOD = r.MOD
ROOT = MOD/'art/army-expansion-infantry-animation/warden'
SOURCES = MOD/'art/source/army-expansion-infantry/warden-metal'
ACCEPTED = MOD/'art/army-expansion-infantry/warden-metal/frames'   # accepted metal rest frames
UNITS = ('trooper', 'breacher', 'engineer')
TITLES = {'trooper': 'Line Trooper', 'breacher': 'Coil Breacher', 'engineer': 'Foundry Engineer'}
FRAME, ICON_RENDER = 80, 192
DEATHS = ('die1', 'die2', 'die3', 'die-crushed')
DEATH_TITLES = {'die1': 'Shot / explosion', 'die2': 'Burned', 'die3': 'Electrocuted', 'die-crushed': 'Crushed'}


def path(clip, facing, step):
    return f'frames/{clip}/{facing}/{step:02d}.png'


def expected(clips):
    out = {path(c, f, k) for c, v in clips.items() for f in v['facings'] for k in range(v['length'])}
    return out | {'icon-render.png'}


def portrait(p):
    """The icon render is a head-and-shoulders crop that may run off the edges on purpose."""
    d = r.run('magick', p, '-depth', '8', 'RGBA:-')
    if len(d) != ICON_RENDER*ICON_RENDER*4 or not any(d[3::4]):
        raise ValueError('Unexpected icon render: '+str(p))
    return d, None


def flash_pixels(unit, data):
    """Trooper: hot amber-white muzzle flash. Breacher: cyan-white bolt and the coil pulse."""
    out = 0
    for i in range(0, len(data), 4):
        if data[i+3] <= 128:
            continue
        red, green, blue = data[i], data[i+1], data[i+2]
        if unit == 'trooper' and red > 235 and green > 190 and blue > 110:
            out += 1
        elif unit == 'breacher' and green > 225 and blue > 235 and red > 140:
            out += 1
    return out


def has_mask(d):
    try:
        r.recolor(d, r.COLORS['red'])
        return True
    except ValueError:
        return False


def review_unit(unit, render, verify_dir, tmp, tiles):
    art = ROOT/unit
    receipt = json.loads((render/'render-status.json').read_text())
    clips = receipt['clips']
    if receipt['unit'] != unit or not sizing.receipt_ok(receipt, len(expected(clips))) or \
            set(receipt['outputs']) != expected(clips):
        raise ValueError(unit+': incomplete or unexpected render batch')
    if receipt['source_sha256'] != r.sha(SOURCES/f'{unit}-animated.blend') or \
            receipt['static_source_sha256'] != r.sha(SOURCES/f'{unit}.blend'):
        raise ValueError(unit+': animated or static source changed since rendering')
    for name, digest in receipt['scripts'].items():
        if r.sha(MOD/'tools'/name) != digest:
            raise ValueError('Renderer dependency changed: '+name)

    data, frames, masks = {}, {}, {}
    for name in sorted(expected(clips)):
        d, bounds = portrait(render/name) if name == 'icon-render.png' else r.rgba(render/name, FRAME)
        data[name] = d
        frames[name] = {'sha256': r.sha(render/name), 'rgba_sha256': hashlib.sha256(d).hexdigest(),
                        'alpha_bounds': bounds}
        clip = name.split('/')[1] if name.startswith('frames/') else None
        if clip and clip not in DEATHS:
            masks[name] = r.recolor(d, r.COLORS['red'])[1]   # raises if the ownership mask is missing

    checks = {}
    if not all(data[path('stand', f, 0)] == r.rgba(ACCEPTED/unit/f'rest/{f}.png', FRAME)[0] for f in range(8)):
        raise ValueError(unit+': stand differs from the accepted metal rest frames')
    checks['stand_matches_accepted_metal_rest'] = True
    for f in range(8):
        steps = [data[path('run', f, k)] for k in range(clips['run']['length'])]
        if len(set(steps)) != len(steps):
            raise ValueError(f'{unit}: run frames repeat at facing {f}')
        if 'shoot' in clips and data[path('shoot', f, clips['shoot']['length']-1)] != data[path('stand', f, 0)]:
            raise ValueError(f'{unit}: shoot does not end on rest at facing {f}')
    for idle in ('idle1', 'idle2'):
        n = clips[idle]['length']
        if data[path(idle, 0, 0)] != data[path('stand', 0, 0)] or data[path(idle, 0, n-1)] != data[path('stand', 0, 0)]:
            raise ValueError(f'{unit}: {idle} does not start and end on rest')
        if len({data[path(idle, 0, k)] for k in range(n)}) < n//2:
            raise ValueError(f'{unit}: {idle} barely moves')
    flash = {}
    if 'shoot' in clips:
        steps = set(receipt['flash_steps'])
        for f in range(8):
            counts = [flash_pixels(unit, data[path('shoot', f, k)]) for k in range(clips['shoot']['length'])]
            flash[str(f)] = {'flash_pixels_by_step': counts,
                             'visible': min(counts[k] for k in steps) >
                                        max(c for k, c in enumerate(counts) if k not in steps)}
        checks['flash_visible_facings'] = sum(v['visible'] for v in flash.values())
        if checks['flash_visible_facings'] < 4:
            raise ValueError(unit+': muzzle flash not found on enough firing frames')
    b = frames[path('stand', 0, 0)]['alpha_bounds']
    stand_h = b[3]-b[1]
    collapse = {}
    for clip in DEATHS:
        last = frames[path(clip, 0, clips[clip]['length']-1)]['alpha_bounds']
        collapse[clip] = round((last[3]-last[1])/stand_h, 2)
        if collapse[clip] > .75:
            raise ValueError(f'{unit}: {clip} does not end collapsed')
    checks['death_end_height_vs_stand'] = collapse

    verify = json.loads((verify_dir/'render-status.json').read_text())
    if not verify['verify'] or verify['running'] or verify['error'] or verify['done'] != verify['total']:
        raise ValueError(unit+': incomplete saved-source reproduction')
    if any(verify[k] != receipt[k] for k in ('unit', 'source_sha256', 'static_source_sha256', 'scripts', 'clips',
                                             'anchor_px')):
        raise ValueError(unit+': verification inputs differ')
    reproduced = []
    for name in verify['outputs']:
        fresh = portrait(verify_dir/name) if name == 'icon-render.png' else r.rgba(verify_dir/name, FRAME)
        if fresh[0] != data[name]:
            raise ValueError(f'{unit}: saved-source render differs: {name}')
        reproduced.append(name)

    art.mkdir(parents=True)
    for name in expected(clips):
        dest = art/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(render/name, dest)
    icon = art/'icon.png'   # the expansion-vehicle cameo recipe
    r.run('magick', render/'icon-render.png', '-trim', '+repage', '-resize', '60x44', '-gravity', 'center',
          '-background', '#20272c', '-extent', '64x48', 'PNG32:'+str(icon))
    products = [icon]

    def native(name, rgb=r.COLORS['red'], key='n'):
        d = data[name]
        if rgb and has_mask(d):   # charred death frames carry no ownership mask, by design
            d = r.recolor(d, rgb)[0]
        p = tmp/f'{unit}-{key}.png'
        r.write_png(p, d, FRAME)
        r.run('magick', p, '-filter', 'Lanczos', '-resize', '50%', p)
        return p

    def strip(cells, width=48):
        out = tmp/f'{unit}-strip.png'
        r.run('magick', '-size', f'{width*cells}x{width}', 'tile:'+str(tiles[0]), out)
        return out

    def gif(stills, dest, tick, hold):
        r.run('magick', '-delay', str(round(tick/10)), *stills[:-1], '-delay', str(hold), stills[-1], '-loop', '0',
              dest)
        products.append(dest)

    for clip in ('run', 'shoot'):
        if clip not in clips:
            continue
        stills = []
        for k in range(clips[clip]['length']):
            s = strip(8)
            for f in range(8):
                r.paste(s, native(path(clip, f, k)), 4+f*48, 4)
            frame = tmp/f'{unit}-{clip}-{k}.png'
            r.run('magick', s, frame)
            stills.append(frame)
        gif(stills, art/f'native-{clip}.gif', clips[clip]['tick_ms'], clips[clip]['tick_ms'] if clip == 'run' else 40)
    stills = []
    for idle in ('idle1', 'idle2'):
        for k in range(clips[idle]['length']):
            s = strip(1)
            r.paste(s, native(path(idle, 0, k)), 4, 4)
            frame = tmp/f'{unit}-{idle}-{k}.png'
            r.run('magick', s, frame)
            stills.append(frame)
    gif(stills, art/'native-idle.gif', clips['idle1']['tick_ms'], 40)
    stills = []
    for k in range(max(clips[c]['length'] for c in DEATHS)):
        s = strip(4)
        for i, clip in enumerate(DEATHS):
            r.paste(s, native(path(clip, 0, min(k, clips[clip]['length']-1))), 4+i*48, 4)
        frame = tmp/f'{unit}-death-{k}.png'
        r.run('magick', s, frame)
        stills.append(frame)
    gif(stills, art/'native-deaths.gif', clips['die1']['tick_ms'], 150)

    phases = art/'native-phases.png'
    rows = [(c, clips[c]['length'], 2 if c in ('run', 'shoot') else 0)
            for c in ('run', 'shoot', 'idle1', 'idle2', *DEATHS) if c in clips]
    r.label_canvas(phases, 40+170+14*84, 80+len(rows)*88, f'{TITLES[unit].upper()} / ANIMATION PHASES',
                   'Every frame at 1x of the 80 px frame (2x native); facing 2 for run and shoot, facing 0 '
                   'otherwise - red ownership - offline')
    for row, (clip, n, f) in enumerate(rows):
        r.note(phases, f'{DEATH_TITLES.get(clip, clip)} ({n} @ {clips[clip]["tick_ms"]} ms)', 20, 118+row*88, 12)
        for k in range(n):
            d = data[path(clip, f, k)]
            if has_mask(d):
                d = r.recolor(d, r.COLORS['red'])[0]
            p = tmp/f'{unit}-phase.png'
            r.write_png(p, d, FRAME)
            r.run('magick', '-size', '80x80', 'xc:#3a4142', p, '-compose', 'over', '-composite', p)
            r.paste(phases, p, 210+k*84, 76+row*88)
    products.append(phases)

    ownership = art/'native-ownership.png'
    r.label_canvas(ownership, 700, 300, f'{TITLES[unit].upper()} / OWNERSHIP IN MOTION',
                   'Offline HSV recolour (not PlayerColorShift) - run and action frames, ash and concrete')
    action = ('shoot', 3, 1) if 'shoot' in clips else ('idle1', 0, 6)
    for col, (color, rgb) in enumerate(r.COLORS.items()):
        r.note(ownership, color, 30+col*165, 82, 12)
        for row, (clip, f, k) in enumerate((('run', 1, 2), action)):
            cell, left, right = tmp/f'{unit}-cell.png', tmp/f'{unit}-l.png', tmp/f'{unit}-r.png'
            r.run('magick', '-size', '70x90', 'tile:'+str(tiles[0]), left)
            r.run('magick', '-size', '70x90', 'tile:'+str(tiles[1]), right)
            r.run('magick', left, right, '+append', cell)
            p = native(path(clip, f, k), rgb, 'own')
            for x in (15, 85):
                r.paste(cell, p, x, 25)
            r.paste(ownership, cell, 25+col*165, 95+row*100)
    products.append(ownership)

    preview = art/'icon-preview.png'
    r.label_canvas(preview, 520, 170, f'{TITLES[unit].upper()} / BUILD ICON',
                   '64x48 cameo, green mask kept for IconPaletteIsPlayerPalette - beside existing icons')
    reference_inputs = {}
    for i, (label, p) in enumerate(((TITLES[unit], icon), ('Relay Scout', MOD/'art/vehicles/scout/icon.png'),
                                    ('Cinder', MOD/'art/directorate-expansion-runtime/cinder/icon.png'),
                                    ('Lance', MOD/'art/directorate-expansion-runtime/lance/icon.png'))):
        if p != icon:
            reference_inputs[str(p.relative_to(MOD))] = r.sha(p)
        r.paste(preview, p, 30+i*120, 80)
        r.note(preview, label, 30+i*120, 150, 12)
    products.append(preview)

    manifest = {'status': f'offline {TITLES[unit]} animation candidate (Kiln Warden Phase C); not wired into the mod',
                'decisions': 'Kiln Warden gunmetal + brass, 80x80 at scale 0.5, 8 facings, no prone, single-facing '
                             'idles, 3 deaths + crushed, muzzle flash drawn into shoot (owner, 2026-12-03)',
                'source': str((SOURCES/f'{unit}-animated.blend').relative_to(MOD)),
                'source_sha256': receipt['source_sha256'], 'static_source_sha256': receipt['static_source_sha256'],
                'blender': receipt['blender'], 'renderer_scripts': receipt['scripts'],
                'clips': clips, 'flash_steps': receipt['flash_steps'], 'flash_by_facing': flash,
                'fall_side': receipt['fall_side'], 'anchor_px': receipt['anchor_px'], 'checks': checks,
                'frames': frames, 'ownership_mask_pixels': masks, 'saved_source_samples_reproduced': reproduced,
                'reference_inputs': reference_inputs, 'products': {p.name: r.sha(p) for p in products},
                'runtime_changed': False, 'in_game_verified': False, 'balance_values_defined': False}
    (art/'export-manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    return data, clips, receipt, {'frames': len(frames), 'reproduced': len(reproduced), 'checks': checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--render-root', type=Path, required=True)
    parser.add_argument('--verify-root', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, required=True)
    args = parser.parse_args()
    for u in UNITS:   # checked before anything is written
        r.isolated_verification(args.verify_root/u, ROOT)
    if ROOT.exists():
        raise FileExistsError('Review directory already exists; boards are single-use evidence')
    summary, results = {}, {}
    with tempfile.TemporaryDirectory(prefix='warden-anim-') as temporary:
        tmp = Path(temporary)
        tiles = []
        for index in (0, 4):
            tile = tmp/f'ground-{index}.png'
            r.run('magick', MOD/'art/environment/ground.png', '-crop', f'24x24+{index*24}+0', '+repage', tile)
            tiles.append(tile)
        for u in UNITS:
            results[u] = review_unit(u, args.render_root/u, args.verify_root/u, tmp, tiles)
            summary[u] = results[u][3]

        def native(u, name, key):
            d = results[u][0][name]
            d = r.recolor(d, r.COLORS['red'])[0]
            p = tmp/f'roster-{key}.png'
            r.write_png(p, d, FRAME)
            r.run('magick', p, '-filter', 'Lanczos', '-resize', '50%', p)
            return p

        stills = []
        for k in range(6):   # all three running in 8 directions
            s = tmp/'roster-run.png'
            r.run('magick', '-size', f'{8*48}x{3*48}', 'tile:'+str(tiles[0]), s)
            for row, u in enumerate(UNITS):
                for f in range(8):
                    r.paste(s, native(u, path('run', f, k), f'{u}{f}'), 4+f*48, 4+row*48)
            frame = tmp/f'roster-run-{k}.png'
            r.run('magick', s, frame)
            stills.append(frame)
        run_gif = ROOT/'roster-run.gif'
        r.run('magick', '-delay', '10', *stills, '-loop', '0', run_gif)

        roster = ROOT/'native-roster.png'
        r.label_canvas(roster, 900, 240, 'KILN WARDENS / IN MOTION BESIDE THE CURRENT ROSTER',
                       'Native scale 0.5, aligned on the ground anchor, on ash - offline composite')
        s = tmp/'roster-strip.png'
        r.run('magick', '-size', '860x130', 'tile:'+str(tiles[0]), s)
        x, reference_inputs = 20, {'art/environment/ground.png': r.sha(MOD/'art/environment/ground.png')}
        for label, name in (('Relay Scout', 'scout'), ('K-6 Tank', 'tank')):
            p, size, anchor_y, inputs = sizing.reference(tmp, name)
            reference_inputs.update(inputs)
            q = tmp/'ref.png'
            r.run('magick', p, '-resize', '50%', q)
            r.paste(s, q, x, round(95-anchor_y/2))
            r.note(roster, label, 20+x, 98, 12)
            x += size//2+50
        for u in UNITS:
            anchor = results[u][2]['anchor_px'][1]
            for label, name in (('run', path('run', 2, 1)),
                                ('fire' if u != 'engineer' else 'idle',
                                 path('shoot', 2, 1) if u != 'engineer' else path('idle1', 0, 6))):
                r.paste(s, native(u, name, f'{u}-{label}'), x, round(95-anchor/2))
                r.note(roster, f'{u[:4]}. {label}', x-2, 98, 11)
                x += 70
        r.paste(roster, s, 20, 105)

    changed = sizing.compare(args.baseline)
    (ROOT/'preservation.json').write_text(json.dumps({'baseline': str(args.baseline),
                                                      'scope': 'git-tracked files under mods/pvphit',
                                                      'preexisting_files_changed': changed,
                                                      'shared_products': {p.name: r.sha(p) for p in (run_gif, roster)},
                                                      'reference_inputs': reference_inputs}, indent=2)+'\n')
    print(json.dumps({'units': summary, 'changed_preexisting': changed}, indent=1))
    if changed:
        raise SystemExit('Pre-existing files changed: '+', '.join(changed))


if __name__ == '__main__':
    main()
