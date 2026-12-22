"""Kiln anti-air airburst fc-flue-burst (GitHub #24, Flue Battery Carrier): saved-source exporter.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- build [--source DRAFT]
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render \
      --mode review|verify|frames --output DIR [--source DRAFT]

Owner decision 2026-12-22 (#24 step R): one Kiln airburst replaces Red Alert's small_explosion_air
for both FCFlueAA/FCFlueAG and the Flak Stack's FCFlakGun (wiring is step G).
  flue-burst  white-hot core flash, amber fireball, cyan induction ring snapping outward, amber
              fragment sparks thrown in every direction (mid-air: no gravity floor), then a dark
              oxide smoke puff that thins out.                    64 px, 8 frames, 40 ms
Scale 0.5, offset 0,0, vehicle world scale (26.1 px/BU: ortho 2.45 at 64 px). Effect centre is the
world point (0, 0, 0.75), the camera target. No ownership mask.

tools/kiln_weapon_fx_visuals.py (#26, accepted) is loaded unchanged as a module; its globals
(SOURCE, OUT, SPECS, REVIEW, HERO, VERIFY, RENDERERS, model, POSERS) are pointed at this asset,
so build/render/receipts/verify isolation and transparent_max_bounces=128 come from it as is.
No runtime file, sequence or rule is written by this tool.
"""
from pathlib import Path
import argparse
import importlib.util
import json
import math
import random
import sys

HERE = Path(__file__).resolve().parent
MOD = HERE.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fx = _load('flue_burst_fxhost', HERE / 'kiln_weapon_fx_visuals.py')
ASSET = 'flue-burst'
fx.SOURCE = MOD / 'art/source/effects/flue-burst.blend'
fx.OUT = MOD / 'art/flue-burst'
fx.SPECS = {ASSET: (8, 1, 64, 40)}
fx.REVIEW = {ASSET: [(0, k) for k in (0, 1, 3, 5, 7)]}
fx.HERO = {ASSET: (0, 2)}
fx.VERIFY = [(ASSET, 0, 0), (ASSET, 0, 3)]
fx.RENDERERS = (Path(__file__), HERE / 'kiln_weapon_fx_visuals.py', HERE / 'refine_visuals.py',
                HERE / 'provenance.py')
smooth, mix, put, shade = fx.smooth, fx.mix, fx.put, fx.shade


def model():
    rng = random.Random(2424)
    fx.particle(ASSET, 'flash', 0, 'sphere')
    fx.particle(ASSET, 'ring', 0, 'ring')
    for i in range(4):
        fx.particle(ASSET, 'fireball', i, 'puff', dict(
            angle=i*math.tau/4 + rng.uniform(-.4, .4), spin=[rng.uniform(0, math.tau) for _ in range(3)]))
    for i in range(8):
        fx.particle(ASSET, 'spark', i, 'sphere', dict(
            angle=(i + rng.uniform(-.3, .3))*math.tau/8, elevation=rng.uniform(-.7, .9),
            speed=rng.uniform(.75, 1), size=rng.uniform(.8, 1.2)))
    for i in range(6):
        fx.particle(ASSET, 'smoke', i, 'puff', dict(
            angle=(i + rng.uniform(-.35, .35))*math.tau/6, reach=rng.uniform(.6, 1), size=rng.uniform(.8, 1.15),
            rise=rng.uniform(.4, 1), spin=[rng.uniform(0, math.tau) for _ in range(3)]))


def pose_flue_burst(o, part, q, k, n):
    p = k/(n - 1)
    if part == 'flash':
        o.hide_render = k > 1
        put(o, (0, 0, 0), (.24, .20)[min(k, 1)])
        shade(o, (fx.WHITE_HOT, mix(fx.WHITE_HOT, fx.AMBER, .5))[min(k, 1)], (1, .9)[min(k, 1)], (3.0, 2.2)[min(k, 1)])
    elif part == 'fireball':
        t = (k - 1)/2
        o.hide_render = not 1 <= k <= 3
        d = .10 + .16*t
        put(o, (math.cos(q['angle'])*d, math.sin(q['angle'])*d*.85, .03*t), .12 + .10*t, tuple(q['spin']))
        shade(o, mix(mix(fx.WHITE_HOT, fx.AMBER, .45), fx.EMBER, max(t, 0)), .85 - .40*max(t, 0),
              2.2*(1 - max(t, 0)) + .6, 0, 1)
    elif part == 'ring':
        o.hide_render = not 1 <= k <= 4
        r = .22 + .62*smooth(0, .55, p)
        put(o, (0, 0, 0), (r, r, .7), (.30, .12, 0))
        shade(o, mix(fx.CYAN_PALE, fx.CYAN, smooth(0, .4, p)), 1 - smooth(.2, .6, p) + .1, 2.0)
    elif part == 'spark':
        o.hide_render = not 1 <= k <= 4
        d = (.18 + .70*smooth(0, .6, p))*q['speed']
        e, a = q['elevation'], q['angle']
        put(o, (math.cos(a)*math.cos(e)*d, math.sin(a)*math.cos(e)*d, math.sin(e)*d*.8), .058*q['size']*(1 - .45*p))
        shade(o, mix(mix(fx.WHITE_HOT, fx.AMBER, .5), fx.EMBER, p), 1, 3.0*(1 - p) + 1.0)
    elif part == 'smoke':
        t = (k - 2)/5
        o.hide_render = k < 2
        t = max(t, 0.)
        out = (.08 + .34*smooth(0, 1, t))*q['reach']
        put(o, (math.cos(q['angle'])*out, math.sin(q['angle'])*out*.85, .10*t*q['rise']),
            (.14 + .24*t**.6)*q['size'], tuple(q['spin']))
        heat = 1 - smooth(0, .3, t)
        color = mix(mix(fx.RUST, fx.AMBER, heat*.6), mix(fx.SOOT, fx.STEAM_DIM, .35), smooth(.15, .7, t))
        shade(o, color, .85*(1 - smooth(.45, 1, t)) + .01, 1.2*heat, 0, 1)


fx.model = model
fx.POSERS = {ASSET: pose_flue_burst}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--mode', choices=('review', 'verify', 'frames'), default='review')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source', type=Path, default=fx.SOURCE,
                        help='draft source for look iteration (default: the reviewed source path)')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    fx.SOURCE = args.source.resolve()
    if args.command == 'build':
        print(json.dumps(fx.build()))
    else:
        fx.load_source()
        print(json.dumps(fx.render(args.mode, args.output)))
