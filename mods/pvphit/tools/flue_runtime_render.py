"""Render the 32-facing Flue Battery Carrier runtime frames from the A-accepted animated source (#24, step P).

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup \
    --python mods/pvphit/tools/flue_runtime_render.py -- --output NEW_DIR

Animation accepted by the owner 2026-12-22 (GitHub #24, gate A). tools/flue_animation.py is imported
unchanged; only its module-level FACINGS (all 32) and LAYERS are set per pass, and each pass keeps the
host's own render-status.json receipt:
  body/  turret parts hidden before render() snapshots the rest state, so the hull moves without the
         turret (the engine draws the turret as its own sprite): move (frames 1-8) and body (frame 0)
  full/  turret visible: rest (icon and accepted-art check), turret, wreck
runtime-status.json records both receipts' totals, this wrapper's hash and the measured geometry.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import sys

import bpy

HERE = Path(__file__).resolve().parent
FACINGS = tuple(range(32))
PASSES = {'body': {'move': tuple(range(1, 9)), 'body': (0,)},
          'full': {'rest': (0,), 'turret': (0,), 'wreck': (0,)}}


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args(sys.argv[sys.argv.index('--')+1:])
    output = a.output.resolve()
    if (output/'runtime-status.json').exists():
        raise FileExistsError('Choose a fresh output directory')
    m = load('flue_runtime_animation', HERE/'flue_animation.py')
    m.FACINGS = FACINGS
    m.load_source()
    turret_parts = [o for o in m.SCENE.objects if o.type in ('MESH', 'CURVE') and o.get('fc_layer_part') == 'turret']
    hidden = {o.name: o.hide_render for o in turret_parts}
    states = {}
    for name, layers in PASSES.items():
        m.LAYERS = layers
        for o in turret_parts:
            o.hide_render = True if name == 'body' else hidden[o.name]
        states[name] = m.render(output/name)
    for o in turret_parts:
        o.hide_render = hidden[o.name]
    receipt = {'facings': list(FACINGS), 'passes': {n: {k: list(v) for k, v in l.items()} for n, l in PASSES.items()},
               'ticks_ms': m.TICKS_MS, 'frame_size': m.SIZE, 'blender': bpy.app.version_string,
               'source_sha256': sha(m.SOURCE), 'static_source_sha256': sha(m.STATIC),
               'geometry': states['full']['geometry'],
               'totals': {n: s['total'] for n, s in states.items()},
               'scripts': {q.name: sha(q) for q in (Path(__file__), *m.RENDERERS)}}
    (output/'runtime-status.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps({k: v for k, v in receipt.items() if k != 'geometry'}))


if __name__ == '__main__':
    main()
