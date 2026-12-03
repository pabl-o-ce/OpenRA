"""Render 32-facing runtime frames for Cinder or Lance from the saved animated sources.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup \
    --python mods/pvphit/tools/expansion_runtime_render.py -- cinder|lance --output NEW_DIR [--layers ...]

The accepted offline tools (cinder_animation.py / lance_animation.py) are imported unchanged; only
their module-level FACINGS and LAYERS are narrowed or widened for this batch. Their own
render-status.json receipt is kept. A `wreck` layer is rendered here after the animation batch:
rest pose, effects hidden, every surface in soot and the hull flattened to 0.78 height (the K-6
wreck treatment in motion_visuals.py). runtime-status.json records hashes of this wrapper too.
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
TOOLS = {'cinder': HERE/'cinder_animation.py', 'lance': HERE/'lance_animation.py'}
RUNTIME = {'cinder': ('rest', 'move', 'fire'), 'lance': ('rest', 'move', 'charge', 'fire')}
FACINGS = tuple(range(32))
WRECK_HEIGHT = .78


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(unit):
    spec = importlib.util.spec_from_file_location(f'fc_{unit}_runtime', TOOLS[unit])
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    bpy.app.driver_namespace[f'fc_{unit}_runtime'] = m
    return m


def effects(unit, s):
    key = 'fc_effect' if unit == 'cinder' else 'fc_effect_group'
    return [o for o in s.objects if o.get(key)]


def render_wreck(unit, m, output):
    s = m.SCENE
    ground = next(o for o in s.objects if o.get('fc_root') == 'ground')
    if ground.animation_data and any(fc.data_path in ('scale', 'rotation_euler') for fc in m.curves(ground)):
        raise RuntimeError('Ground root is animated; wreck pose would be overridden')
    b = importlib.util.module_from_spec(importlib.util.spec_from_file_location('fc_wreck_studio', HERE/'refine_visuals.py'))
    b.__spec__.loader.exec_module(b)
    soot = b.material('Expansion runtime soot', (.036, .031, .027), .1, .96, True)
    soot['fc_material'] = 'soot'
    hidden = {o: o.hide_render for o in effects(unit, s)}
    mats = {o: list(o.data.materials) for o in s.objects if o.type in ('MESH', 'CURVE', 'FONT')}
    scale_rest, rot_rest = ground.scale.copy(), ground.rotation_euler.copy()
    previous = bpy.context.window.scene
    outputs = []
    try:
        bpy.context.window.scene = s
        s.frame_set(0)
        for o in hidden:
            o.hide_render = True
        for o in mats:
            for i in range(len(o.data.materials)):
                o.data.materials[i] = soot
        ground.scale.z = scale_rest.z*WRECK_HEIGHT
        s.render.resolution_x = s.render.resolution_y = 128
        s.render.resolution_percentage = 100
        for facing in FACINGS:
            ground.rotation_euler.z = math.radians(facing*11.25)
            path = output/'frames/wreck'/f'{facing:02d}'/'00.png'
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            outputs.append(str(path.relative_to(output)))
    finally:
        for o, value in hidden.items():
            o.hide_render = value
        for o, slots in mats.items():
            for i, mat in enumerate(slots):
                o.data.materials[i] = mat
        ground.scale, ground.rotation_euler = scale_rest, rot_rest
        bpy.context.window.scene = previous
    return outputs


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('unit', choices=tuple(TOOLS))
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--layers', nargs='+', help='subset of runtime layers plus wreck (default: all)')
    a = p.parse_args(sys.argv[sys.argv.index('--')+1:])
    layers = a.layers or [*RUNTIME[a.unit], 'wreck']
    unknown = set(layers)-set(RUNTIME[a.unit])-{'wreck'}
    if unknown:
        raise SystemExit(f'Unknown layers: {sorted(unknown)}')
    output = a.output.resolve()
    m = load(a.unit)
    m.FACINGS = FACINGS
    m.LAYERS = {k: v for k, v in m.LAYERS.items() if k in layers}
    m.load_source()
    animated = [l for l in layers if l != 'wreck']
    if animated or a.unit == 'lance':
        # Lance always appends its 8 facing-less impact frames.
        state = m.start_render(output, asynchronous=False)
        outputs = list(state['outputs'])
    else:
        output.mkdir(parents=True, exist_ok=False)
        outputs = []
    if 'wreck' in layers:
        outputs += render_wreck(a.unit, m, output)
    receipt = {'unit': a.unit, 'facings': FACINGS, 'layers': layers, 'frame_ms': 40, 'frame_size': 128,
               'wreck_height': WRECK_HEIGHT, 'blender': bpy.app.version_string,
               'source_sha256': sha(m.SOURCE if a.unit == 'cinder' else m.LOADED),
               'scripts': {q.name: sha(q) for q in (Path(__file__), TOOLS[a.unit], HERE/'refine_visuals.py')},
               'total': len(outputs), 'outputs': outputs}
    (output/'runtime-status.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps({k: v for k, v in receipt.items() if k != 'outputs'}))


if __name__ == '__main__':
    main()
