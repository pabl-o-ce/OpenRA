"""Shared metal palette for the Kiln Directorate aircraft (owner direction 2026-12-03).

"Colours use metal, not too much white": large ceramic (off-white) surfaces become brushed
steel; ceramic survives only on a short trim list. Iron, edge steel, oxide rust, amber and
cyan lights and the green ownership mask are unchanged. Materials only - geometry untouched.
Built on refine_visuals.material(), imported unchanged.
"""
from pathlib import Path
import hashlib
import importlib.util
import json

import bpy

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('aircraft_metal_studio', HERE / 'refine_visuals.py')
b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b)

# role: (colour, metallic, roughness, wear)
STEEL = ((.10, .095, .088), .55, .58, True)
KEEP_CERAMIC = {'buttress cap', 'three upright bars', 'badge crossbeam'}


def steel_material():
    m = b.material('Aircraft brushed steel', *STEEL)
    m['fc_material'] = 'steel'
    return m


def geometry_signature(scene):
    """Hash of object names, parents, transforms and evaluated mesh vertices (materials excluded)."""
    h = hashlib.sha256()
    for o in sorted(scene.objects, key=lambda o: o.name):
        h.update(o.name.encode())
        h.update((o.parent.name if o.parent else '').encode())
        for row in o.matrix_local:
            h.update(json.dumps([round(v, 6) for v in row]).encode())
        if o.type == 'MESH':
            for v in o.data.vertices:
                h.update(json.dumps([round(c, 6) for c in v.co]).encode())
    return h.hexdigest()


def apply(scene, keep=KEEP_CERAMIC):
    """Swap ceramic slots to steel except trim parts; record the remap on the scene."""
    steel = steel_material()
    swapped, kept = 0, 0
    for o in scene.objects:
        if o.type not in ('MESH', 'CURVE', 'FONT'):
            continue
        for i, mat in enumerate(o.data.materials):
            if mat and mat.get('fc_material') == 'ceramic':
                if o.get('fc_part') in keep:
                    kept += 1
                else:
                    o.data.materials[i] = steel
                    swapped += 1
    scene['fc_metal_palette'] = json.dumps({'steel': STEEL, 'keep_ceramic': sorted(keep),
                                            'swapped_slots': swapped, 'kept_ceramic_slots': kept})
    return {'swapped': swapped, 'kept': kept}
