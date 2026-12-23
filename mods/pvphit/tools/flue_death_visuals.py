"""Kiln death burst fc-flue-death (GitHub #24 follow-up, Flue Battery Carrier): saved-source exporter.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- build [--source DRAFT]
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render \
      --mode review|verify|frames --output DIR [--source DRAFT]

Owner decision 2026-12-22: the Flue gets its own death burst instead of borrowing the Relay Scout's,
look "ammo cook-off":
  flue-death  white-hot/amber hull flash and scorch; three staggered flak pops around the turret, each
              a small amber fireball with a cyan induction ring (a small echo of fc-flue-burst);
              amber tracer sparks and iron shards thrown out on ballistic arcs; dark oxide smoke
              rising from the turret with falling embers, thinning to nothing.
                                                                  128 px, 12 frames, 80 ms
Scale 0.5, offset 0,0, vehicle world scale (26.1 px/BU: ortho 4.9 at 128 px), the same contract as
the Scout, Cinder and Lance deaths. Effect centre is the world point (0, 0, 0.75). No ownership mask.

tools/kiln_weapon_fx_visuals.py (#26, accepted) is loaded unchanged as a module; its globals
(SOURCE, OUT, SPECS, REVIEW, HERO, VERIFY, RENDERERS, model, POSERS) are pointed at this asset,
the way tools/flue_burst_visuals.py does it. No runtime file, sequence or rule is written here.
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


fx = _load('flue_death_fxhost', HERE / 'kiln_weapon_fx_visuals.py')
ASSET = 'flue-death'
fx.SOURCE = MOD / 'art/source/effects/flue-death.blend'
fx.OUT = MOD / 'art/flue-death'
fx.SPECS = {ASSET: (12, 1, 128, 80)}
fx.REVIEW = {ASSET: [(0, k) for k in (0, 2, 4, 6, 8, 11)]}
fx.HERO = {ASSET: (0, 4)}
fx.VERIFY = [(ASSET, 0, 2), (ASSET, 0, 6)]
fx.RENDERERS = (Path(__file__), HERE / 'kiln_weapon_fx_visuals.py', HERE / 'refine_visuals.py',
                HERE / 'provenance.py')
smooth, mix, put, shade, ballistic = fx.smooth, fx.mix, fx.put, fx.shade, fx.ballistic

# Cook-off pops: start frame and position around/above the turret (BU, relative to the centre).
POPS = ((2, (.30, .08, .42)), (4, (-.26, -.16, .58)), (6, (.04, .26, .78)))
POP_FRAMES = 3


def model():
    rng = random.Random(2425)
    fx.particle(ASSET, 'flash', 0, 'sphere')
    fx.particle(ASSET, 'scorch', 0, 'disk')
    for i in range(len(POPS)):
        fx.particle(ASSET, 'pop', i, 'sphere')
        fx.particle(ASSET, 'popring', i, 'ring', dict(tilt=[rng.uniform(.15, .4), rng.uniform(-.2, .2), 0]))
    for i in range(10):
        fx.particle(ASSET, 'tracer', i, 'sphere', dict(
            angle=(i + rng.uniform(-.35, .35))*math.tau/10, speed=rng.uniform(.8, 1.35),
            up=rng.uniform(.9, 1.6), size=rng.uniform(.8, 1.2)))
    for i in range(5):
        fx.particle(ASSET, 'shard', i, 'shard', dict(
            angle=(i + rng.uniform(-.4, .4))*math.tau/5, speed=rng.uniform(.7, 1.1), up=rng.uniform(.8, 1.3),
            size=rng.uniform(.8, 1.2), spin=[rng.uniform(-6, 6) for _ in range(3)], rust=i % 2 == 0))
    for i in range(9):
        fx.particle(ASSET, 'smoke', i, 'puff', dict(
            angle=(i + rng.uniform(-.4, .4))*math.tau/9, reach=rng.uniform(.35, .9), size=rng.uniform(.8, 1.2),
            rise=rng.uniform(.6, 1.2), late=rng.uniform(0, .12), spin=[rng.uniform(0, math.tau) for _ in range(3)]))
    for i in range(6):
        fx.particle(ASSET, 'ember', i, 'sphere', dict(
            angle=rng.uniform(0, math.tau), speed=rng.uniform(.3, .6), up=rng.uniform(1.0, 1.4),
            size=rng.uniform(.8, 1.2)))


def pose_flue_death(o, part, q, k, n):
    p = k/(n - 1)
    if part == 'flash':
        o.hide_render = k > 2
        put(o, (0, 0, .30), (.58, .44, .30)[min(k, 2)])
        shade(o, (mix(fx.WHITE_HOT, fx.AMBER, .3), mix(fx.WHITE_HOT, fx.AMBER, .65), fx.AMBER)[min(k, 2)],
              (1, .85, .6)[min(k, 2)], (2.6, 1.9, 1.4)[min(k, 2)])
    elif part == 'scorch':
        o.hide_render = False
        r = .80*smooth(0, .2, p + .05)
        put(o, (0, 0, -.01), (max(r, .08), max(r, .08), 1))
        shade(o, fx.SOOT, .8*(1 - smooth(.65, 1, p)) + .04, 0)
    elif part in ('pop', 'popring'):
        start, at = POPS[o['fc_index']]
        t = (k - start)/(POP_FRAMES - 1)
        o.hide_render = not 0 <= t <= 1
        t = min(max(t, 0.), 1.)
        if part == 'pop':
            put(o, at, .17 + .14*t)
            shade(o, mix(mix(fx.WHITE_HOT, fx.AMBER, .4), fx.EMBER, t), 1 - .3*t, 3.0 - 1.8*t)
        else:
            r = .20 + .45*smooth(0, .8, t)
            put(o, at, (r, r, .7), tuple(q['tilt']))
            shade(o, mix(fx.CYAN_PALE, fx.CYAN, t), 1 - .6*t, 2.2 - .8*t)
    elif part == 'tracer':
        t = (k - 1)/(n - 1)
        loc = ballistic(q, p, t*1.3, -.43) if k >= 1 else None
        o.hide_render = loc is None or k > 7
        if loc:
            put(o, (loc[0], loc[1], loc[2] + .45), .052*q['size']*(1 - .4*t))
            shade(o, mix(mix(fx.WHITE_HOT, fx.AMBER, .45), fx.EMBER, t*1.5), 1, 3.0*(1 - t) + 1.0)
    elif part == 'shard':
        t = (k - 1)/(n - 1)
        loc = ballistic(q, p, t*1.1, -.22) if k >= 1 else None
        o.hide_render = loc is None or k > 8
        if loc:
            s = .07*q['size']
            put(o, (loc[0], loc[1], loc[2] + .2), (s, s*.6, s*.3), tuple(v*t for v in q['spin']))
            shade(o, fx.RUST if q['rust'] else mix(fx.IRON, fx.AMBER, .2*(1 - t)), 1, .8*(1 - t), .5, .6)
    elif part == 'smoke':
        start = .30 + q['late']
        t = max(0., (p - start)/(1 - start))
        o.hide_render = p < start
        out = (.10 + .45*smooth(0, .8, t))*q['reach']
        z = .45 + q['rise']*1.0*smooth(0, 1, t)
        put(o, (math.cos(q['angle'])*out, math.sin(q['angle'])*out*.85, z),
            (.18 + .36*t**.6)*q['size'], tuple(q['spin']))
        heat = 1 - smooth(0, .35, t)
        color = mix(mix(fx.RUST, fx.AMBER, heat*.6), mix(fx.SOOT, fx.STEAM_DIM, .3), smooth(.15, .65, t))
        shade(o, color, .88*(1 - smooth(.5, 1, t)) + .01, 1.4*heat, 0, 1)
    elif part == 'ember':
        t = (k - 4)/(n - 5)
        loc = ballistic(q, p, t*.9, -.72) if k >= 4 else None
        o.hide_render = loc is None or k > 10
        if loc:
            put(o, (loc[0], loc[1], loc[2] + .7), .035*q['size']*(1 - .5*t))
            shade(o, mix(fx.AMBER, fx.EMBER, t), 1, 2.4*(1 - t) + .6)


fx.model = model
fx.POSERS = {ASSET: pose_flue_death}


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
