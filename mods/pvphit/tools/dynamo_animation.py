"""Dynamo Hall animation (GitHub #27, step A): running loop, damaged loop, build-up. Offline frames only.

Blender CLI: --background --factory-startup --python this_file -- prepare [--source DRAFT]
             --background --factory-startup --python this_file -- render [--output NEW_DIR] [--source DRAFT]

The accepted tools/muster_animation.py is loaded unchanged and driven through its module globals:
STATIC, SOURCE, OUT, LAYERS, TICK_MS, EFFECT_LAYERS, MAKE_GROUPS, and the two asset-specific
functions append_source and prepare_source. Its load_source, start_render, damage rules, receipt
and keys/smooth helpers are used as they are. The host's receipt hashes only itself, so
dynamo-status.json records the Dynamo scripts and the motion read back from the saved source.

Owner decisions 2026-12-29 (#27 step A):
  idle          16 frames, 80 ms: the wheel turns clockwise 7.5 degrees per frame (its 60-degree
                symmetry closes the loop); three soft bands (+-25%) chase around the fixed windings
                at the wheel's speed with a constant total, so it never looks like a weapon charge.
  damaged-idle  same average speed in uneven steps, never backward; windings and right lamp flicker.
                Visual only: a damaged Dynamo Hall still supplies its full power.
  make          12 frames, 160 ms: parts rise from the ground by stage, the wheel appears, then the
                windings light in order and the lamps last. Its last frame is the idle frame 0 pose.
256x256 RGBA, scale 0.5, offset (0,-14), ortho 9.8, one view.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import sys

import bpy

HERE = Path(__file__).resolve().parent
MOD = HERE.parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


a = _load('muster_animation_dynamohost', HERE / 'muster_animation.py')
SCRIPTS = (Path(__file__).resolve(), HERE / 'muster_animation.py', HERE / 'refine_visuals.py',
           HERE / 'dynamo_visuals.py', HERE / 'army_gothic_parts.py')

LAYERS = {'idle': tuple(range(1, 17)), 'damaged-idle': tuple(range(21, 37)), 'make': tuple(range(41, 53))}
TICK_MS = {'idle': 80, 'damaged-idle': 80, 'make': 160}
STEP = 7.5
DAMAGED_STEPS = (10, 4, 1, 8, 13, 11, 3, 10, 6, 12, 9, 1, 2, 14, 11, 5)     # degrees; each half is 60
CHASE = .25
FLICKER = (1, .6, 1.05, .35, .9, 1, .5, .95, 1.1, .7, .3, .85, 1, .55, 1, .8)
DAMAGED_LAMP = (1, .1, .7, .05, .05, .9, .1, .05, .8, 1, .05, .6, .05, .05, .9, .3)
COIL_ORDER = tuple((3 - k) % 12 for k in range(12))      # lit clockwise from the top during make
COIL_START, COILS_PER_STEP = 8, 4                        # make steps 8, 9, 10
WINDOW_STEP, LAMP_STEP = 10, 11
ROTOR_MAKE = (6, 8)


def names(prefix, suffixes):
    return {prefix + s for s in suffixes}


def pinnacle(name):
    return names(name, (' shaft', ' collar', ' spike', ' finial'))


# Stage: (start, end) in make steps; a stage reaches full height at `end`.
MAKE_GROUPS = {
    'foundation': (-1, 1, {'iron foundation', 'refractory foundation'}),
    'base': (0, 2, {'foundation anchor bolt', 'front apron slab', 'apron guide stripe', 'rotor plinth base',
                    'rotor plinth', 'plinth buttress', 'plinth buttress cap', 'nave plinth',
                    'fallen pinnacle spike', 'fallen roof plate'}),
    'walls': (1, 4, {'nave body', 'nave buttress', 'nave buttress cap', 'nave sill', 'nave lancet',
                     'nave lancet glass', 'flying pier', 'stator cradle', 'rotor pier', 'pier iron band',
                     'rotor pier buttress', 'rotor pier buttress cap', 'deck machinery grating', 'grating bar',
                     'shaft housing'} | names('coolant pipe', ('', ' elbow', ' flange'))),
    'machine': (3, 6, {'stator back drum', 'stator drum band', 'stator throat', 'stator housing ring',
                       'stator ceramic lip', 'winding segment', 'winding clamp', 'nave roof', 'nave roof rib',
                       'nave gable coping', 'nave gable rib', 'flying strut', 'shaft housing cap', 'roof breach',
                       'breach broken edge', 'exposed rafter', 'torn roof plate'}),
    'fittings': (5, 8, {'ring key block', 'ring key finial', 'nave ridge cresting', 'nave roof enamel surround',
                        'nave roof ownership enamel', 'nave skylight', 'nave skylight glass', 'winding cable',
                        'plinth ownership surround', 'plinth ownership band', 'oxide heat shield',
                        'heat shield strap', 'hooded work lamp', 'amber lens'}
                 | pinnacle('rotor pier pinnacle') | pinnacle('nave gable pinnacle')
                 | pinnacle('nave apex pinnacle') | pinnacle('flying pier pinnacle')
                 | names('nave emblem', (' kiln frame', ' kiln jamb', ' hearth bar', ' flame'))
                 | names('dynamo banner', (' pole', ' pole finial', ' cloth', ' hem', ' torn tail'))),
}


def append_source(path):
    """The host's loader with this asset's identity check."""
    a.ready()
    if a.SCENE is not None:
        raise RuntimeError('Load in a fresh module')
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        if len(src.scenes) != 1:
            raise ValueError('Expected exactly one owned scene')
        dst.scenes = src.scenes
    a.SCENE = dst.scenes[0]
    if a.SCENE.get('fc_asset') != 'dynamo':
        raise ValueError('Wrong source asset')
    return a.SCENE


def emission(owner):
    return owner.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']


def chase(coil, step):
    """Three bands around twelve coils, moving clockwise 7.5 degrees per frame with the wheel."""
    return 1 + CHASE * math.cos(math.tau * (coil / 4 + step / 16))


def prepare_source():
    """Append the S-accepted model, key wheel, glow and construction, and save a NEW library."""
    if a.SOURCE.exists():
        raise FileExistsError('Animated source exists; load it instead of rebuilding')
    previous = bpy.context.window.scene
    s = append_source(a.STATIC)
    try:
        bpy.context.window.scene = s
        s.name = 'FC Dynamo Hall animated offline source'
        ground = next(o for o in s.objects if o.get('fc_root') == 'ground')
        pivot = next(o for o in s.objects if o.get('fc_root') == 'rotor')
        pivot['fc_control'] = 'Rotor'
        meshes = [o for o in s.objects if o.type in ('MESH', 'CURVE')]
        parts = lambda *wanted: [o for o in meshes if o.get('fc_part') in wanted]

        # Each stage hangs from an empty on the ground plane; scaling its height raises the stage.
        stages, missing = {}, []
        for group, (start, end, _) in MAKE_GROUPS.items():
            e = bpy.data.objects.new('Dynamo stage ' + group, None)
            s.collection.objects.link(e)
            e.parent = ground
            e['fc_control'] = 'Construction ' + group
            stages[group] = e
        for o in meshes:
            if o.parent != ground:
                continue
            group = next((g for g, (_, _, wanted) in MAKE_GROUPS.items() if o.get('fc_part') in wanted), None)
            if group is None:
                missing.append(o.get('fc_part') or o.name)
            else:
                o.parent = stages[group]
        if missing:
            raise ValueError('Parts without a construction group: ' + repr(sorted(set(missing))))

        # Own emissive materials, out of light sampling so changing them doesn't reshuffle the noise.
        def own(objects, name):
            mat = objects[0].data.materials[0].copy()
            mat.name = 'Dynamo ' + name
            mat.cycles.emission_sampling = 'NONE'
            for o in objects:
                o.data.materials[0] = mat
                o['fc_control'] = name
            return mat, emission(mat).default_value

        coils = {o['fc_coil']: own([o], f'Winding {o["fc_coil"]:02d}') for o in parts('winding segment')}
        lenses = sorted(parts('amber lens'), key=lambda o: o.location.x)
        left, right = own([lenses[0]], 'Lamp left'), own([lenses[1]], 'Lamp right')
        windows = own(parts('nave lancet glass', 'nave skylight glass', 'nave emblem flame'), 'Hall windows')

        def light(pair, frame, level):
            mat, base = pair
            emission(mat).default_value = base * level
            emission(mat).keyframe_insert('default_value', frame=frame)

        def pose(frame, angle=0, glow=lambda k: chase(k, 0), lamps=(1, 1), window=1, step=None):
            """Key every control on this frame. `step` is the construction step; None means finished."""
            a.keys(pivot, frame, rotation=(0, math.radians(angle), 0))
            grow = 1 if step is None else a.smooth((step - ROTOR_MAKE[0]) / (ROTOR_MAKE[1] - ROTOR_MAKE[0]))
            a.keys(pivot, frame, scale=(grow,) * 3)
            for group, (start, end, _) in MAKE_GROUPS.items():
                g = 1 if step is None else a.smooth((step - start) / (end - start))
                a.keys(stages[group], frame, scale=(bool(g), bool(g), g))
            for k, pair in coils.items():
                light(pair, frame, glow(k))
            light(left, frame, lamps[0])
            light(right, frame, lamps[1])
            light(windows, frame, window)

        for frame in (0, 17, 20, 37, 40, 53):
            pose(frame)
        turned = 0
        for k in range(16):
            lamp = 1 + .5 * (.5 - .5 * math.cos(math.tau * k / 16))
            pose(LAYERS['idle'][k], STEP * k, lambda c, k=k: chase(c, k), (lamp, lamp))
            pose(LAYERS['damaged-idle'][k], turned,
                 lambda c, k=k: chase(c, k) * FLICKER[(k + 5 * (c // 3)) % 16], (lamp, DAMAGED_LAMP[k]))
            turned += DAMAGED_STEPS[k]
        for k in range(12):
            lit = COIL_ORDER[:max(0, (k - COIL_START + 1) * COILS_PER_STEP)]
            pose(LAYERS['make'][k], 0, lambda c, lit=lit: chase(c, 0) if c in lit else 0,
                 (float(k >= LAMP_STEP),) * 2, float(k >= WINDOW_STEP), k)

        # Every rendered frame is keyed; linear keys avoid overshoot between them.
        owners = list(s.objects) + [pair[0].node_tree for pair in (*coils.values(), left, right, windows)]
        for owner in owners:
            action = owner.animation_data.action if owner.animation_data else None
            for layer in action.layers if action else ():
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        for fc in bag.fcurves:
                            for point in fc.keyframe_points:
                                point.interpolation = 'LINEAR'
        s['fc_animation_version'] = 1
        s['fc_review_only'] = True
        s['fc_static_source_sha256'] = sha(a.STATIC)
        s['fc_animation_notes'] = ('Idle 1-16; Damaged idle 21-36; Make 41-52. Damage geometry is applied at render '
                                   'time from the static fc_damage_* tags. Offline presentation only.')
        s['fc_clips'] = json.dumps(LAYERS)
        s.render.fps = 25
        s.frame_start, s.frame_end = 0, 53
        s.cycles.use_animated_seed = False
        for name, frame in (('IDLE', 1), ('DAMAGED IDLE', 21), ('MAKE', 41)):
            s.timeline_markers.new(name, frame=frame)
        s.frame_set(0)
        a.SOURCE.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(a.SOURCE), {s}, fake_user=True, compress=True)
        return {'source': str(a.SOURCE), 'objects': len(s.objects), 'sha256': sha(a.SOURCE)}
    finally:
        bpy.context.window.scene = previous


def motion():
    """Wheel angle and winding strength per layer frame, read back from the loaded source."""
    s = a.SCENE
    previous = bpy.context.window.scene
    bpy.context.window.scene = s
    pivot = next(o for o in s.objects if o.get('fc_root') == 'rotor')
    coils = sorted((o for o in s.objects if 'fc_coil' in o), key=lambda o: o['fc_coil'])
    result = {}
    for layer, frames in LAYERS.items():
        rows = []
        for frame in frames:
            s.frame_set(frame)
            rows.append({'angle': round(math.degrees(pivot.rotation_euler.y), 3),
                         'coils': [round(emission(o.data.materials[0]).default_value, 4) for o in coils]})
        result[layer] = rows
    s.frame_set(0)
    bpy.context.window.scene = previous
    return result


def sidecar(output, moves):
    output = Path(output).resolve()
    doc = {'scripts': {p.name: sha(p) for p in SCRIPTS},
           'render_status_sha256': sha(output / 'render-status.json'),
           'animated_source_sha256': sha(a.SOURCE), 'static_source_sha256': sha(a.STATIC), 'motion': moves}
    (output / 'dynamo-status.json').write_text(json.dumps(doc, indent=1) + '\n')


a.STATIC = MOD / 'art/source/dynamo-hall/dynamo.blend'
a.SOURCE = MOD / 'art/source/dynamo-hall/dynamo-animated.blend'
a.OUT = MOD / 'art/dynamo-hall-animation'
a.LAYERS, a.TICK_MS, a.EFFECT_LAYERS, a.MAKE_GROUPS = LAYERS, TICK_MS, (), MAKE_GROUPS
a.append_source, a.prepare_source = append_source, prepare_source


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'render'))
    parser.add_argument('--output', type=Path, default=a.OUT)
    parser.add_argument('--source', type=Path, default=a.SOURCE)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    a.SOURCE = args.source.resolve()
    bpy.app.driver_namespace['fc_dynamo_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(a.prepare_source()))
    else:
        a.load_source()
        moves = motion()
        state = a.start_render(args.output.resolve(), asynchronous=False)
        sidecar(args.output, moves)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
