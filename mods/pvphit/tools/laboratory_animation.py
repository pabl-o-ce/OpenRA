"""Offline Induction Laboratory animation: prepare once, then render only the saved source.

Blender CLI: --background --factory-startup --python this_file -- prepare
             --background --factory-startup --python this_file -- render --output NEW_DIR [--samples]
MCP: import into a fresh retained module; load_source(); start_render(NEW_DIR).
No runtime art, static sources, or existing output directories are overwritten.
Building frames: 256x256 RGBA, one facing, scale 0.5, offset (0,-14), ortho 9.8.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import sys
import traceback

import bpy
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
STATIC = MOD / 'art/source/directorate-expansion/laboratory.blend'
SOURCE = MOD / 'art/source/directorate-expansion/laboratory-animated.blend'
OUT = MOD / 'art/directorate-expansion-animation/laboratory'
LAYERS = {'rest': (0,), 'idle': tuple(range(1, 9)),
          'active-mechanics': tuple(range(21, 37)), 'active': tuple(range(21, 37)),
          'make': tuple(range(41, 53)),
          'damaged-idle': tuple(range(61, 69)), 'damaged-active': tuple(range(71, 87))}
TICK_MS = {'rest': None, 'idle': 80, 'active-mechanics': 80, 'active': 80, 'make': 160,
           'damaged-idle': 80, 'damaged-active': 80}
EFFECT_LAYERS = ('active', 'damaged-active')
STATE = {}
SCENE = None

# Charge cycle, one value per 80 ms step; step 0 is the rest pose. Seam/slit values
# multiply the saved cyan emission; the charge travels front -> rear, then all peak.
SEAMS = ((1, 1.6, 2.4, 2.0, 1.5, 1.4, 1.6, 3.0, 2.6, 2.8, 2.0, 1.5, 1.2, 1.1, 1, 1),
         (1, 1, 1.3, 2.0, 2.4, 1.9, 1.6, 3.0, 2.6, 2.8, 2.0, 1.5, 1.2, 1.1, 1, 1),
         (1, 1, 1, 1.2, 1.8, 2.4, 2.0, 3.0, 2.6, 2.8, 2.0, 1.5, 1.2, 1.1, 1, 1))
SLIT = (1, 1, 1, 1, 1.2, 1.4, 1.7, 2.6, 2.2, 2.4, 1.8, 1.4, 1.2, 1.1, 1, 1)
# Field bands glow between the rings: a charge travels front -> rear (steps 1-6),
# then all four bands peak together (steps 7-10).
FIELD = (0, 0, 0, 0, 0, 0, 0, 1, .8, .9, .4, 0, 0, 0, 0, 0)
FIELD_BANDS = tuple(tuple(FIELD[k] if k >= 7 else
                          (.45 if k == 2 + i else .2 if abs(k - 2 - i) == 1 else 0) for k in range(16))
                    for i in range(4))
FIELD_DAMAGED_FRONT = (0, 0, 0, 0, 0, 0, 0, .35, 0, .7, 0, 0, 0, 0, 0, 0)
# Shield fins lean outward in turn (degrees), front fin first.
LEAN = (0, 0, 0, 0, 0, 1, 2.5, 4.5, 6, 5, 3.5, 2, 1, .4, 0, 0)
IDLE_PULSE = tuple(.5 - .5 * math.cos(math.tau * k / 8) for k in range(8))
FLICKER = (1, .2, .9, .05, .1, .8, .25, .95)
MAKE_LIGHT = (0,) * 9 + (.35, .75, 1)
# Construction groups: (start, end) in make steps; growth reaches 1 at `end`.
MAKE_GROUPS = {
    'foundation': (-1, 2, {'iron foundation', 'refractory foundation'}),
    'block': (1, 3, {'foundation anchor bolt', 'sealed laboratory lower block', 'ceramic experimental deck',
                     'front corner footing', 'hooded work lamp', 'amber lens'}),
    'vault': (2, 5, {'offset control vault', 'control optics hood', 'protected cyan instrument slit',
                     'control vault roof surround', 'control vault roof ownership enamel',
                     'Directorate badge', 'three upright bars', 'badge crossbeam',
                     'protected front terminal', 'front terminal ceramic lid', 'front terminal ownership',
                     'terminal cooling slot', 'displaced terminal plate'}),
    'coil': (4, 7, {'coil support cradle', 'axial test chamber', 'induction iron ring',
                    'oxide ring winding', 'narrow cyan seam'}),
    'services': (6, 8, {'side ceramic insulator', 'insulator flange', 'rear power distribution',
                        'recessed cooling bank', 'cooling fin', 'screened feed cable'}),
}
SHIELDS = (5, 8)
SHIELD_PARTS = {'upright radiation shield', 'shield iron back', 'oxide shield facing'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ready():
    if bpy.app.is_job_running('RENDER') or any(
            getattr(m, 'STATE', {}).get('running') for m in bpy.app.driver_namespace.values()):
        raise RuntimeError('Another render batch is active')
    if bpy.context.mode != 'OBJECT':
        raise RuntimeError('Leave edit/sculpt mode before loading owned scenes')


def append_source(path):
    global SCENE
    ready()
    if SCENE is not None:
        raise RuntimeError('Load in a fresh module')
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        if len(src.scenes) != 1:
            raise ValueError('Expected exactly one owned scene')
        dst.scenes = src.scenes
    SCENE = dst.scenes[0]
    if SCENE.get('fc_asset') != 'laboratory':
        raise ValueError('Wrong source asset')
    return SCENE


def load_source():
    s = append_source(SOURCE)
    if s.get('fc_animation_version') != 1:
        raise ValueError('Not an Induction Laboratory animation source')
    return {'scene': s.name, 'objects': len(s.objects), 'source': str(SOURCE)}


def studio():
    spec = importlib.util.spec_from_file_location('laboratory_studio', HERE / 'refine_visuals.py')
    b = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    return b


def keys(o, frame, location=None, rotation=None, scale=None):
    for prop, value in [('location', location), ('rotation_euler', rotation), ('scale', scale)]:
        if value is not None:
            setattr(o, prop, value)
            o.keyframe_insert(data_path=prop, frame=frame, group=o.get('fc_control', 'Laboratory'))


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def kind(o):
    if o.type == 'CURVE' and 'screened feed cable' in o.name:
        return 'screened feed cable'
    return o.get('fc_part')


def prepare_source():
    """Append the reviewed model, add editable controls/actions, save a NEW library."""
    if SOURCE.exists():
        raise FileExistsError('Animated source exists; load it instead of rebuilding')
    previous = bpy.context.window.scene
    s = append_source(STATIC)
    b = studio()
    try:
        bpy.context.window.scene = s
        s.name = 'FC Induction Laboratory animated offline source'
        ground = next(o for o in s.objects if o.get('fc_root') == 'ground')
        original = list(s.objects)
        part = lambda name: [o for o in original if kind(o) == name]

        # Shield fins: pivot empties at each fin's base, so the fin leans from the deck.
        def centroid_y(o):
            if o.type == 'MESH' and o.location.length == 0:
                return sum(v.co.y for v in o.data.vertices) / len(o.data.vertices)
            return o.location.y
        fins = sorted(part('upright radiation shield'), key=centroid_y)
        pivots = []
        for i, fin in enumerate(fins):
            y = centroid_y(fin)
            pivot = b.empty('Laboratory shield pivot ' + 'abc'[i], ground)
            pivot.location = (1.73, y, 1.25)
            pivot.empty_display_type = 'PLAIN_AXES'
            pivot.empty_display_size = .2
            pivot['fc_control'] = 'Shield lean'
            inverse = Matrix.Translation(pivot.location).inverted()
            members = [o for o in original if kind(o) in SHIELD_PARTS and abs(centroid_y(o) - y) < .02]
            if len(members) != 3:
                raise ValueError(f'Unexpected shield fin parts near y={y:.2f}: {len(members)}')
            for o in members:
                o.parent = pivot
                o.matrix_parent_inverse = inverse
            pivots.append(pivot)

        # Per-seam and slit materials so each glow is editable; animated emitters stay out
        # of light sampling so pulse steps do not reshuffle noise across the sprite.
        def own_material(o, name):
            mat = o.data.materials[0].copy()
            mat.name = name
            mat.cycles.emission_sampling = 'NONE'
            o.data.materials[0] = mat
            return mat.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
        seams = sorted(part('narrow cyan seam'), key=lambda o: o.location.y)
        if len(seams) != 3:
            raise ValueError('Expected three cyan seams')
        base = seams[0].data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value
        seam_inputs = [own_material(o, 'Laboratory seam ' + n) for o, n in zip(seams, ('front', 'middle', 'rear'))]
        for o in seams:
            o['fc_control'] = 'Seam glow'
        slit = part('protected cyan instrument slit')[0]
        slit_input = own_material(slit, 'Laboratory instrument slit')
        slit['fc_control'] = 'Instrument slit glow'

        def glow(frame, front, middle, rear, slit_value):
            for socket, value in zip(seam_inputs + [slit_input], (front, middle, rear, slit_value)):
                socket.default_value = base * value
                socket.keyframe_insert('default_value', frame=frame)

        # Field bands: explicit emissive rings in the gaps between induction rings.
        field_mat = b.material('Laboratory field band', (.30, .85, 1.0), 0, .4, False, 3.2)
        bands = []
        for y in (-.645, -.215, .215, .645):
            bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=1, depth=1)
            o = bpy.context.object
            o.name = f'Laboratory field band {y:+.2f}'
            o.parent = ground
            o.location = (.60, y, 1.88)
            o.rotation_euler = (math.pi / 2, 0, 0)
            o.data.materials.append(field_mat)
            o['fc_effect'] = True
            o['fc_control'] = 'Field bands'
            for poly in o.data.polygons:
                poly.use_smooth = True
            bands.append(o)

        def field(frame, powers):
            for o, p in zip(bands, powers):
                keys(o, frame, scale=(.47 * bool(p), .47 * bool(p), .10 * p))

        def lean(frame, k=None):
            for i, pivot in enumerate(pivots):
                angle = 0 if k is None else LEAN[max(0, k - i)]
                keys(pivot, frame, location=tuple(pivot.location), rotation=(0, math.radians(angle), 0),
                     scale=(1, 1, 1))

        # Timeline: rest 0, idle 1-8, active 21-36, make 41-52, damaged idle 61-68, damaged active 71-86.
        for frame in (0, 9, 20, 37, 40, 53, 60, 69, 70, 87):
            glow(frame, 1, 1, 1, 1)
            field(frame, (0, 0, 0, 0))
            lean(frame)
        for k in range(8):
            for start, damaged in ((1, False), (61, True)):
                breathe = 1 + .6 * IDLE_PULSE[k]
                front = FLICKER[k] if damaged else breathe
                glow(start + k, front, breathe, breathe,
                     FLICKER[(3 * k) % 8] if damaged else 1 + .4 * IDLE_PULSE[k])
                field(start + k, (0, 0, 0, 0))
                lean(start + k)
        for k in range(16):
            for start, damaged in ((21, False), (71, True)):
                front = SEAMS[0][k] * (FLICKER[k % 8] if damaged else 1)
                glow(start + k, front, SEAMS[1][k], SEAMS[2][k], SLIT[k])
                powers = [band[k] for band in FIELD_BANDS]
                if damaged:
                    powers[0] = FIELD_DAMAGED_FRONT[k]  # front band sputters
                field(start + k, powers)
                lean(start + k, k)

        # Construction: ground-anchored parts rise from z=0 by group; the fins grow up
        # from the deck at their pivots; the cyan instruments light last.
        rest = {o: (tuple(o.location), o.rotation_euler.copy(), tuple(o.scale)) for o in s.objects}
        for group, (start, end, names) in MAKE_GROUPS.items():
            for o in original:
                if o.parent != ground or kind(o) not in names:
                    continue
                o['fc_control'] = o.get('fc_control', 'Construction ' + group)
                (lx, ly, lz), rot, scale = rest[o]
                # Grow along whichever local axis points up (cylinders lie on their side).
                up = max(range(3), key=lambda i: abs(rot.to_matrix()[2][i]))
                for frame in (0, 40, 53, 87):
                    keys(o, frame, location=(lx, ly, lz), scale=scale)
                for k in range(12):
                    g = smooth((k - start) / (end - start))
                    grown = [v * bool(g) for v in scale]
                    grown[up] = scale[up] * g
                    keys(o, 41 + k, location=(lx, ly, lz * g), scale=tuple(grown))
        for k in range(12):
            g = smooth((k - SHIELDS[0]) / (SHIELDS[1] - SHIELDS[0]))
            for pivot in pivots:
                keys(pivot, 41 + k, location=tuple(pivot.location), rotation=(0, 0, 0),
                     scale=(bool(g), bool(g), g))
            light = MAKE_LIGHT[k]
            glow(41 + k, light, light, light, light)
            field(41 + k, (0, 0, 0, 0))

        # Every integer frame is keyed; linear keys avoid overshoot between them.
        def linear(owner):
            if owner.animation_data and owner.animation_data.action:
                for layer in owner.animation_data.action.layers:
                    for strip in layer.strips:
                        for bag in strip.channelbags:
                            for fc in bag.fcurves:
                                for point in fc.keyframe_points:
                                    point.interpolation = 'LINEAR'
        for o in s.objects:
            if o.animation_data and o.animation_data.action:
                o.animation_data.action.name = 'Laboratory / ' + o.get('fc_control', o.name)
                linear(o)
        for mat in bpy.data.materials:
            if mat.name.startswith(('Laboratory seam', 'Laboratory instrument')) and mat.node_tree.animation_data:
                linear(mat.node_tree)
        s['fc_animation_version'] = 1
        s['fc_review_only'] = True
        s['fc_static_source_sha256'] = sha(STATIC)
        s['fc_animation_notes'] = ('Rest 0; Idle 1-8; Active 21-36; Make 41-52; Damaged idle 61-68; '
                                   'Damaged active 71-86. Damage geometry is applied at render time '
                                   'from the static fc_damage_* tags. Offline presentation only.')
        s['fc_clips'] = json.dumps(LAYERS)
        s.render.fps = 25
        s.frame_start, s.frame_end = 0, 87
        s.cycles.use_animated_seed = False
        for name, frame in [('REST', 0), ('IDLE', 1), ('ACTIVE', 21), ('MAKE', 41),
                            ('DAMAGED IDLE', 61), ('DAMAGED ACTIVE', 71)]:
            s.timeline_markers.new(name, frame=frame)
        s.frame_set(0)
        bpy.context.view_layer.update()
        for o in s.objects:
            o['fc_rest_location'] = list(o.location)
            o['fc_rest_rotation'] = list(o.rotation_euler)
            o['fc_rest_scale'] = list(o.scale)
        bpy.data.libraries.write(str(SOURCE), {s}, fake_user=True, compress=True)
        return {'source': str(SOURCE), 'objects': len(s.objects), 'sha256': sha(SOURCE)}
    finally:
        bpy.context.window.scene = previous


def start_render(output=OUT, samples=False, asynchronous=True):
    """Render saved actions sequentially; sample mode covers four phases per layer."""
    ready()
    if SCENE is None or STATE.get('running'):
        raise RuntimeError('Load source first; wait for existing batch')
    output = Path(output)
    if output.exists():
        raise FileExistsError('Choose a fresh output directory')
    output.mkdir(parents=True)
    jobs = [(layer, step, frame) for layer, frames in LAYERS.items()
            for step, frame in enumerate(frames)
            if not samples or step in (0, len(frames) // 4, len(frames) // 2, len(frames) - 1)
            or (samples and layer in ('active', 'damaged-active') and step == 7)]
    s = SCENE
    b = studio()
    effects = [o for o in s.objects if o.get('fc_effect')]
    mats = {m.get('fc_material'): m for o in s.objects if o.type in ('MESH', 'CURVE')
            for m in o.data.materials if m}
    # Same soot material and damage rules as directorate_expansion_visuals.start_render().
    if 'soot' not in mats:
        mats['soot'] = b.material('Expansion soot', (.036, .031, .027), .1, .96, True)
        mats['soot']['fc_material'] = 'soot'
    previous = bpy.context.window.scene
    frame_rest, subframe_rest = s.frame_current, s.frame_subframe
    rest = {o: (o.rotation_euler.copy(), o.hide_render,
                list(o.data.materials) if o.type in ('MESH', 'CURVE') else None) for o in s.objects}
    render_rest = (s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath)
    STATE.clear()
    STATE.update(running=True, done=0, total=len(jobs), error=None, outputs=[], samples=samples,
                 source_sha256=sha(SOURCE), static_source_sha256=sha(STATIC),
                 scripts={p.name: sha(p) for p in (Path(__file__), HERE / 'refine_visuals.py')},
                 blender=bpy.app.version_string, tick_ms=TICK_MS, layers=LAYERS, facings=[0])

    def status():
        tmp = output / 'render-status.tmp'
        tmp.write_text(json.dumps(STATE, indent=2) + '\n')
        tmp.replace(output / 'render-status.json')

    def reset():
        for o, (rot, hidden, materials) in rest.items():
            o.rotation_euler, o.hide_render = rot.copy(), hidden
            if materials is not None:
                for i, mat in enumerate(materials):
                    o.data.materials[i] = mat

    def restore():
        reset()
        s.frame_set(frame_rest, subframe=subframe_rest)
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath = render_rest
        bpy.context.window.scene = previous

    def tick():
        try:
            layer, step, frame = jobs.pop(0)
            reset()
            bpy.context.window.scene = s
            s.frame_set(frame)
            damaged = layer.startswith('damaged')
            for o in effects:
                o.hide_render = layer not in EFFECT_LAYERS
            for o in s.objects:
                if o.get('fc_damage_only'):
                    o.hide_render = not damaged
                if damaged and o.get('fc_damage_hide'):
                    o.hide_render = True
                if damaged and o.get('fc_damage_tilt'):
                    o.rotation_euler = tuple(a + d for a, d in zip(o.rotation_euler, o['fc_damage_tilt']))
                if damaged and o.get('fc_damage_scorch') and o.type in ('MESH', 'CURVE'):
                    for i in range(len(o.data.materials)):
                        o.data.materials[i] = mats['soot']
            s.render.resolution_x = s.render.resolution_y = 256
            s.render.resolution_percentage = 100
            path = output / 'frames' / layer / '00' / f'{step:02d}.png'
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            STATE['outputs'].append(str(path.relative_to(output)))
            STATE.update(done=STATE['done'] + 1, running=bool(jobs))
            if not jobs:
                restore()
            status()
            return .1 if jobs else None
        except Exception:
            STATE.update(running=False, error=traceback.format_exc())
            try:
                restore()
            finally:
                status()
            return None

    try:
        status()
        if asynchronous:
            bpy.app.timers.register(tick, first_interval=.5)
        else:
            while STATE['running']:
                tick()
            if STATE['error']:
                raise RuntimeError(STATE['error'])
    except Exception:
        restore()
        raise
    return dict(STATE)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'render'))
    parser.add_argument('--output', type=Path, default=OUT)
    parser.add_argument('--samples', action='store_true')
    parser.add_argument('--source', type=Path, default=SOURCE,
                        help='draft animated source for look iteration (default: the reviewed source path)')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    SOURCE = args.source.resolve()
    bpy.app.driver_namespace['fc_laboratory_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(prepare_source()))
    else:
        load_source()
        print(json.dumps(start_render(args.output, args.samples, asynchronous=False)))
