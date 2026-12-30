"""Sounding Tower animation (GitHub #29, step A): turning head, running light and build-up. Offline frames only.

Blender CLI: --background --factory-startup --python this_file -- prepare [--source DRAFT]
             --background --factory-startup --python this_file -- render --mode samples|sprites|verify
                 [--output DIR] [--source DRAFT]

The accepted tools/flak_animation.py is loaded unchanged and driven through its module globals,
like tools/silo_animation.py: m (the Sounder-patched flak_visuals from tools/sounder_visuals.py,
whose RENDERERS also list this wrapper so the host receipt hashes it), STATIC, SOURCE, OUT, LAYERS,
TICK_MS, prepare_source, pose and jobs_for. The host's load_source, start_render, receipts and
isolated-output guards are used as they are.

The head is its own layer because it must stop when the tower has no power (WithIdleOverlay can
pause); the tower's running light is the body layer. The step-S model is never changed.

Owner decision 2026-12-29 (#29 step A), picked from rendered previews: "turn and listen".
  head / damaged-head   68 pictures played in the 100-step HEAD_ORDER at 80 ms (8.0 s per turn): four
                        quarter turns, each followed by a pause in which the jaws twitch once. Pictures
                        0, 17, 34 and 51 are the rest poses at facings 0, 8, 16 and 24 (as in step S).
                        The damaged head turns unevenly.
  idle / damaged-idle   8 frames, 100 ms: a bright band runs up the slit; damaged lights flicker.
  waves / damaged-waves 41 pictures (0 is empty) in the 100-step WAVES_ORDER at 80 ms, over the head: flat
                        sound rings spread from the head during each pause ("rings around the tower", also
                        picked from previews). Damaged: one weak, flickering ring. An own layer, so it can
                        be hidden without power. The rings are made at render time; the head hides them
                        as a holdout, so the source file holds only the tower.
  make                  14 frames, 100 ms: the monolith rises (0-5), crown and slit (6), banners (7), bearing
                        and mount (8), closed jaws (9) that open (10-12), lights (13).
--part I/N renders every N-th frame only; "merge" joins such parts into one complete batch.
256x256 RGBA, scale 0.5, offset (0,-14), ortho 9.8.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import shutil
import sys

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
MOD = HERE.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


sv = _load('sounder_visuals_animhost', HERE / 'sounder_visuals.py')
a = _load('flak_animation_sounderhost', HERE / 'flak_animation.py')
m = sv.f
m.RENDERERS = m.RENDERERS + (Path(__file__),)

IDLE = 8
TURN = 14                                                       # pictures per quarter turn
TWITCH = (5, 9, 4)                                              # jaw closing angles during a pause
QUARTER = TURN + len(TWITCH)
HEAD = 4 * QUARTER
JERK = (0, .1, .5, .2, -.3, -.1, .6, .9, .3, -.4, -.2, .4, .3, 0)       # damaged head, added to the facing
WAVE_TICKS = 10                                                 # a pause is 11 ticks; the first has no ring
WAVES = 1 + 4 * WAVE_TICKS
WAVE_STARTS, WAVE_LIFE = (1, 4), 7                              # two rings per pause, in ticks
WAVE_FLICKER = (.45, .5, .15, .5, .4, .1, .4, .3, .06, .15)     # the single ring of a damaged tower
LAYERS = {'idle': (1, IDLE), 'damaged-idle': (1, IDLE), 'head': (1, HEAD), 'damaged-head': (1, HEAD),
          'waves': (1, WAVES), 'damaged-waves': (1, WAVES), 'make': (1, 14)}
TICK_MS = {'idle': 100, 'damaged-idle': 100, 'head': 80, 'damaged-head': 80, 'waves': 80, 'damaged-waves': 80, 'make': 100}
RISING = {1: .62, 2: sv.WAIST, 3: 1.55, 4: 2.15, 5: 2.70}      # height of the raw monolith per make frame
CLOSED = {9: 33, 10: 23, 11: 11}                               # jaw closing angle per make frame (degrees)
PART = (0, 1)
LIGHT = LAYERS['make'][1] - 1
DARK_PARTS = ('slit glow', 'needle heart')                      # unlit until the last make frame
STAGES = {
    0: ('iron footing', 'stone footing'),
    1: ('footing anchor',),
    2: ('slit step',),
    4: ('flank slab',),
    5: ('front fin',),
    6: ('monolith ', 'slit frame', 'slit opening'),
    7: ('banner ', 'crown '),
    8: ('head bearing', 'head mount'),
    9: ('jaw ', 'needle'),
    LIGHT: ('slit glow', 'needle heart'),
}


def stage_of(o):
    part = o.get('fc_part', '')
    if o.get('fc_damage_only'):
        return 0                                                # hidden in every intact frame anyway
    if part.startswith(DARK_PARTS):
        return LIGHT
    return next((k for k, names in STAGES.items() if part.startswith(names)), None)


def section(z):
    """Outline of the monolith at height z, as modelled in step S."""
    lower, upper = (((2.74, 2.60, .30, .30), (2.34, 2.20, sv.WAIST, .26)) if z <= sv.WAIST
                    else ((2.34, 2.20, sv.WAIST, .26), (1.54, 1.50, 2.78, .20)))
    t = (z - lower[2]) / (upper[2] - lower[2])
    w, l, cut = (lower[i] + (upper[i] - lower[i]) * t for i in (0, 1, 3))
    return sv.ring(0, sv.TY, w, l, z, cut), sv.ring(0, sv.TY, w - .34, l - .34, z + .004, cut * .8)


def prepare_source():
    """Load the S-accepted static model, tag the make frame of every part, give each slit light its own
    material, add the half-built monolith (construction only), and save a NEW library."""
    if a.SOURCE.exists():
        raise FileExistsError('Animated source already exists; load_source() preserves edits')
    m.SOURCE = a.STATIC
    m.load_source()
    previous = bpy.context.window.scene
    try:
        s = m.SCENE
        bpy.context.window.scene = s
        s.name = 'FC Sounding Tower animated offline source'
        s['fc_animation_version'] = 1
        s['fc_static_source_sha256'] = sha(a.STATIC)
        missing = []
        for o in s.objects:
            if o.type not in ('MESH', 'CURVE'):
                continue
            stage = stage_of(o)
            if stage is None:
                missing.append(o.get('fc_part') or o.name)
            o['fc_stage'] = stage if stage is not None else 0
            if 'fc_slit' in o:
                mat = o.data.materials[0].copy()
                mat.name = f"Sounder slit light {o['fc_slit']}"
                mat['fc_base_emission'] = mat.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value
                o.data.materials[0] = mat
        if missing:
            raise ValueError('Parts without a make frame: ' + repr(sorted(set(missing))))
        sv.d.SCENE = s
        sv.d.ROOT = next(o for o in s.objects if o.get('fc_root') == 'ground')
        sv.gp.bind(sv.d)
        material = lambda part: next(o for o in s.objects if o.get('fc_part') == part).data.materials[0]
        for step, z in RISING.items():
            rings = [section(.30)[0]] + ([section(sv.WAIST)[0]] if z > sv.WAIST else []) + [section(z)[0]]
            shaft = section(z)[1]
            for o in (sv.loft(f'rising monolith {step}', rings, material('monolith mass')),
                      sv.mesh(f'rising shaft {step}', shaft, [tuple(range(len(shaft)))], material('slit opening'))):
                o['fc_effect'] = step
                o['fc_layer_part'] = 'base'
                o.hide_render = True
        s['fc_animation_notes'] = ('Poses are applied at render time (sounder_animation.pose). Layers: '
                                   + json.dumps(LAYERS) + '. Offline presentation only.')
        m.capture()
        a.SOURCE.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(a.SOURCE), {s}, fake_user=True, compress=True)
        return {'source': str(a.SOURCE), 'objects': len(s.objects), 'sha256': sha(a.SOURCE)}
    finally:
        bpy.context.window.scene = previous


def close_jaws(angle):
    """Turn every jaw about its own root; positive degrees close it towards the needle."""
    for o in m.SCENE.objects:
        part = o.get('fc_part', '')
        if not angle or not part.startswith(('jaw ', 'broken jaw')) or part == 'jaw root':
            continue
        middle = math.radians(330 if part.startswith('broken') else int(part.split()[1]))
        hinge = Vector((.15 * math.cos(middle), .42, .15 * math.sin(middle)))
        axis = Vector((-math.sin(middle), 0, math.cos(middle)))
        # Towards the needle means the tip (local -Y) moves against the jaw's own radial direction.
        turn = Matrix.Rotation(math.radians(angle), 4, axis)
        radial = Vector((math.cos(middle), 0, math.sin(middle)))
        if (turn @ Vector((0, -1, 0))).dot(radial) > 0:
            turn.invert()
        if angle < 0:
            turn.invert()
        o.matrix_basis = Matrix.Translation(hinge) @ turn @ Matrix.Translation(-hinge) @ o.matrix_basis


def slit_light(step, damaged):
    """A bright band runs up the slit once per loop; when damaged the three lower lights flicker."""
    for o in m.SCENE.objects:
        if 'fc_slit' not in o:
            continue
        i = o['fc_slit']
        if damaged:
            level = ((1, .15, .8, .9, .05, .6, 1, .3), (.7, .9, .1, .8, .5, .05, .9, 1), (.1, .6, .9, .05, .8, .3, .1, .7))[i % 3][step]
        else:
            level = max(0, math.cos(math.tau * (i / 6 - step / IDLE))) ** 1.5
        shader = o.data.materials[0].node_tree.nodes['Principled BSDF']
        shader.inputs['Emission Strength'].default_value = o.data.materials[0]['fc_base_emission'] * (.10 + 1.25 * level)


def show(layer):
    """Keep only the tower or only the head."""
    keep = 'turret' if layer == 'head' else 'base'
    for o in m.SCENE.objects:
        if o.type in ('MESH', 'CURVE') and o.get('fc_layer_part') != keep:
            o.hide_render = True


def head_motion(step, damaged):
    """(facing in 1/32 turns, jaw closing angle) of one head frame."""
    quarter, k = divmod(step, QUARTER)
    if k >= TURN:
        return (quarter + 1) * 8 % 32, TWITCH[k - TURN] * (.5 if damaged else 1)
    t = k / TURN
    return quarter * 8 + 8 * t * t * (3 - 2 * t) + (JERK[k] if damaged else 0), 0


def head_order():
    """Picture numbers in playing order, one per 80 ms."""
    order = []
    for q in range(4):
        first, rest = q * QUARTER, (q + 1) % 4 * QUARTER
        order += [first + k for k in range(TURN)] + [rest] * 4
        order += [first + TURN, first + TURN + 1, first + TURN + 1, first + TURN + 2] + [rest] * 3
    return order


def waves_order():
    """Picture numbers in playing order, one per 80 ms; runs in step with head_order."""
    return [k for q in range(4) for k in [0] * (TURN + 1) + [1 + q * WAVE_TICKS + i for i in range(WAVE_TICKS)]]


def ring(u, level):
    """One flat glowing ring around the head; u runs from 0 (at the jaws) to 1 (widest)."""
    mat = bpy.data.materials.new('Sounder wave')
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    glow, clear, mix, out = (tree.nodes.new('ShaderNode' + n) for n in ('Emission', 'BsdfTransparent', 'MixShader', 'OutputMaterial'))
    glow.inputs[0].default_value = (1, .42, .08, 1)
    glow.inputs[1].default_value = 1.5
    mix.inputs[0].default_value = level
    tree.links.new(clear.outputs[0], mix.inputs[1])
    tree.links.new(glow.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], out.inputs[0])
    bpy.ops.mesh.primitive_torus_add(major_segments=72, minor_segments=8, major_radius=.9 + 1.7 * u, minor_radius=.05)
    o = bpy.context.object
    o.name = 'Sounder wave'
    o.parent = next(p for p in m.SCENE.objects if p.get('fc_root') == 'turret')
    o.location, o.rotation_euler = (0, 0, .9), (0, 0, 0)
    o.data.materials.append(mat)
    o.visible_diffuse = o.visible_glossy = o.visible_shadow = False
    o['fc_wave'] = True


def clear_waves():
    for o in [o for o in m.SCENE.objects if o.get('fc_wave')]:
        bpy.data.objects.remove(o)
    for o in m.SCENE.objects:
        o.is_holdout = False


def pose_waves(step, damaged):
    """Rings only; the head of the same moment cuts them out where it stands in front."""
    quarter, i = divmod(max(step - 1, 0), WAVE_TICKS)
    turn, closing = head_motion(head_order()[quarter * (TURN + 11) + TURN + 1 + i], damaged)
    m.pose(turn, damaged)
    close_jaws(closing)
    show('head')
    for o in m.SCENE.objects:
        o.is_holdout = o.type in ('MESH', 'CURVE')
    if not step:
        return
    if damaged:
        ring((i + .5) / WAVE_TICKS, WAVE_FLICKER[i])
        return
    for start in WAVE_STARTS:
        u = (i + 1 - start + .5) / WAVE_LIFE
        if 0 <= u < 1:
            ring(u, min(1, (1 - u) * 1.6, u * 6 + .35) * .9)


def pose(layer, facing, step):
    clear_waves()
    damaged = layer.startswith('damaged-')
    kind = layer.replace('damaged-', '')
    if kind == 'waves':
        pose_waves(step, damaged)
        return
    if kind == 'head':
        turn, closing = head_motion(step, damaged)
        m.pose(turn, damaged)
        close_jaws(closing)
        show('head')
        return
    m.pose(*((0, damaged) if kind == 'idle' else (head_motion(0, False)[0], False)))
    slit_light(step if kind == 'idle' else 0, damaged)
    if kind == 'idle':
        show('base')
        return
    close_jaws(CLOSED.get(step, 0) or head_motion(0, False)[1])
    for o in m.SCENE.objects:
        if 'fc_effect' in o:
            o.hide_render = o['fc_effect'] != step
        elif o.get('fc_stage', 0) > step:
            o.hide_render = True


def jobs_for(mode):
    """One view: samples, sprites and verify all render every frame of every layer (or this part of them)."""
    return [(layer, 0, step) for layer, (_, length) in LAYERS.items() for step in range(length)][PART[0]::PART[1]]


def merge(mode, parts, output):
    """Join batches rendered with --part into one directory with one receipt."""
    receipts = [json.loads((p / f'{mode}-status.json').read_text()) for p in parts]
    first = receipts[0]
    for doc in receipts:
        if doc['running'] or doc['error'] or doc['done'] != doc['total']:
            raise ValueError('Incomplete part')
        if any(doc[k] != first[k] for k in ('mode', 'source_sha256', 'static_source_sha256', 'scripts', 'blender', 'layers', 'tick_ms')):
            raise ValueError('Parts come from different sources or scripts')
    outputs = sorted(name for doc in receipts for name in doc['outputs'])
    expected = sorted(f'frames/{layer}/{f:02d}/{step:02d}.png' for layer, f, step in jobs_for(mode))
    if outputs != expected:
        raise ValueError('Parts do not cover every frame exactly once')
    if (output / f'{mode}-status.json').exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    for folder, doc in zip(parts, receipts):
        for name in doc['outputs']:
            (output / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(folder / name, output / name)
    total = len(outputs)
    (output / f'{mode}-status.json').write_text(json.dumps(
        {**first, 'done': total, 'total': total, 'outputs': outputs, 'parts': len(parts), 'head_order': head_order(), 'waves_order': waves_order()}, indent=2) + '\n')
    return total


a.m = m
a.STATIC = sv.SOURCE
a.SOURCE = MOD / 'art/source/sounding-tower/sounder-animated.blend'
a.OUT = MOD / 'art/sounding-tower-animation'
a.LAYERS, a.TICK_MS, a.STAGES = LAYERS, TICK_MS, STAGES
a.prepare_source, a.pose, a.jobs_for = prepare_source, pose, jobs_for


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'render', 'merge'))
    parser.add_argument('--part', default='0/1')
    parser.add_argument('--parts', type=Path, nargs='*')
    parser.add_argument('--mode', choices=('samples', 'sprites', 'verify'), default='samples')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source', type=Path, default=a.SOURCE)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    a.SOURCE = args.source.resolve()
    PART = tuple(int(v) for v in args.part.split('/'))
    bpy.app.driver_namespace['fc_sounder_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(a.prepare_source()))
    elif args.command == 'merge':
        print(json.dumps({'merged': merge(args.mode, args.parts, args.output or a.OUT)}))
    else:
        a.load_source()
        state = a.start_render(args.mode, args.output, asynchronous=False)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
