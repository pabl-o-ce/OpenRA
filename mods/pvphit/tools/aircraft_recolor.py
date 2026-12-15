"""Metal recolour of the accepted Draft Skimmer v2 static source -> v3 (materials only).

Blender CLI: --background --factory-startup --python this_file -- --output NEW.blend [--source V2.blend]

Owner decision 2026-12-03: recolour the Skimmer to match the Anvil's dark-metal palette
(tools/aircraft_metal.py). Geometry is asserted identical (aircraft_metal.geometry_signature)
before and after. The output is a draft until the owner accepts it; then it is written to the
reviewed path and rendered with the unchanged aircraft_visuals.py / aircraft_animation.py.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import sys

import bpy

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
V2 = MOD / 'art/source/aircraft/skimmer.blend'
_spec = importlib.util.spec_from_file_location('aircraft_metal', HERE / 'aircraft_metal.py')
metal = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(metal)


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def recolor(source, output):
    source, output = Path(source).resolve(), Path(output).resolve()
    if output.exists():
        raise FileExistsError('Choose a new output path')
    if output == source:
        raise ValueError('Output must differ from the source')
    if bpy.app.is_job_running('RENDER') or bpy.context.mode != 'OBJECT':
        raise RuntimeError('Blender is busy')
    with bpy.data.libraries.load(str(source), link=False) as (src, dst):
        if len(src.scenes) != 1:
            raise ValueError('Expected one owned scene')
        dst.scenes = src.scenes
    s = dst.scenes[0]
    if s.get('fc_asset') != 'skimmer' or s.get('fc_version') != 2:
        raise ValueError('Expected the accepted Skimmer v2 source')
    previous = bpy.context.window.scene
    try:
        bpy.context.window.scene = s
        bpy.context.view_layer.update()
        before = metal.geometry_signature(s)
        result = metal.apply(s)
        bpy.context.view_layer.update()
        after = metal.geometry_signature(s)
        if before != after:
            raise RuntimeError('Geometry changed during recolour')
        s['fc_version'] = 3
        s['fc_recolor_of_sha256'] = sha(source)
        s['fc_geometry_sha256'] = after
        s['fc_recolor_tools'] = json.dumps({p.name: sha(p) for p in (Path(__file__), HERE / 'aircraft_metal.py')})
        output.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(output), {s}, fake_user=True, compress=True)
    finally:
        bpy.context.window.scene = previous
    return {'output': str(output), 'sha256': sha(output), 'source_sha256': sha(source),
            'geometry_sha256': after, **result}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source', type=Path, default=V2)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    print(json.dumps(recolor(args.source, args.output)))
