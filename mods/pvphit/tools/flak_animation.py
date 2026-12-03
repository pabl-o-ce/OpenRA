"""Saved-source Flak Stack animation adapter. Never overwrites the approved model.

Blender CLI: --background --factory-startup --python this_file -- prepare [--source DRAFT]
             --background --factory-startup --python this_file -- render --mode samples|sprites|verify
                 --output DIR [--source DRAFT]
MCP: import into a fresh retained module; prepare_source() once, else load_source(); start_render(mode, DIR).

Follows tools/emplacement_animation.py (Gatewatch): poses are applied at render time
from the saved rest pose (no keyframes), base and turret are separate layers, recoil
moves tagged parts along the gun axis, construction hides parts by fc_stage.
tools/flak_visuals.py is imported unchanged. Offline frames only: no packing, no
sequences, no rules. 256x256 RGBA, scale 0.5, offset (0,-14), ortho 9.8, -Y forward,
+Z source rotations in 11.25-degree steps (source facing order, not engine order).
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

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('flak_design', HERE / 'flak_visuals.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
MOD = HERE.parent
STATIC = MOD / 'art/source/army-expansion/flak.blend'
SOURCE = MOD / 'art/source/army-expansion/flak-animated.blend'
OUT = MOD / 'art/army-expansion-animation/flak'
STATE = {}
# layer: (facings, steps)
LAYERS = {'idle': (1, 4), 'damaged-idle': (1, 4),
          'turret': (32, 1), 'damaged-turret': (32, 1),
          'recoil': (32, 4), 'damaged-recoil': (32, 4),
          'muzzle': (32, 2), 'make': (1, 5)}
TICK_MS = {'idle': 80, 'damaged-idle': 80, 'recoil': 80, 'damaged-recoil': 80, 'muzzle': 80, 'make': 400}
RECOIL = (0, .12, .06, 0)            # along the gun axis (pivot-local +Y)
MUZZLE = (1, .55)
LAMP_PULSE = (1, 1.8, 2.6, 1.8)
DAMAGED_LAMP = (1, .12, .8, .05)
SAMPLE_FACINGS = (0, 8, 16, 24)
STAGES = {0: {'square footing', 'refractory pad'},
          1: {'corner anchor fin', 'fin anchor bolt', 'stack iron skirt', 'broken cheek shard'},
          2: {'stack ceramic lower', 'stack iron band', 'stack oxide shield', 'shield retaining strap',
              'ladder rail', 'ladder rung', 'rear ammunition hoist', 'hoist service hatch'},
          3: {'stack ceramic upper', 'stack crown ring', 'stack ownership band', 'side ownership band',
              'hoist ceramic cap', 'hooded work lamp', 'amber lens'}}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare_source():
    """Load the approved model, add lamp materials, muzzle flashes and stage tags; save a NEW library."""
    if SOURCE.exists():
        raise FileExistsError('Animated source already exists; load_source() preserves edits')
    m.SOURCE = STATIC
    m.load_source()
    previous = bpy.context.window.scene
    try:
        s = m.SCENE
        bpy.context.window.scene = s
        s.name = 'FC Flak Stack animated offline source'
        s['fc_animation_version'] = 1
        s['fc_static_source_sha256'] = sha(STATIC)
        pivot = next(o for o in s.objects if o.get('fc_root') == 'guns')
        # Per-lamp lens materials so the pulse and the damaged-side flicker are editable.
        lenses = sorted((o for o in s.objects if o.get('fc_part') == 'amber lens'), key=lambda o: o.location.x)
        for side, o in zip(('left', 'right'), lenses):
            mat = o.data.materials[0].copy()
            mat.name = 'Flak lamp lens ' + side
            mat.cycles.emission_sampling = 'NONE'
            mat['fc_base_emission'] = mat.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value
            o.data.materials[0] = mat
            o['fc_lamp'] = side
        # Explicit emissive muzzle flashes at the four barrel tips (pivot space).
        flash_mat = m.b.material('Flak muzzle flash', (1, .50, .14), 0, .5, False, 1.6)
        flash_mat['fc_material'] = 'flash'
        tips = sorted((o for o in s.objects if o.get('fc_part') == 'flash hider'), key=lambda o: o.location.x)
        for i, tip in enumerate(tips):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1,
                                                  location=(tip.location.x, tip.location.y - .24, tip.location.z))
            o = bpy.context.object
            o.name, o.parent = f'Flak muzzle flash {i}', pivot
            o.scale = (.10, .26, .10)
            o.data.materials.append(flash_mat)
            for poly in o.data.polygons:
                poly.use_smooth = True
            o['fc_effect'] = True
            o['fc_layer_part'] = 'turret'
        missing = []
        for o in s.objects:
            if o.type not in ('MESH', 'CURVE'):
                continue
            if o.get('fc_layer_part') == 'turret':
                o['fc_stage'] = 4
                continue
            stage = next((k for k, names in STAGES.items() if o.get('fc_part') in names), None)
            if stage is None:
                missing.append(o.name)
            o['fc_stage'] = stage if stage is not None else 0
        if missing:
            raise ValueError('Base parts without a construction stage: ' + repr(missing))
        s['fc_animation_notes'] = ('Poses are applied at render time (flak_animation.pose). Layers: '
                                   + json.dumps(LAYERS) + '. Offline presentation only.')
        m.capture()
        bpy.data.libraries.write(str(SOURCE), {s}, fake_user=True, compress=True)
        return {'source': str(SOURCE), 'objects': len(s.objects), 'sha256': sha(SOURCE)}
    finally:
        bpy.context.window.scene = previous


def load_source():
    m.SOURCE = SOURCE
    result = m.load_source()
    if m.SCENE.get('fc_animation_version') != 1:
        raise ValueError('Not a Flak Stack animation source')
    return result


def pose(layer, facing, step):
    damaged = layer.startswith('damaged-')
    m.pose(facing, damaged)
    kind = layer.replace('damaged-', '')
    for o in m.SCENE.objects:
        if o.get('fc_lamp'):
            pulse = LAMP_PULSE[step] if kind == 'idle' else 1
            if damaged and o['fc_lamp'] == 'left':
                pulse = DAMAGED_LAMP[step] if kind == 'idle' else DAMAGED_LAMP[0]
            if kind == 'make':
                pulse = 1 if step >= 4 else 0
            shader = o.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
            shader.default_value = o.data.materials[0]['fc_base_emission'] * pulse
        if o.type not in ('MESH', 'CURVE'):
            continue
        part = o.get('fc_layer_part')
        if o.get('fc_effect'):
            o.hide_render = kind != 'muzzle'
            if kind == 'muzzle':
                o.scale = tuple(v * MUZZLE[step] for v in o.scale)
            continue
        if kind == 'muzzle':
            o.hide_render = True
        elif kind == 'idle' and part == 'turret':
            o.hide_render = True
        elif kind in ('turret', 'recoil') and part != 'turret':
            o.hide_render = True
        if kind == 'recoil' and o.get('fc_recoil'):
            o.location.y += RECOIL[step]
        if kind == 'make' and o.get('fc_stage', 0) > step:
            o.hide_render = True


def jobs_for(mode):
    if mode == 'sprites':
        return [(layer, f, step) for layer, (facings, length) in LAYERS.items()
                for f in range(facings) for step in range(length)]
    jobs = [(layer, 0, step) for layer in ('idle', 'damaged-idle', 'make') for step in range(LAYERS[layer][1])]
    jobs += [(layer, f, step) for layer in ('turret', 'damaged-turret', 'recoil', 'damaged-recoil', 'muzzle')
             for f in SAMPLE_FACINGS for step in range(LAYERS[layer][1])]
    return jobs


def start_render(mode='samples', output=None, asynchronous=True):
    m.ready()
    if STATE.get('running') or m.SCENE is None:
        raise RuntimeError('Busy or no source loaded')
    if mode not in ('samples', 'sprites', 'verify'):
        raise ValueError(mode)
    output = m.e.isolated_output(mode, output, OUT, ('verify', 'samples'))
    if (output / (mode + '-status.json')).exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    output.mkdir(parents=True, exist_ok=True)
    jobs = jobs_for(mode)
    s = m.SCENE
    previous = bpy.context.window.scene
    render_rest = (s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath)
    lamp_rest = {o.name: o.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value
                 for o in s.objects if o.get('fc_lamp')}
    m.capture()
    STATE.clear()
    STATE.update(running=True, mode=mode, done=0, total=len(jobs), error=None, outputs=[],
                 source_sha256=sha(SOURCE), static_source_sha256=sha(STATIC),
                 scripts={p.name: sha(p) for p in (Path(__file__),) + m.RENDERERS},
                 blender=bpy.app.version_string, layers=LAYERS, tick_ms=TICK_MS)

    def status():
        p = output / (mode + '-status.json')
        tmp = p.with_suffix('.tmp')
        tmp.write_text(json.dumps(STATE, indent=2) + '\n')
        tmp.replace(p)

    def restore():
        m.restore()
        for o in s.objects:
            if o.get('fc_lamp'):
                o.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = \
                    lamp_rest[o.name]
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage, s.render.filepath = render_rest
        bpy.context.window.scene = previous

    def tick():
        try:
            layer, f, step = jobs.pop(0)
            bpy.context.window.scene = s
            pose(layer, f, step)
            s.render.resolution_x = s.render.resolution_y = 256
            s.render.resolution_percentage = 100
            path = output / 'frames' / layer / f'{f:02d}' / f'{step:02d}.png'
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
        STATE.update(running=False, error=STATE.get('error') or traceback.format_exc())
        restore()
        raise
    return dict(STATE)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'render'))
    parser.add_argument('--mode', choices=('samples', 'sprites', 'verify'), default='samples')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source', type=Path, default=SOURCE,
                        help='draft animated source for look iteration (default: the reviewed source path)')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    SOURCE = args.source.resolve()
    bpy.app.driver_namespace['fc_flak_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(prepare_source()))
    else:
        load_source()
        print(json.dumps(start_render(args.mode, args.output, asynchronous=False)))
