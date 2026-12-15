"""Kiln Warden metal revision: the three Wardens in gunmetal + brass (owner, 2026-12-03).

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- build [--source-dir DIR]
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render --output NEW_DIR [--verify]

Shapes, rig, camera and frame are the accepted Phase A/B designs, built by the accepted tools
(infantry_warden_visuals.py through infantry_warden_roster.py, imported unchanged). Only the palette
changes: the 'ceramic' plates become forged gunmetal, 'ceramic-dark' becomes blackened steel, iron
darkens slightly, and trims (rims, rivets, crest base, iron badges, grille frame, buckle, collars,
coil rings, fittings) become worn brass. Team enamel, heat-cloth and glows are unchanged. The studio
gets a soft gradient world and a little more key/rim light, because metal is dark without reflections.
Sources go to art/source/army-expansion-infantry/warden-metal/; the ceramic sources stay as evidence.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import sys

import bpy

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('warden_roster_kit', HERE/'infantry_warden_roster.py')
rk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rk)
w = rk.w   # the single shared instance of the accepted Phase A kit
w.SOURCE_DIR = w.MOD/'art/source/army-expansion-infantry/warden-metal'
UNITS = ('trooper', 'breacher', 'engineer')
TITLES = {'trooper': 'Line Trooper', **rk.TITLES}
BRASS_PARTS = ('pauldron rim', 'pauldron rivet', 'crest base', 'badge', 'grille frame', 'belt buckle',
               'mast collar', 'coil ring', 'launcher muzzle', 'launcher rear vent', 'torch guard', 'flue cap',
               'exhaust cap', 'jib pulley', 'crane pivot', 'shroud fin', 'carbine muzzle', 'sight lens frame')
LIGHT_GAIN = {'key': 1.25, 'fill': 1.1, 'rim': 1.35}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def metal(name, base, rough, edge, tint=.16, wear=(.52, .58)):
    """Forged metal: brushed roughness breakup, faint blue/straw heat tint, bright worn edges."""
    m = bpy.data.materials.new('Warden '+name)
    nodes, links, p = w.principled(m)
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 9
    noise.inputs['Detail'].default_value = 5
    heat = nodes.new('ShaderNodeValToRGB')
    heat.color_ramp.elements[0].color = (base[0]*.8, base[1]*.9, base[2]*1.5, 1)
    heat.color_ramp.elements[1].color = (base[0]*1.5, base[1]*1.2, base[2]*.6, 1)
    links.new(noise.outputs['Fac'], heat.inputs['Fac'])
    tinted = w.mix_color(nodes, links, tint, base, heat.outputs['Color'])
    color = w.mix_color(nodes, links, w.edge_mask(nodes, links, *wear), tinted, edge)
    links.new(color, p.inputs['Base Color'])
    brush = nodes.new('ShaderNodeTexNoise')
    brush.inputs['Scale'].default_value = 140
    brush.inputs['Detail'].default_value = 2
    spread = nodes.new('ShaderNodeMapRange')
    spread.inputs['To Min'].default_value, spread.inputs['To Max'].default_value = rough-.08, rough+.08
    links.new(brush.outputs['Fac'], spread.inputs['Value'])
    links.new(spread.outputs['Result'], p.inputs['Roughness'])
    p.inputs['Metallic'].default_value = .95
    m['fc_material'] = name
    return m


_ceramic_library = w.library


def library():
    _ceramic_library()
    w.MATS.update({
        'ceramic': metal('gunmetal', (.40, .41, .44), .40, (.80, .80, .78)),
        'ceramic-dark': metal('blackened-steel', (.15, .155, .165), .48, (.50, .50, .48)),
        'iron': metal('iron', (.075, .078, .085), .5, (.36, .36, .35), tint=.25),
        'brass': metal('brass', (.60, .40, .13), .30, (.95, .78, .42), tint=.05, wear=(.53, .57)),
    })


def studio(title):
    s = w.studio(title)
    tree = s.world.node_tree
    coord = tree.nodes.new('ShaderNodeTexCoord')
    sep = tree.nodes.new('ShaderNodeSeparateXYZ')
    ramp = tree.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (.20, .20, .21, 1)
    ramp.color_ramp.elements[1].color = (.75, .76, .78, 1)
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .35, .75
    tree.links.new(coord.outputs['Generated'], sep.inputs['Vector'])
    tree.links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    tree.links.new(ramp.outputs['Color'], tree.nodes['Background'].inputs['Color'])
    tree.nodes['Background'].inputs['Strength'].default_value = .55
    for o in s.objects:
        if o.type == 'LIGHT':
            o.data.energy *= LIGHT_GAIN[o.name.split()[-1].split('.')[0]]
    return s


def brass_trims(s):
    count = 0
    for o in s.objects:
        if o.type != 'MESH' or not o.name.startswith('Warden '):
            continue
        part = o.name[len('Warden '):].split('.')[0]
        if any(part.startswith(k) for k in BRASS_PARTS):
            for i, mat in enumerate(o.data.materials):
                if mat and mat.get('fc_material') in ('gunmetal', 'blackened-steel', 'iron'):
                    o.data.materials[i] = w.MATS['brass']
                    count += 1
    return count


def build(names=UNITS):
    w.d.ready()
    if any((w.SOURCE_DIR/(n+'.blend')).exists() for n in names):
        raise FileExistsError('Sources already exist; render loads them instead')
    w.SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    previous = bpy.context.window.scene
    out = {}
    try:
        for name in names:
            s = studio(TITLES[name])
            library()
            s['fc_asset'] = name
            s['fc_review_only'] = True
            s['fc_style'] = 'Kiln Warden metal (gunmetal + brass)'
            s['fc_scale'] = .5
            s['fc_frame'] = w.FRAME
            w.ROOT = bpy.data.objects.new('Warden ground anchor', None)
            s.collection.objects.link(w.ROOT)
            w.ROOT['fc_root'] = 'ground'
            if name == 'trooper':
                rk.use_rig({}, rk.BASE_GUN)
                w.build_trooper(w.ROOT)
            else:
                {'breacher': rk.breacher, 'engineer': rk.engineer}[name]()
            trims = brass_trims(s)
            path = w.SOURCE_DIR/(name+'.blend')
            bpy.data.libraries.write(str(path), {s}, fake_user=True, compress=True)
            out[name] = {'scene': s.name, 'objects': len(s.objects), 'brass_slots': trims, 'sha256': sha(path)}
    finally:
        rk.use_rig({}, rk.BASE_GUN)
        bpy.context.window.scene = previous
    return out


def render(output, verify=False):
    """Phase A renderer (with the Phase B probe rule) over the three metal Wardens."""
    w.probe_pose = rk.probe_pose
    w.NAMES = UNITS
    result = w.render(output, verify)
    status = Path(output).resolve()/'render-status.json'
    receipt = json.loads(status.read_text())
    for p in (Path(__file__), HERE/'infantry_warden_roster.py'):
        receipt['scripts'][p.name] = sha(p)
    status.write_text(json.dumps(receipt, indent=2)+'\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--source-dir', type=Path, default=w.SOURCE_DIR, help='draft source directory')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    w.SOURCE_DIR = args.source_dir.resolve()
    if args.command == 'build':
        print(json.dumps(build()))
    else:
        if args.output is None:
            parser.error('render needs --output NEW_DIR')
        print(json.dumps(render(args.output, args.verify)))
