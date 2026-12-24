"""Crucible Spire effects (GitHub #22, step A): induction arc segments and arc impact. Saved-source exporter.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- build [--source DRAFT]
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render \
      --mode review|verify|frames --output DIR [--source DRAFT]

Owner decisions 2026-12-24 (#22 step A):
  spire-arc     segment sprites for the engine's TeslaZap projectile (OpenRA.Mods.Cnc TeslaZapRenderable),
                which walks a jagged path in 8 px screen steps and draws one sprite per step, centred on the
                step. Frames 0-3 = `bright` (white-hot core in a pale cyan sheath), frames 4-7 = `dim` (wide
                soft teal halo). Frame index within each group = the engine's step orientation:
                0 = screen (+8,+8) "\\", 1 = (8,0) horizontal, 2 = (0,8) vertical, 3 = (-8,+8) "/".
                Segments are drawn in the camera plane and overlap their neighbours.   32 px, 8 frames
  spire-impact  arc strike: white-cyan flash, branching crackle strands, cyan sparks, a small soot
                scorch and a thin oxide smoke wisp that fades out.                   64 px, 6 frames, 40 ms

tools/kiln_weapon_fx_visuals.py (#26, accepted) is loaded unchanged as a module; its globals
(SOURCE, OUT, SPECS, REVIEW, HERO, VERIFY, RENDERERS, model, POSERS) are pointed at these assets,
so build/render/receipts/verify isolation come from it as is (same as tools/flue_burst_visuals.py).
Scale 0.5, offset 0,0, vehicle world scale (26.1 px/BU). No ownership mask. No runtime file is written.
"""
from pathlib import Path
import argparse
import importlib.util
import json
import math
import random
import sys

from mathutils import Vector

HERE = Path(__file__).resolve().parent
MOD = HERE.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fx = _load('spire_fx_host', HERE / 'kiln_weapon_fx_visuals.py')
ARC, IMPACT = 'spire-arc', 'spire-impact'
fx.SOURCE = MOD / 'art/source/effects/spire-fx.blend'
fx.OUT = MOD / 'art/spire-fx'
fx.SPECS = {ARC: (8, 1, 32, 40), IMPACT: (6, 1, 64, 40)}
fx.REVIEW = {ARC: [(0, k) for k in range(8)], IMPACT: [(0, k) for k in (0, 1, 2, 3, 5)]}
fx.HERO = {ARC: (0, 0), IMPACT: (0, 1)}
fx.VERIFY = [(ARC, 0, 3), (ARC, 0, 5), (IMPACT, 0, 2)]
fx.RENDERERS = (Path(__file__), HERE / 'kiln_weapon_fx_visuals.py', HERE / 'refine_visuals.py',
                HERE / 'provenance.py')
smooth, mix, put, shade = fx.smooth, fx.mix, fx.put, fx.shade

# Screen axes in world space for the studio camera (camera at (0,-8,8) looking at (0,0,.75)).
_FWD = (Vector((0, 0, .75)) - Vector((0, -8, 8))).normalized()
RIGHT = Vector((1, 0, 0))
DOWN = -RIGHT.cross(_FWD).normalized()          # screen-down, in the camera plane (RIGHT x FWD = up)
# Engine step orientation -> screen direction (x right, y down) and on-screen step length.
STEPS = {0: (1, 1), 1: (1, 0), 2: (0, 1), 3: (-1, 1)}
SEG_PX = {0: 31, 1: 24, 2: 24, 3: 31}           # full span in PNG px (scale 0.5): the step is 11.3 / 8 screen px
SUBS = 3                                         # overlapping ellipsoids per strand -> flat capsule profile
PX = 1 / fx.PX_PER_BU


def seg_axis(orient):
    sx, sy = STEPS[orient]
    return (RIGHT * sx + DOWN * sy).normalized()


def model():
    # Arc: per orientation a core, a sheath (bright frames) and a halo + faint core (dim frames).
    for orient in range(4):
        for part in ('core', 'sheath', 'halo', 'thread'):
            for sub in range(SUBS):
                fx.particle(ARC, part, orient * SUBS + sub, 'sphere', dict(orient=orient, sub=sub))
    # Impact.
    rng = random.Random(2222)
    fx.particle(IMPACT, 'flash', 0, 'sphere')
    fx.particle(IMPACT, 'scorch', 0, 'disk')
    for i in range(6):
        a = (i + rng.uniform(-.3, .3)) * math.tau / 6
        bend = rng.uniform(-.7, .7)
        lift = rng.uniform(-.1, .35)
        for seg in range(2):
            fx.particle(IMPACT, 'crackle', i * 2 + seg, 'sphere',
                        dict(angle=a, bend=bend, lift=lift, seg=seg, reach=rng.uniform(.75, 1)))
    for i in range(8):
        fx.particle(IMPACT, 'spark', i, 'sphere', dict(
            angle=(i + rng.uniform(-.3, .3)) * math.tau / 8, speed=rng.uniform(.55, .9), up=rng.uniform(.6, 1.1),
            size=rng.uniform(.8, 1.2)))
    for i in range(3):
        fx.particle(IMPACT, 'smoke', i, 'puff', dict(
            angle=i * math.tau / 3 + rng.uniform(-.4, .4), rise=rng.uniform(.6, 1),
            spin=[rng.uniform(0, math.tau) for _ in range(3)]))


def strand(o, start, end, radius):
    """Stretch a unit sphere into a capsule from start to end (centre-relative world coordinates)."""
    start, end = Vector(start), Vector(end)
    axis = end - start
    rot = Vector((0, 1, 0)).rotation_difference(axis.normalized()).to_euler()
    put(o, tuple((start + end) / 2), (radius, axis.length / 2, radius), tuple(rot))


def pose_arc(o, part, q, k, n):
    orient, bright = k % 4, k < 4
    show = q['orient'] == orient and (part in ('core', 'sheath')) == bright
    o.hide_render = not show
    if not show:
        return
    r = {'core': 1.3, 'sheath': 3.0, 'halo': 4.6, 'thread': 1.0}[part] * PX
    # Each of the SUBS pieces spans half the strand, centred at -1/4, 0, +1/4 of the full span
    # (the end caps keep the ellipsoid taper, so the visible span is about SEG_PX).
    span = seg_axis(orient) * ((SEG_PX[orient] - .8 * r / PX) * PX)
    centre = span * ((q['sub'] - (SUBS - 1) / 2) / (2 * (SUBS - 1)))
    strand(o, centre - span / 4, centre + span / 4, r)
    if part == 'core':
        shade(o, mix(fx.WHITE_HOT, fx.CYAN_PALE, .35), 1, 2.0)
    elif part == 'sheath':
        shade(o, fx.CYAN, .55, .9)
    elif part == 'halo':
        shade(o, mix(fx.CYAN, fx.CYAN_DIM, .3), .40, .8)
    else:
        shade(o, fx.CYAN_PALE, .8, 1.1)


def pose_impact(o, part, q, k, n):
    p = k / (n - 1)
    hub = Vector((0, 0, .22))
    if part == 'flash':
        o.hide_render = k > 1
        put(o, tuple(hub), (.17, .11)[min(k, 1)])
        shade(o, (mix(fx.WHITE_HOT, fx.CYAN_PALE, .5), fx.CYAN)[min(k, 1)], (1, .7)[min(k, 1)], (2.2, 1.3)[min(k, 1)])
    elif part == 'scorch':
        o.hide_render = False
        rad = .12 + .26 * smooth(0, .3, p)
        put(o, (0, 0, -.01), (rad, rad, 1))
        shade(o, fx.SOOT, .7 * (1 - smooth(.4, 1, p)) + .02, 0)
    elif part == 'crackle':
        o.hide_render = k > 2
        if o.hide_render:
            return
        jr = random.Random(int(q['angle'] * 1000) + k)
        length = (.22 + .26 * smooth(0, .4, p)) * q['reach']
        a = q['angle'] + jr.uniform(-.12, .12)
        mid = hub + Vector((math.cos(a) * length * .5, math.sin(a) * length * .5, q['lift'] * length * .5))
        bent = a + q['bend'] * .6
        tip = mid + Vector((math.cos(bent) * length * .5, math.sin(bent) * length * .5, q['lift'] * length * .3 - .05))
        start, end = (hub, mid) if q['seg'] == 0 else (mid, tip)
        strand(o, start, end, (.022, .018, .012)[k])
        shade(o, mix(fx.CYAN_PALE, fx.CYAN, .5 * k), 1, (2.4, 1.8, 1.2)[k])
    elif part == 'spark':
        loc = fx.ballistic(q, p, p * .85)
        o.hide_render = loc is None or k > 4
        if loc:
            s = .028 * q['size'] * (1 - .5 * p)
            put(o, (loc[0], loc[1], loc[2] + hub.z), s)
            shade(o, mix(fx.CYAN_PALE, fx.CYAN, p), 1, 2.0 * (1 - .6 * p))
    elif part == 'smoke':
        t = max(0., (p - .25) / .75)
        o.hide_render = p < .25
        out = .08 + .14 * t
        put(o, (math.cos(q['angle']) * out, math.sin(q['angle']) * out, .12 + .38 * q['rise'] * t),
            .06 + .10 * t, tuple(q['spin']))
        shade(o, mix(mix(fx.SOOT, fx.STEAM_DIM, .35), fx.RUST, .15), .45 * (1 - smooth(.2, 1, t)) + .01, 0, 0, 1)


fx.model = model
fx.POSERS = {ARC: pose_arc, IMPACT: pose_impact}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--mode', choices=('review', 'verify', 'frames'), default='review')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source', type=Path, default=fx.SOURCE)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    fx.SOURCE = args.source.resolve()
    if args.command == 'build':
        print(json.dumps(fx.build()))
    else:
        fx.load_source()
        print(json.dumps(fx.render(args.mode, args.output)))
