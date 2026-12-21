"""Render 32-facing Mobile HQ runtime frames and the wreck from the accepted animated source.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup \
    --python mods/pvphit/tools/mhq_runtime_render.py -- --output NEW_DIR

Animation accepted by the owner 2026-12-21 (GitHub #21, gate A; ticks move 40 ms, idle 80 ms, lamps
subtle). tools/mhq_animation.py is imported unchanged; only its module-level FACINGS (all 32) and
LAYERS (rest, move, idle; no closure frames) are narrowed/widened for this batch, and its own
render-status.json receipt is kept. A `wreck` layer follows: rest pose, every surface soot, hull
flattened to 0.78 height (the treatment of tools/expansion_runtime_render.py, Cinder/Lance).
runtime-status.json records the hashes of this wrapper too.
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
FACINGS = tuple(range(32))
RUNTIME = ('rest', 'move', 'idle')
WRECK_HEIGHT = .78


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def render_wreck(m, output):
    s = m.SCENE
    ground = next(o for o in s.objects if o.get('fc_root') == 'ground')
    if ground.animation_data:
        raise RuntimeError('Ground root is animated; wreck pose would be overridden')
    b = load('mhq_wreck_studio', HERE/'refine_visuals.py')
    soot = b.material('MHQ runtime soot', (.036, .031, .027), .1, .96, True)
    soot['fc_material'] = 'soot'
    mats = {o: list(o.data.materials) for o in s.objects if o.type in ('MESH', 'CURVE', 'FONT')}
    scale_rest, rot_rest = ground.scale.copy(), ground.rotation_euler.copy()
    previous = bpy.context.window.scene
    outputs = []
    try:
        bpy.context.window.scene = s
        s.frame_set(0)
        for o in mats:
            for i in range(len(o.data.materials)):
                o.data.materials[i] = soot
        ground.scale.z = scale_rest.z*WRECK_HEIGHT
        s.render.resolution_x = s.render.resolution_y = m.SIZE
        s.render.resolution_percentage = 100
        for facing in FACINGS:
            ground.rotation_euler.z = rot_rest.z + math.radians(facing*11.25)
            path = output/'frames/wreck'/f'{facing:02d}'/'00.png'
            path.parent.mkdir(parents=True, exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=s.name)
            outputs.append(str(path.relative_to(output)))
    finally:
        for o, slots in mats.items():
            for i, mat in enumerate(slots):
                o.data.materials[i] = mat
        ground.scale, ground.rotation_euler = scale_rest, rot_rest
        bpy.context.window.scene = previous
    return outputs


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args(sys.argv[sys.argv.index('--')+1:])
    output = a.output.resolve()
    m = load('mhq_runtime_animation', HERE/'mhq_animation.py')
    m.FACINGS = FACINGS
    m.LAYERS = {k: v for k, v in m.LAYERS.items() if k in RUNTIME}
    m.load_source()
    state = m.render(output)
    outputs = list(json.loads((output/'render-status.json').read_text())['outputs'])
    outputs += render_wreck(m, output)
    receipt = {'facings': FACINGS, 'layers': [*RUNTIME, 'wreck'], 'ticks_ms': m.TICKS_MS, 'frame_size': m.SIZE,
               'wreck_height': WRECK_HEIGHT, 'blender': bpy.app.version_string, 'source_sha256': sha(m.SOURCE),
               'animation_status_total': state['total'],
               'scripts': {q.name: sha(q) for q in (Path(__file__), HERE/'mhq_animation.py', HERE/'refine_visuals.py')},
               'total': len(outputs), 'outputs': outputs}
    (output/'runtime-status.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps({k: v for k, v in receipt.items() if k != 'outputs'}))


if __name__ == '__main__':
    main()
