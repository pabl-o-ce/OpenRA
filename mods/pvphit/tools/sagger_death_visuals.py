"""Kiln death burst fc-sagger-death (GitHub #25 follow-up, Sagger Troop Carrier): saved-source exporter.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- build [--source DRAFT]
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render \
      --mode review|verify|frames --output DIR [--source DRAFT]

Owner decision 2026-12-28: the Sagger gets its own death burst instead of borrowing the Slag Hauler's,
look "hull breach", the same for every hull direction (all blast goes up and evenly outward):
  sagger-death  white-hot flash inside the tall sealed box with shafts of light at its seams and a scorch; six
                ceramic roof plates and iron pieces thrown up, tumbling and falling; one amber fireball
                rising through the open roof and cooling to rust; a single tall column of dark smoke
                with a few embers, thinning to nothing.              128 px, 12 frames, 80 ms
Scale 0.5, offset 0,0, vehicle world scale (26.1 px/BU: ortho 4.9 at 128 px), the same contract as
the other vehicle deaths. Effect centre is the world point (0, 0, 0.75). No ownership mask.

tools/kiln_weapon_fx_visuals.py (#26, accepted) is loaded unchanged as a module; its globals
(SOURCE, OUT, SPECS, REVIEW, HERO, VERIFY, RENDERERS, model, POSERS) are pointed at this asset,
the way tools/flue_death_visuals.py does it. No runtime file, sequence or rule is written here.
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


fx = _load('sagger_death_fxhost', HERE / 'kiln_weapon_fx_visuals.py')
ASSET = 'sagger-death'
fx.SOURCE = MOD / 'art/source/effects/sagger-death.blend'
fx.OUT = MOD / 'art/sagger-death'
fx.SPECS = {ASSET: (12, 1, 128, 80)}
fx.REVIEW = {ASSET: [(0, k) for k in (0, 2, 4, 6, 8, 11)]}
fx.HERO = {ASSET: (0, 4)}
fx.VERIFY = [(ASSET, 0, 2), (ASSET, 0, 6)]
fx.RENDERERS = (Path(__file__), HERE / 'kiln_weapon_fx_visuals.py', HERE / 'refine_visuals.py',
                HERE / 'provenance.py')
smooth, mix, put, shade, ballistic = fx.smooth, fx.mix, fx.put, fx.shade, fx.ballistic

FIRE_FRAMES = (2, 7)     # first and last frame of the rising fireball
# Size about the effect centre: the Sagger is the bulkiest hull. Debris and the smoke column grow less
# to stay on the canvas.
GROW, GROW_PART = 1.32, {'plate': 1.08, 'iron': 1.08, 'smoke': 1.12, 'ember': 1.12}


def model():
    rng = random.Random(2525)
    fx.particle(ASSET, 'flash', 0, 'sphere')
    fx.particle(ASSET, 'scorch', 0, 'disk')
    for i in range(7):
        fx.particle(ASSET, 'seam', i, 'sphere', dict(angle=(i + rng.uniform(-.38, .38))*math.tau/7,
                                                     size=rng.uniform(.45, 1.25), tilt=rng.uniform(-.5, .1)))
    for i in range(6):
        fx.particle(ASSET, 'plate', i, 'shard', dict(
            angle=(i + rng.uniform(-.25, .25))*math.tau/6, speed=rng.uniform(1.25, 1.65), up=rng.uniform(1.35, 1.75),
            size=rng.uniform(.85, 1.15), spin=[rng.uniform(-7, 7) for _ in range(3)], rust=i % 3 == 0))
    for i in range(5):
        fx.particle(ASSET, 'iron', i, 'shard', dict(
            angle=(i + rng.uniform(-.4, .4))*math.tau/5, speed=rng.uniform(.9, 1.4), up=rng.uniform(.9, 1.4),
            size=rng.uniform(.8, 1.2), spin=[rng.uniform(-8, 8) for _ in range(3)]))
    for i in range(6):
        fx.particle(ASSET, 'fire', i, 'puff', dict(
            angle=(i + rng.uniform(-.3, .3))*math.tau/6, reach=0. if i == 0 else rng.uniform(.10, .19),
            lift=rng.uniform(-.10, .14), size=rng.uniform(.85, 1.15), spin=[rng.uniform(0, math.tau) for _ in range(3)]))
    for i in range(9):
        fx.particle(ASSET, 'smoke', i, 'puff', dict(
            angle=i*2.4 + rng.uniform(-.3, .3), reach=rng.uniform(.10, .20), level=i/8, size=rng.uniform(.8, 1.2),
            spin=[rng.uniform(0, math.tau) for _ in range(3)]))
    for i in range(5):
        fx.particle(ASSET, 'ember', i, 'sphere', dict(
            angle=(i + rng.uniform(-.4, .4))*math.tau/5, speed=rng.uniform(.3, .6), up=rng.uniform(1.0, 1.4),
            size=rng.uniform(.8, 1.2)))


def pose_sagger_death(o, part, q, k, n):
    pose_part(o, part, q, k, n)
    if not o.hide_render:
        grow = GROW_PART.get(part, GROW)
        o.location = [v*grow for v in o.location]
        o.scale = [v*grow for v in o.scale]


def pose_part(o, part, q, k, n):
    p = k/(n - 1)
    if part == 'flash':
        # The box is taller than the other hulls, so the flash is upright.
        o.hide_render = k > 2
        s = (.46, .40, .30)[min(k, 2)]
        put(o, (0, 0, .28), (s, s, s*1.25))
        shade(o, (mix(fx.WHITE_HOT, fx.AMBER, .25), mix(fx.WHITE_HOT, fx.AMBER, .6), fx.AMBER)[min(k, 2)],
              (1, .9, .7)[min(k, 2)], (2.6, 2.0, 1.4)[min(k, 2)])
    elif part == 'seam':
        # Shafts of light escaping between the splitting plates, evenly around the hull.
        o.hide_render = k > 1
        reach = (.40, .52)[min(k, 1)]
        put(o, (math.cos(q['angle'])*reach, math.sin(q['angle'])*reach, .34 + .10*(o['fc_index'] % 2)),
            ((.36, .30)[min(k, 1)]*q['size'], .040, .030), (0, q['tilt'], q['angle']))
        shade(o, mix(fx.WHITE_HOT, fx.AMBER, .35 + .35*k), (1, .8)[min(k, 1)], 2.6 - .8*k)
    elif part == 'scorch':
        o.hide_render = False
        # Faint: the burst is drawn over the wreck, so a dark disk would look like a plate lying on it.
        r = .85*smooth(0, .2, p + .05)
        put(o, (0, 0, -.01), (max(r, .08), max(r, .08), 1))
        shade(o, fx.SOOT, .34*(1 - smooth(.55, 1, p)) + .01, 0)
    elif part in ('plate', 'iron'):
        t = (k - .5)/(n - 1)
        lift = .55 if part == 'plate' else .35
        loc = ballistic(q, p, t*1.35, -lift) if k >= 1 else None
        o.hide_render = loc is None or k > 9
        if loc:
            z = loc[2] + lift
            if part == 'plate':
                s = .34*q['size']
                size, color = (s, s*.72, s*.16), fx.RUST if q['rust'] else fx.CERAMIC
            else:
                s = .10*q['size']
                size, color = (s, s*.5, s*.3), fx.IRON
            glow = 1 - smooth(0, .3, t)
            put(o, (loc[0], loc[1], z), size, tuple(v*t for v in q['spin']))
            shade(o, mix(color, fx.AMBER, .35*glow), 1 - smooth(.6, .85, p), .7*glow, .1 if part == 'plate' else .5, .7)
    elif part == 'fire':
        first, last = FIRE_FRAMES
        t = (k - first)/(last - first)
        o.hide_render = not 0 <= t <= 1
        t = min(max(t, 0.), 1.)
        spread = 1 + 1.1*t
        put(o, (math.cos(q['angle'])*q['reach']*spread, math.sin(q['angle'])*q['reach']*spread,
                .50 + .62*smooth(0, 1, t) + q['lift']*spread),
            (.17 + .15*smooth(0, .7, t))*q['size'], tuple(q['spin']))
        color = mix(mix(fx.WHITE_HOT, fx.AMBER, min(1, .45 + t)), mix(fx.EMBER, fx.RUST, .7), smooth(.35, 1, t))
        shade(o, color, 1 - .75*smooth(.55, 1, t), 2.4*(1 - t)**1.3 + .15, 0, 1)
    elif part == 'smoke':
        # Column: each puff belongs to a level; the lowest appears first and all keep rising together.
        start = .32 + .20*q['level']
        t = max(0., (p - start)/(1 - start))
        o.hide_render = p < start
        drift = .5 + q['level']
        put(o, (math.cos(q['angle'])*q['reach']*drift, math.sin(q['angle'])*q['reach']*drift,
                .20 + 1.25*q['level'] + .45*smooth(0, 1, t)),
            (.23 + .05*q['level'] + .12*t**.6)*q['size'], tuple(q['spin']))
        heat = (1 - smooth(0, .3, t))*(1 - q['level']*.5)
        color = mix(mix(fx.RUST, fx.AMBER, heat*.5), mix(fx.SOOT, fx.STEAM_DIM, .10), smooth(.05, .5, t))
        shade(o, color, .88*(1 - smooth(.45, 1, t)) + .01, 1.0*heat, 0, 1)
    elif part == 'ember':
        t = (k - 4)/(n - 5)
        loc = ballistic(q, p, t*.9, -.9) if k >= 4 else None
        o.hide_render = loc is None or k > 10
        if loc:
            put(o, (loc[0], loc[1], loc[2] + .85), .035*q['size']*(1 - .5*t))
            shade(o, mix(fx.AMBER, fx.EMBER, t), 1, 2.4*(1 - t) + .6)


fx.model = model
fx.POSERS = {ASSET: pose_sagger_death}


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
