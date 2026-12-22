"""Cinder / Lance weapon effects (GitHub #26, roadmap step S3): saved-source exporter. Offline art only.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- build [--source DRAFT]
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render \
      --mode review|verify|frames --output DIR [--source DRAFT]

Owner decisions 2026-12-22 (#26):
  cinder-impact  vapor burst + scorch: white-amber flash, rolling steam turning grey-white,
                 oxide-orange embers, short scorch ring.              128 px, 10 frames, 60 ms
  lance-shot     cyan induction slug: iron dart, cyan glow sheath, white-hot core,
                 ~1.5x the length of fc-tank-shot.                    128 px, 32 facings x 1
  lance-trail    small ionised cyan puff behind the slug.             64 px, 6 frames, 40 ms
  cinder-death   vapor tank rupture: amber flare, steam blast, ceramic shards.  128 px, 12 f, 80 ms
  lance-death    coil discharge: cyan arc ring, then iron fire.       128 px, 12 frames, 80 ms
All at scale 0.5, offset 0,0, the vehicle world scale (26.1 px/BU: ortho 4.9 at 128 px, 2.45 at 64 px).
Effect centre (sprite centre = engine position) is the world point (0, 0, 0.75), the camera target.
Shot forward is -Y like the vehicles, rendered at facing*11.25 degrees (packer maps 16..31,0..15).
tools/refine_visuals.py is imported unchanged for the studio, palette and material helpers.
Effects carry no ownership mask. No runtime file, sequence or rule is written by this tool.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import random
import sys
import traceback

import bpy


HERE = Path(__file__).resolve().parent
MOD = HERE.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


b = _load('kiln_fx_refine', HERE / 'refine_visuals.py')
provenance = _load('kiln_fx_provenance', HERE / 'provenance.py')
SOURCE = MOD / 'art/source/effects/kiln-weapon-fx.blend'
OUT = MOD / 'art/kiln-weapon-fx'
RENDERERS = (Path(__file__), HERE / 'refine_visuals.py', HERE / 'provenance.py')
CENTER = .75
PX_PER_BU = 128 / 4.9

# asset: (frames, facings, frame px, frame ms)
SPECS = {
    'cinder-impact': (10, 1, 128, 60),
    'lance-shot': (1, 32, 128, 40),
    'lance-trail': (6, 1, 64, 40),
    'cinder-death': (12, 1, 128, 80),
    'lance-death': (12, 1, 128, 80),
}
# review: key frames per asset as (facing, step); hero: one 4x close-up per asset.
REVIEW = {
    'cinder-impact': [(0, k) for k in (0, 2, 4, 6, 9)],
    'lance-shot': [(f, 0) for f in range(0, 32, 4)],
    'lance-trail': [(0, k) for k in (0, 2, 5)],
    'cinder-death': [(0, k) for k in (0, 3, 6, 9, 11)],
    'lance-death': [(0, k) for k in (0, 2, 5, 8, 11)],
}
HERO = {'cinder-impact': (0, 3), 'lance-shot': (28, 0), 'lance-trail': (0, 1),
        'cinder-death': (0, 3), 'lance-death': (0, 2)}
VERIFY = [('cinder-impact', 0, 4), ('lance-shot', 8, 0), ('lance-death', 0, 2)]

# Kiln effect palette (linear RGB).
WHITE_HOT = (1, .86, .62)
AMBER = (1, .36, .05)
EMBER = (1, .22, .03)
STEAM = (.70, .70, .67)
STEAM_DIM = (.40, .40, .38)
SOOT = (.05, .045, .04)
CYAN = (.18, .80, 1)
CYAN_PALE = (.62, .95, 1)
CYAN_DIM = (.20, .42, .48)
IRON = (.10, .13, .14)
CERAMIC = (.42, .39, .31)
RUST = (.30, .065, .028)

SCENE = None
STATE = {}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def smooth(a, z, x):
    t = min(1, max(0, (x - a) / (z - a))) if z != a else float(x >= a)
    return t*t*(3 - 2*t)


def mix(c0, c1, t):
    return tuple(a + (b2 - a)*t for a, b2 in zip(c0, c1))


# ---------------------------------------------------------------- build

def fx_material(name):
    m = bpy.data.materials.new('FX ' + name)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Roughness'].default_value = .9
    return m


def lumps():
    tex = bpy.data.textures.get('FX vapor lumps') or bpy.data.textures.new('FX vapor lumps', 'CLOUDS')
    tex.noise_scale = .55
    tex.noise_depth = 2
    return tex


def particle(asset, part, index, shape='puff', params=None):
    if shape in ('puff', 'sphere'):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3 if shape == 'puff' else 2, radius=1)
    elif shape == 'shard':
        bpy.ops.mesh.primitive_cube_add(size=1)
    elif shape == 'disk':
        bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=1, depth=.02)
    elif shape == 'ring':
        bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=.06, major_segments=48, minor_segments=8)
    elif shape == 'dart':
        bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=.075, radius2=.035, depth=.62)
    else:
        raise ValueError(shape)
    o = bpy.context.object
    o.name = f'FX {asset} {part} {index:02d}'
    o['fc_asset'], o['fc_part'], o['fc_index'] = asset, part, index
    o['fc_params'] = json.dumps(params or {})
    if shape == 'puff':
        mod = o.modifiers.new('Vapor lumps', 'DISPLACE')
        mod.texture = lumps()
        mod.texture_coords = 'LOCAL'
        mod.strength = .32
        mod.mid_level = .5
        bpy.ops.object.shade_smooth()
    o.data.materials.append(fx_material(o.name))
    return o


def model():
    rng = random.Random(2612)

    def radial(n, jitter=.35):
        out = []
        for i in range(n):
            a = (i + rng.uniform(-jitter, jitter)) * math.tau / n
            out.append(a)
        rng.shuffle(out)
        return out

    # Cinder impact: flash, scorch, glowing rim, steam puffs, embers.
    particle('cinder-impact', 'flash', 0, 'sphere')
    particle('cinder-impact', 'scorch', 0, 'disk')
    particle('cinder-impact', 'rim', 0, 'ring')
    for i, a in enumerate(radial(12)):
        particle('cinder-impact', 'steam', i, 'puff', dict(
            angle=a, reach=rng.uniform(.45, 1), size=rng.uniform(.75, 1.2), rise=rng.uniform(.3, 1),
            spin=[rng.uniform(0, math.tau) for _ in range(3)], late=rng.uniform(0, .15)))
    for i, a in enumerate(radial(10, .5)):
        particle('cinder-impact', 'ember', i, 'sphere', dict(
            angle=a, speed=rng.uniform(.8, 1.35), up=rng.uniform(.6, 1.3), size=rng.uniform(.8, 1.2)))

    # Lance shot: iron dart, white-hot tip core, cyan sheath and rear glow.
    particle('lance-shot', 'dart', 0, 'dart')
    particle('lance-shot', 'core', 0, 'sphere')
    particle('lance-shot', 'sheath', 0, 'sphere')
    particle('lance-shot', 'tail', 0, 'sphere')

    # Lance trail: one ionised puff and four sparks.
    particle('lance-trail', 'puff', 0, 'puff', dict(spin=[.4, 1.3, 2.2]))
    for i, a in enumerate(radial(4, .2)):
        particle('lance-trail', 'spark', i, 'sphere', dict(angle=a, up=rng.uniform(-.3, .6)))

    # Cinder death: flare, steam blast, smoke, ceramic shards, embers.
    particle('cinder-death', 'flash', 0, 'sphere')
    particle('cinder-death', 'scorch', 0, 'disk')
    for i, a in enumerate(radial(16)):
        particle('cinder-death', 'steam', i, 'puff', dict(
            angle=a, reach=rng.uniform(.5, 1), size=rng.uniform(.75, 1.25), rise=rng.uniform(.3, 1.1),
            spin=[rng.uniform(0, math.tau) for _ in range(3)], smoke=i % 3 == 0))
    for i, a in enumerate(radial(10, .5)):
        particle('cinder-death', 'shard', i, 'shard', dict(
            angle=a, speed=rng.uniform(.9, 1.5), up=rng.uniform(.8, 1.6), size=rng.uniform(.7, 1.3),
            spin=[rng.uniform(-6, 6) for _ in range(3)], rust=i % 3 == 0))
    for i, a in enumerate(radial(8, .5)):
        particle('cinder-death', 'ember', i, 'sphere', dict(
            angle=a, speed=rng.uniform(.9, 1.5), up=rng.uniform(.8, 1.5), size=rng.uniform(.8, 1.2)))

    # Lance death: core flash, expanding arc ring, crackle flecks, iron fire, iron chunks.
    particle('lance-death', 'flash', 0, 'sphere')
    particle('lance-death', 'scorch', 0, 'disk')
    particle('lance-death', 'arc', 0, 'ring')
    for i, a in enumerate(radial(10, .4)):
        particle('lance-death', 'fleck', i, 'sphere', dict(angle=a, seed=rng.randrange(1 << 30)))
    for i, a in enumerate(radial(12)):
        particle('lance-death', 'fire', i, 'puff', dict(
            angle=a, reach=rng.uniform(.2, .8), size=rng.uniform(.7, 1.15), rise=rng.uniform(.5, 1.3),
            spin=[rng.uniform(0, math.tau) for _ in range(3)], late=rng.uniform(0, .12)))
    for i, a in enumerate(radial(6, .5)):
        particle('lance-death', 'chunk', i, 'shard', dict(
            angle=a, speed=rng.uniform(.8, 1.3), up=rng.uniform(.9, 1.5), size=rng.uniform(.8, 1.2),
            spin=[rng.uniform(-6, 6) for _ in range(3)]))


def build():
    """Create a new owned scene; refuse to replace any saved source."""
    global SCENE
    if STATE.get('running'):
        raise RuntimeError('A batch is already running')
    if SOURCE.exists() or SCENE is not None:
        raise FileExistsError('Source/module already exists: use load_source() in a fresh module')
    previous = bpy.context.window.scene
    try:
        SCENE = b.studio('Kiln weapon effects')
        SCENE.name = 'FC Kiln weapon effects'
        SCENE['fc_asset'] = 'kiln-weapon-fx'
        SCENE['fc_review_only'] = True
        SCENE['fc_forward'] = '-Y'
        SCENE['fc_scale'] = .5
        SCENE['fc_offset'] = [0, 0]
        SCENE['fc_specs'] = json.dumps(SPECS)
        SCENE['fc_version'] = 1
        SCENE.cycles.seed = 26
        SCENE.cycles.samples = 96
        SCENE.cycles.transparent_max_bounces = 128  # stacked vapor puffs turn black at the default 8
        root = b.empty('FX effect centre')
        root['fc_root'] = 'centre'
        root.location = (0, 0, CENTER)
        model()
        for o in SCENE.objects:
            if 'fc_asset' in o:
                o.parent = root
        bpy.context.view_layer.update()
        SOURCE.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(SOURCE), {SCENE}, fake_user=True, compress=True)
        return {'source': str(SOURCE), 'objects': len(SCENE.objects), 'scene': SCENE.name, 'sha256': sha(SOURCE)}
    finally:
        bpy.context.window.scene = previous


def load_source():
    global SCENE
    if SCENE is not None:
        raise RuntimeError('Use a fresh module when loading saved sources')
    with bpy.data.libraries.load(str(SOURCE), link=False) as (src, dst):
        if len(src.scenes) != 1:
            raise ValueError('Expected one owned effects scene')
        dst.scenes = src.scenes
    SCENE = dst.scenes[0]
    if SCENE.get('fc_asset') != 'kiln-weapon-fx':
        raise ValueError('Wrong source asset')
    if json.loads(SCENE['fc_specs']) != {k: list(v) for k, v in SPECS.items()}:
        raise ValueError('Saved source specs differ from the tool')
    found = {o['fc_asset'] for o in SCENE.objects if 'fc_asset' in o}
    if found != set(SPECS):
        raise ValueError('Missing effect assets in source: ' + repr(set(SPECS) - found))
    return {'scene': SCENE.name, 'objects': len(SCENE.objects)}


# ---------------------------------------------------------------- pose

def shade(o, color, alpha=1., emission=0., metal=0., rough=.9):
    p = o.data.materials[0].node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Emission Color'].default_value = (*color, 1)
    p.inputs['Emission Strength'].default_value = emission
    p.inputs['Alpha'].default_value = max(0., min(1., alpha))
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough


def put(o, loc, scale, rot=(0, 0, 0)):
    o.location = loc
    o.scale = scale if isinstance(scale, (tuple, list)) else (scale, scale, scale)
    o.rotation_euler = rot


def ballistic(q, p, t, ground=-.02):
    """Outward throw with gravity; returns (x, y, z) relative to the centre or None once landed."""
    d = q['speed']*1.25*t
    z = q['up']*1.6*t - 2.6*t*t
    if t > .1 and z < ground:
        return None
    return (math.cos(q['angle'])*d, math.sin(q['angle'])*d, z)


def pose_cinder_impact(o, part, q, k, n):
    p = k/(n - 1)
    if part == 'flash':
        o.hide_render = k > 2
        put(o, (0, 0, .12), (.42, .34, .26)[min(k, 2)])
        shade(o, (mix(WHITE_HOT, AMBER, .25), mix(WHITE_HOT, AMBER, .6), AMBER)[min(k, 2)], (1, .9, .7)[min(k, 2)], (2.2, 1.8, 1.4)[min(k, 2)])
    elif part == 'scorch':
        o.hide_render = False
        r = .62*smooth(0, .25, p + .08)
        put(o, (0, 0, -.01), (max(r, .05), max(r, .05), 1))
        shade(o, SOOT, .78*(1 - smooth(.6, 1, p)) + .04, 0)
    elif part == 'rim':
        o.hide_render = k == 0 or k > 5
        r = .25 + .45*smooth(0, .45, p)
        put(o, (0, 0, .01), (r, r, .6))
        shade(o, mix(AMBER, EMBER, p*1.6), 1 - smooth(.15, .55, p), 1.6)
    elif part == 'steam':
        t = max(0., p - q['late'])
        o.hide_render = p < q['late']
        out = (.12 + .78*smooth(0, .7, t + .05))*q['reach']
        z = .08 + q['rise']*.75*smooth(0, 1, t) + .1*t
        put(o, (math.cos(q['angle'])*out, math.sin(q['angle'])*out*.85, z),
            (.11 + .30*t**.6)*q['size'], tuple(q['spin']))
        heat = 1 - smooth(0, .32, t)
        color = mix(mix(STEAM, STEAM_DIM, smooth(.45, 1, t)), AMBER, heat*.55)
        shade(o, color, .82*(1 - smooth(.4, 1 - q['late'], t)) + .012, 1.4*heat, 0, 1)
    elif part == 'ember':
        loc = ballistic(q, p, p*1.15)
        o.hide_render = loc is None or p > .8
        if loc:
            put(o, loc, .042*q['size']*(1 - .5*p))
            shade(o, mix(AMBER, EMBER, p), 1, 2.2*(1 - p) + .8)


def pose_lance_shot(o, part, q, k, n):
    o.hide_render = False
    if part == 'dart':
        # Cone axis is +Z: tip toward -Y.
        put(o, (0, -.04, 0), 1, (math.pi/2, 0, 0))
        shade(o, IRON, 1, .0, .7, .45)
    elif part == 'core':
        put(o, (0, -.29, 0), (.065, .13, .065))
        shade(o, (1, .97, .9), 1, 3)
    elif part == 'sheath':
        put(o, (0, -.02, 0), (.15, .40, .15))
        shade(o, CYAN, .5, 1.6)
    elif part == 'tail':
        put(o, (0, .30, 0), (.085, .22, .085))
        shade(o, CYAN, .4, 1.3)


def pose_lance_trail(o, part, q, k, n):
    p = k/(n - 1)
    if part == 'puff':
        o.hide_render = False
        put(o, (0, 0, .03*k), .12 + .28*p**.8, tuple(q['spin']))
        color = mix(CYAN_PALE, CYAN_DIM, smooth(0, .7, p))
        shade(o, color, .85*(1 - smooth(.25, 1, p)) + .025, 1.8*(1 - smooth(0, .6, p)) + .3, 0, 1)
    elif part == 'spark':
        o.hide_render = k > 3
        d = .13 + .50*p
        put(o, (math.cos(q['angle'])*d, math.sin(q['angle'])*d, q['up']*d*.6), .026*(1 - .5*p))
        shade(o, CYAN_PALE, 1, 2.2*(1 - p) + .8)


def pose_cinder_death(o, part, q, k, n):
    p = k/(n - 1)
    if part == 'flash':
        o.hide_render = k > 2
        put(o, (0, 0, .3), (.80, .65, .40)[min(k, 2)])
        shade(o, (mix(WHITE_HOT, AMBER, .25), mix(WHITE_HOT, AMBER, .6), AMBER)[min(k, 2)], (1, .9, .7)[min(k, 2)], (2.2, 1.8, 1.4)[min(k, 2)])
    elif part == 'scorch':
        o.hide_render = False
        r = 1.0*smooth(0, .2, p + .05)
        put(o, (0, 0, -.01), (max(r, .08), max(r, .08), 1))
        shade(o, SOOT, .8*(1 - smooth(.65, 1, p)) + .04, 0)
    elif part == 'steam':
        o.hide_render = False
        out = (.15 + 1.05*smooth(0, .55, p + .04))*q['reach']
        z = .15 + q['rise']*1.15*smooth(0, 1, p) + .12*p
        put(o, (math.cos(q['angle'])*out, math.sin(q['angle'])*out*.85, z),
            (.16 + .42*p**.55)*q['size'], tuple(q['spin']))
        heat = 1 - smooth(0, .28, p)
        cool = SOOT if q['smoke'] else STEAM_DIM
        color = mix(mix(STEAM, cool, smooth(.3, .9, p)), AMBER, heat*.55)
        shade(o, color, .88*(1 - smooth(.5, 1, p)) + .012, 1.5*heat, 0, 1)
    elif part in ('shard', 'ember'):
        loc = ballistic(q, p, p*(1.0 if part == 'shard' else 1.15))
        o.hide_render = loc is None or p > (.62 if part == 'shard' else .75)
        if loc and part == 'shard':
            s = .075*q['size']
            put(o, loc, (s, s*.6, s*.25), tuple(v*p for v in q['spin']))
            shade(o, RUST if q['rust'] else CERAMIC, 1, 0, .1, .7)
        elif loc:
            put(o, loc, .045*q['size']*(1 - .5*p))
            shade(o, mix(AMBER, EMBER, p), 1, 2.2*(1 - p) + .8)


def pose_lance_death(o, part, q, k, n):
    p = k/(n - 1)
    if part == 'flash':
        o.hide_render = k > 1
        put(o, (0, 0, .35), (.62, .42)[min(k, 1)])
        shade(o, (CYAN_PALE, CYAN)[min(k, 1)], (1, .8)[min(k, 1)], (2.4, 1.8)[min(k, 1)])
    elif part == 'scorch':
        o.hide_render = False
        r = .85*smooth(0, .25, p + .05)
        put(o, (0, 0, -.01), (max(r, .08), max(r, .08), 1))
        shade(o, SOOT, .8*(1 - smooth(.65, 1, p)) + .04, 0)
    elif part == 'arc':
        o.hide_render = k > 4
        r = .30 + 1.25*smooth(0, .36, p)
        put(o, (0, 0, .22), (r, r, .8 - .4*p))
        shade(o, mix(CYAN_PALE, CYAN, smooth(0, .25, p)), 1 - smooth(.15, .38, p) + .1, 1.4 + .8*(1 - p))
    elif part == 'fleck':
        o.hide_render = k > 4
        jr = random.Random(q['seed'] + k)
        d = .25 + 1.1*smooth(0, .36, p) + jr.uniform(-.12, .12)
        a = q['angle'] + jr.uniform(-.25, .25)
        put(o, (math.cos(a)*d, math.sin(a)*d, .22 + jr.uniform(-.05, .35)),
            (.02, .02, jr.uniform(.08, .16)), (jr.uniform(-1, 1), jr.uniform(-1, 1), 0))
        shade(o, CYAN_PALE, 1, 2.4)
    elif part == 'fire':
        start = .18 + q['late']
        t = max(0., (p - start)/(1 - start))
        o.hide_render = p < start
        out = (.1 + .55*smooth(0, .6, t))*q['reach']
        z = .1 + q['rise']*1.1*smooth(0, 1, t)
        put(o, (math.cos(q['angle'])*out, math.sin(q['angle'])*out*.85, z),
            (.14 + .30*t**.6)*q['size'], tuple(q['spin']))
        flame = 1 - smooth(.1, .5, t)
        color = mix(mix(IRON, SOOT, .5), mix(AMBER, WHITE_HOT, .25), flame)
        shade(o, color, .9*(1 - smooth(.5, 1, t)) + .012, 1.6*flame, 0, 1)
    elif part == 'chunk':
        loc = ballistic(q, p, p*.95)
        o.hide_render = loc is None or p > .8
        if loc:
            s = .085*q['size']
            put(o, loc, (s, s*.7, s*.45), tuple(v*p for v in q['spin']))
            shade(o, mix(IRON, AMBER, .25*(1 - p)), 1, 1.5*(1 - p), .6, .55)


POSERS = {'cinder-impact': pose_cinder_impact, 'lance-shot': pose_lance_shot, 'lance-trail': pose_lance_trail,
          'cinder-death': pose_cinder_death, 'lance-death': pose_lance_death}


def pose(asset, facing, step, hero=False):
    count, facings, size, _ = SPECS[asset]
    if not (0 <= step < count and 0 <= facing < facings):
        raise ValueError((asset, facing, step))
    for o in SCENE.objects:
        if o.get('fc_root') == 'centre':
            o.rotation_euler = (0, 0, math.radians(facing*11.25))
        if 'fc_asset' not in o:
            continue
        if o['fc_asset'] != asset:
            o.hide_render = True
            continue
        POSERS[asset](o, o['fc_part'], json.loads(o['fc_params']), step, count)
    s = SCENE
    s.render.resolution_x = s.render.resolution_y = size*4 if hero else size
    s.render.resolution_percentage = 100
    s.camera.data.ortho_scale = size/PX_PER_BU
    bpy.context.view_layer.update()


# ---------------------------------------------------------------- render

def isolated_output(mode, output):
    if mode != 'verify':
        return Path(output) if output else OUT
    if not output or not provenance.isolated(output, OUT):
        raise ValueError(f'verify renders need an explicit output directory outside {OUT}')
    return Path(output)


def jobs(mode):
    if mode == 'review':
        return ([(a, f, k, False) for a, keys in REVIEW.items() for f, k in keys] +
                [(a, f, k, True) for a, (f, k) in HERO.items()])
    if mode == 'verify':
        return [(a, f, k, False) for a, f, k in VERIFY]
    if mode == 'frames':
        return [(a, f, k, False) for a, (count, facings, *_) in SPECS.items()
                for f in range(facings) for k in range(count)]
    raise ValueError(mode)


def frame_path(asset, facing, step, hero):
    count = SPECS[asset][0]
    return Path('heroes' if hero else 'frames') / asset / f'{facing*count + step:03d}.png'


def render(mode='review', output=None):
    if SCENE is None:
        raise RuntimeError('Build or load the saved source first')
    if STATE.get('running'):
        raise RuntimeError('A batch is already running')
    output = isolated_output(mode, output)
    if (output / (mode + '-status.json')).exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    output.mkdir(parents=True, exist_ok=True)
    queue = jobs(mode)
    previous = bpy.context.window.scene
    s = SCENE
    rest = (s.render.resolution_x, s.render.resolution_y, s.render.filepath, s.camera.data.ortho_scale)
    STATE.clear()
    STATE.update(running=True, mode=mode, done=0, total=len(queue), error=None, outputs=[],
                 specs=SPECS, px_per_bu=PX_PER_BU, source_sha256=sha(SOURCE),
                 scripts={p.name: sha(p) for p in RENDERERS}, blender=bpy.app.version_string)

    def status():
        p = output / (mode + '-status.json')
        tmp = p.with_suffix('.tmp')
        tmp.write_text(json.dumps(STATE, indent=2) + '\n')
        tmp.replace(p)

    try:
        status()
        bpy.context.window.scene = s
        for asset, facing, step, hero in queue:
            pose(asset, facing, step, hero)
            rel = frame_path(asset, facing, step, hero)
            path = output / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            STATE['outputs'].append(rel.as_posix())
            STATE['done'] += 1
            if STATE['done'] % 8 == 0:
                status()
        STATE['running'] = False
    except Exception:
        STATE.update(running=False, error=traceback.format_exc())
        raise
    finally:
        s.render.resolution_x, s.render.resolution_y, s.render.filepath, s.camera.data.ortho_scale = rest
        bpy.context.window.scene = previous
        status()
    return {k: STATE[k] for k in ('mode', 'done', 'total', 'error', 'blender')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--mode', choices=('review', 'verify', 'frames'), default='review')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source', type=Path, default=SOURCE,
                        help='draft source for look iteration (default: the reviewed source path)')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    SOURCE = args.source.resolve()
    if args.command == 'build':
        print(json.dumps(build()))
    else:
        load_source()
        print(json.dumps(render(args.mode, args.output)))
