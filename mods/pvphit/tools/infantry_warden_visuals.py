"""Kiln Warden infantry (Phase A look-dev): Line Trooper on a real armature, rendered for review.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- build [--source-dir DIR]
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render --output NEW_DIR [--verify]

Art direction: docs/infantry-art-direction.md (owner decision 2026-12-03). Heavy kiln-fired
ceramic plate, layered pauldrons, crested grille-faced helmet, heat-cloth tabard with the
Directorate badge, chimney stack; 80x80 frame at scale 0.5 with the vehicle pixel density.

The body is a Skin-modifier under-suit converted to a mesh and weighted to a named armature
(bone names match the earlier pivot skeleton: body, hips, torso, head, hip/knee L/R,
shoulder/elbow L/R, weapon, back) so later animation keys bones. Armour, helmet, chimney and
carbine are curved-shell or rounded meshes parented rigidly to bones. Materials are a
procedural Cycles library (glazed ceramic with crackle and chipped edges, tempered iron with
heat tint, oxide heat-cloth, green ownership enamel, amber and cyan glows). Frames are rendered
4x (320 px) and downscaled to 80 px with ImageMagick. build() refuses to replace saved sources;
render directories are single-use. Offline review art only.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
import traceback

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
SOURCE_DIR = MOD/'art/source/army-expansion-infantry/warden'
NAMES = ('trooper',)
TITLES = {'trooper': 'Line Trooper'}
FRAME, SUPER, HERO = 80, 4, 640
ORTHO = 4.9*FRAME/128          # vehicle pixel density at the final 80 px size
TARGET_Z = 1.30                 # camera aim; the receipt records where the ground anchor lands
SAMPLES = 64
FACINGS = tuple(range(8))
spec = importlib.util.spec_from_file_location('warden_studio_helpers', HERE/'directorate_expansion_visuals.py')
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
MATS = {}
SCENE = ARM = ROOT = None


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------ materials
def principled(m):
    m.use_nodes = True
    nodes = m.node_tree.nodes
    return nodes, m.node_tree.links, nodes.get('Principled BSDF')


def edge_mask(nodes, links, low=.52, high=.58):
    """Convex-edge mask from Pointiness (Cycles), broken up with noise for chipped edges."""
    geo = nodes.new('ShaderNodeNewGeometry')
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = low, high
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 38
    noise.inputs['Detail'].default_value = 6
    mul = nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    links.new(geo.outputs['Pointiness'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], mul.inputs[0])
    links.new(noise.outputs['Fac'], mul.inputs[1])
    sharpen = nodes.new('ShaderNodeMapRange')
    sharpen.inputs['From Min'].default_value, sharpen.inputs['From Max'].default_value = .28, .42
    links.new(mul.outputs[0], sharpen.inputs['Value'])
    return sharpen.outputs['Result']


def mix_color(nodes, links, fac, a, b):
    mix = nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    for key, value in (('A', a), ('B', b)):
        if isinstance(value, tuple):
            mix.inputs[key].default_value = (*value, 1)
        else:
            links.new(value, mix.inputs[key])
    if isinstance(fac, float):
        mix.inputs['Factor'].default_value = fac
    else:
        links.new(fac, mix.inputs['Factor'])
    return mix.outputs['Result']


def ceramic(name, base, chip):
    """Glazed kiln ceramic: crackle lines, terracotta chips on worn edges, clear glaze coat."""
    m = bpy.data.materials.new('Warden '+name)
    nodes, links, p = principled(m)
    vor = nodes.new('ShaderNodeTexVoronoi')
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 26
    crack = nodes.new('ShaderNodeValToRGB')
    crack.color_ramp.elements[0].position, crack.color_ramp.elements[1].position = .0, .035
    links.new(vor.outputs['Distance'], crack.inputs['Fac'])
    inv = nodes.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1
    links.new(crack.outputs['Color'], inv.inputs[1])
    crackle = nodes.new('ShaderNodeMath')
    crackle.operation = 'MULTIPLY'
    crackle.inputs[1].default_value = .35
    links.new(inv.outputs[0], crackle.inputs[0])
    glaze = mix_color(nodes, links, crackle.outputs[0], base, tuple(v*.62 for v in base))
    color = mix_color(nodes, links, edge_mask(nodes, links), glaze, chip)
    links.new(color, p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = .42
    p.inputs['Coat Weight'].default_value = .55
    p.inputs['Coat Roughness'].default_value = .12
    m['fc_material'] = name
    return m


def iron(name, base=(.06, .066, .072)):
    """Tempered iron: blue/straw heat tint, bright worn edges."""
    m = bpy.data.materials.new('Warden '+name)
    nodes, links, p = principled(m)
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 7
    noise.inputs['Detail'].default_value = 4
    tint = nodes.new('ShaderNodeValToRGB')
    tint.color_ramp.elements[0].color = (.07, .09, .17, 1)
    tint.color_ramp.elements[1].color = (.21, .15, .06, 1)
    links.new(noise.outputs['Fac'], tint.inputs['Fac'])
    tinted = mix_color(nodes, links, .30, base, tint.outputs['Color'])
    color = mix_color(nodes, links, edge_mask(nodes, links, .53, .57), tinted, (.42, .42, .40))
    links.new(color, p.inputs['Base Color'])
    p.inputs['Metallic'].default_value = .85
    p.inputs['Roughness'].default_value = .42
    m['fc_material'] = name
    return m


def cloth(name, base=(.30, .065, .035)):
    """Oxide heat-cloth: weave bump, darker scorched lower hem (object Z)."""
    m = bpy.data.materials.new('Warden '+name)
    nodes, links, p = principled(m)
    coord = nodes.new('ShaderNodeTexCoord')
    sep = nodes.new('ShaderNodeSeparateXYZ')
    links.new(coord.outputs['Generated'], sep.inputs['Vector'])
    hem = nodes.new('ShaderNodeValToRGB')
    hem.color_ramp.elements[0].position, hem.color_ramp.elements[1].position = .05, .30
    links.new(sep.outputs['Z'], hem.inputs['Fac'])
    inv = nodes.new('ShaderNodeInvert')
    links.new(hem.outputs['Color'], inv.inputs['Color'])
    bw = nodes.new('ShaderNodeRGBToBW')
    links.new(inv.outputs['Color'], bw.inputs['Color'])
    color = mix_color(nodes, links, bw.outputs['Val'], base, (.03, .02, .015))
    links.new(color, p.inputs['Base Color'])
    wave = nodes.new('ShaderNodeTexWave')
    wave.inputs['Scale'].default_value = 60
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .25
    links.new(wave.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], p.inputs['Normal'])
    p.inputs['Roughness'].default_value = .88
    p.inputs['Sheen Weight'].default_value = .35
    m['fc_material'] = name
    return m


def flat(name, color, metal=0., rough=.5, emission=0., coat=0.):
    m = bpy.data.materials.new('Warden '+name)
    nodes, links, p = principled(m)
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    p.inputs['Coat Weight'].default_value = coat
    if emission:
        p.inputs['Emission Color'].default_value = (*color, 1)
        p.inputs['Emission Strength'].default_value = emission
    m['fc_material'] = name
    return m


def library():
    MATS.update({
        'ceramic': ceramic('ceramic', (.66, .61, .50), (.42, .19, .11)),
        'ceramic-dark': ceramic('ceramic-dark', (.46, .42, .35), (.30, .13, .08)),
        'iron': iron('iron'),
        'suit': flat('suit', (.035, .038, .042), .1, .72),
        'cloth': cloth('cloth'),
        'team': flat('team', (.025, .72, .06), 0, .32, coat=.4),
        'amber': flat('amber', (1, .42, .07), 0, .5, 7),
        'cyan': flat('cyan', (.18, .78, 1), 0, .4, 6),
        'black': flat('black', (.012, .012, .014), .3, .6),
        'review': flat('review', (.62, .06, .035), 0, .32, coat=.4),
    })


# ------------------------------------------------------------------ geometry
def finish(o, mat, bone, smooth=True):
    SCENE.collection.objects.link(o)
    o.data.materials.append(MATS[mat])
    if smooth:
        for poly in o.data.polygons:
            poly.use_smooth = True
    o['fc_part'] = o.name
    attach(o, bone)
    return o


def attach(o, bone):
    """Parent rigidly to a bone while keeping the world transform."""
    pb = ARM.pose.bones[bone]
    tail = ARM.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.bone.length, 0))
    o.parent, o.parent_type, o.parent_bone = ARM, 'BONE', bone
    o.matrix_parent_inverse = tail.inverted()


def place(o, loc, rot):
    o.location = loc
    o.rotation_euler = rot


def shell(name, center, radii, az, el, thick, mat, bone, rot=(0, 0, 0), seg=(14, 8), levels=2):
    """Partial ellipsoid plate: azimuth 0 faces -Y (front), elevation from the equator.
    Solidify gives thickness; subdivision rounds every edge (no hard box corners)."""
    mesh = bpy.data.meshes.new('Warden '+name)
    bm = bmesh.new()
    nu, nv = seg
    full = abs(az[1]-az[0]) >= 2*math.pi-1e-6
    cols = nu if full else nu+1
    grid = []
    for i in range(cols):
        a = az[0]+(az[1]-az[0])*i/nu
        col = []
        for j in range(nv+1):
            e = el[0]+(el[1]-el[0])*j/nv
            x, y, z = math.cos(e)*math.sin(a), -math.cos(e)*math.cos(a), math.sin(e)
            col.append(bm.verts.new((radii[0]*x, radii[1]*y, radii[2]*z)))
        grid.append(col)
    for i in range(nu if full else nu):
        a, b2 = grid[i], grid[(i+1) % cols]
        for j in range(nv):
            bm.faces.new((a[j], b2[j], b2[j+1], a[j+1]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)   # closes the pole when el reaches pi/2
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new('Warden '+name, mesh)
    place(o, center, rot)
    sol = o.modifiers.new('Plate thickness', 'SOLIDIFY')
    sol.thickness, sol.offset, sol.use_even_offset = thick, 0, True
    if levels:
        sub = o.modifiers.new('Rounded plate', 'SUBSURF')
        sub.levels = sub.render_levels = levels
    else:   # forged plate: keep the facets, bevel every crease
        bev = o.modifiers.new('Forged edges', 'BEVEL')
        bev.width, bev.segments, bev.limit_method, bev.angle_limit = .010, 2, 'ANGLE', .35
        o.modifiers.new('Plate normals', 'WEIGHTED_NORMAL').keep_sharp = True
    return finish(o, mat, bone)


def rounded(name, center, size, mat, bone, rot=(0, 0, 0), bevel=.03):
    """Bevelled block with smooth shading: boots, gauntlets, gun bodies."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = Vector((v.co.x*size[0], v.co.y*size[1], v.co.z*size[2]))
    mesh = bpy.data.meshes.new('Warden '+name)
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new('Warden '+name, mesh)
    place(o, center, rot)
    bev = o.modifiers.new('Worn edges', 'BEVEL')
    bev.width, bev.segments, bev.limit_method = bevel, 3, 'NONE'
    o.modifiers.new('Edge normals', 'WEIGHTED_NORMAL')
    return finish(o, mat, bone)


def tube(name, p0, p1, radius, mat, bone, verts=24, r1=None):
    """Cylinder or cone between two world points."""
    p0, p1 = Vector(p0), Vector(p1)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=radius, radius2=r1 if r1 is not None else radius,
                          depth=(p1-p0).length)
    mesh = bpy.data.meshes.new('Warden '+name)
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new('Warden '+name, mesh)
    o.location = (p0+p1)/2
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = (p1-p0).to_track_quat('Z', 'Y')
    bev = o.modifiers.new('Soft rims', 'BEVEL')
    bev.width, bev.segments, bev.limit_method = min(.012, radius*.3), 2, 'ANGLE'
    return finish(o, mat, bone)


def ball(name, center, radius, mat, bone):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=radius)
    mesh = bpy.data.meshes.new('Warden '+name)
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new('Warden '+name, mesh)
    o.location = center
    return finish(o, mat, bone)


# ------------------------------------------------------------------ skeleton + body
JOINTS = {   # rest pose, world space; heroic proportions (crest top about 2.3 BU)
    'pelvis': (0, 0, 1.0), 'waist': (0, 0, 1.15), 'chest': (0, -.01, 1.45), 'neck': (0, 0, 1.66),
    'head': (0, -.02, 1.86), 'crown': (0, 0, 2.02),
    'hip_l': (-.16, 0, .97), 'knee_l': (-.21, -.06, .56), 'ankle_l': (-.24, 0, .14), 'toe_l': (-.25, -.18, .07),
    'hip_r': (.16, 0, .97), 'knee_r': (.20, .02, .56), 'ankle_r': (.23, .08, .14), 'toe_r': (.24, -.10, .07),
    'shoulder_l': (-.34, 0, 1.56), 'elbow_l': (-.30, -.24, 1.30), 'wrist_l': (.07, -.48, 1.22),
    'shoulder_r': (.34, 0, 1.56), 'elbow_r': (.38, .02, 1.30), 'wrist_r': (.19, -.16, 1.20),
}
GUN = ((.20, -.06, 1.24), (-.02, -.92, 1.30))   # carbine butt -> muzzle, held forward at the hip
BONES = [  # name, head joint, tail joint, parent
    ('body', (0, 0, 0), 'pelvis', None), ('hips', 'pelvis', 'waist', 'body'), ('torso', 'waist', 'neck', 'hips'),
    ('head', 'neck', 'crown', 'torso'),
    ('hip_l', 'hip_l', 'knee_l', 'hips'), ('knee_l', 'knee_l', 'ankle_l', 'hip_l'),
    ('hip_r', 'hip_r', 'knee_r', 'hips'), ('knee_r', 'knee_r', 'ankle_r', 'hip_r'),
    ('shoulder_l', 'shoulder_l', 'elbow_l', 'torso'), ('elbow_l', 'elbow_l', 'wrist_l', 'shoulder_l'),
    ('shoulder_r', 'shoulder_r', 'elbow_r', 'torso'), ('elbow_r', 'elbow_r', 'wrist_r', 'shoulder_r'),
    ('weapon', GUN[0], GUN[1], 'torso'), ('back', (0, .26, 1.30), (0, .26, 1.70), 'torso'),
]


def point(j):
    return Vector(JOINTS[j]) if isinstance(j, str) else Vector(j)


def armature(root):
    global ARM
    data = bpy.data.armatures.new('Warden rig')
    ARM = bpy.data.objects.new('Warden rig', data)
    SCENE.collection.objects.link(ARM)
    ARM.parent = root
    bpy.context.view_layer.objects.active = ARM
    bpy.ops.object.mode_set(mode='EDIT')
    for name, h, t, parent in BONES:
        eb = data.edit_bones.new(name)
        eb.head, eb.tail = point(h), point(t)
        if parent:
            eb.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in ARM.pose.bones:
        pb.rotation_mode = 'XYZ'
    bpy.context.view_layer.update()
    return ARM


def undersuit():
    """Skin-modifier volumes -> real mesh, weighted to the nearest bones (smooth falloff)."""
    radius = {'pelvis': (.18, .13), 'waist': (.17, .13), 'chest': (.22, .15), 'neck': (.08, .08),
              'head': (.12, .13), 'hip_l': (.12, .12), 'knee_l': (.095, .10), 'ankle_l': (.075, .08),
              'toe_l': (.06, .06), 'shoulder_l': (.09, .09), 'elbow_l': (.075, .075), 'wrist_l': (.06, .06)}
    for k in list(radius):
        if k.endswith('_l'):
            radius[k[:-1]+'r'] = radius[k]
    edges = [('pelvis', 'waist'), ('waist', 'chest'), ('chest', 'neck'), ('neck', 'head'),
             ('pelvis', 'hip_l'), ('hip_l', 'knee_l'), ('knee_l', 'ankle_l'), ('ankle_l', 'toe_l'),
             ('pelvis', 'hip_r'), ('hip_r', 'knee_r'), ('knee_r', 'ankle_r'), ('ankle_r', 'toe_r'),
             ('chest', 'shoulder_l'), ('shoulder_l', 'elbow_l'), ('elbow_l', 'wrist_l'),
             ('chest', 'shoulder_r'), ('shoulder_r', 'elbow_r'), ('elbow_r', 'wrist_r')]
    names = list(radius)
    mesh = bpy.data.meshes.new('Warden skin graph')
    mesh.from_pydata([JOINTS[n] for n in names], [(names.index(a), names.index(b)) for a, b in edges], [])
    graph = bpy.data.objects.new('Warden skin graph', mesh)
    SCENE.collection.objects.link(graph)
    graph.modifiers.new('Skin', 'SKIN')
    for i, n in enumerate(names):
        sv = mesh.skin_vertices[0].data[i]
        sv.radius = radius[n]
        sv.use_root = n == 'pelvis'
    sub = graph.modifiers.new('Smooth', 'SUBSURF')
    sub.levels = sub.render_levels = 2
    bpy.context.view_layer.update()
    body = bpy.data.meshes.new_from_object(graph.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(graph)
    bpy.data.meshes.remove(mesh)
    o = bpy.data.objects.new('Warden undersuit', body)
    SCENE.collection.objects.link(o)
    o.data.materials.append(MATS['suit'])
    for poly in o.data.polygons:
        poly.use_smooth = True
    segs = {name: (point(h), point(t)) for name, h, t, _ in BONES if name not in ('weapon', 'back', 'body')}
    groups = {name: o.vertex_groups.new(name=name) for name in segs}
    for v in o.data.vertices:
        dist = []
        for name, (a, b2) in segs.items():
            ab = b2-a
            t = max(0., min(1., (v.co-a).dot(ab)/ab.length_squared))
            dist.append(((v.co-(a+ab*t)).length, name))
        dist.sort()
        near = dist[:2]
        w = [1/max(dd, 1e-4)**6 for dd, _ in near]
        for (dd, name), wi in zip(near, w):
            groups[name].add([v.index], wi/sum(w), 'REPLACE')
    o.modifiers.new('Rig', 'ARMATURE').object = ARM
    o.parent = ARM
    o['fc_part'] = 'undersuit'
    return o


# ------------------------------------------------------------------ Kiln Warden kit
def badge(center, scale, bone, mat='iron'):
    """Directorate badge: three upright bars and a crossbeam (as on the vehicles/buildings)."""
    x, y, z = center
    for dx, h in ((-.24, .33), (0, .48), (.24, .33)):
        rounded('badge bar', (x+dx*scale, y, z+(h/2-.12)*scale), (.10*scale, .03, h*scale), mat, bone, bevel=.006)
    rounded('badge beam', (x, y-.004, z-.10*scale), (.62*scale, .03, .07*scale), mat, bone, bevel=.006)


def fin(name, center, r_in, r_out, a0, a1, thick, mat, bone, steps=14):
    """Crest fin: a flat arc in the YZ plane (angle 0 = straight up, negative = toward the face)."""
    bm = bmesh.new()
    inner, outer = [], []
    for i in range(steps+1):
        a = a0+(a1-a0)*i/steps
        taper = 1-.35*abs(2*i/steps-1)**2          # tallest over the crown
        r2 = r_in+(r_out-r_in)*taper
        inner.append(bm.verts.new((0, math.sin(a)*r_in, math.cos(a)*r_in)))
        outer.append(bm.verts.new((0, math.sin(a)*r2, math.cos(a)*r2)))
    for i in range(steps):
        bm.faces.new((inner[i], inner[i+1], outer[i+1], outer[i]))
    mesh = bpy.data.meshes.new('Warden '+name)
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new('Warden '+name, mesh)
    o.location = center
    sol = o.modifiers.new('Fin thickness', 'SOLIDIFY')
    sol.thickness, sol.offset = thick, 0
    bev = o.modifiers.new('Fin edges', 'BEVEL')
    bev.width, bev.segments = .012, 2
    return finish(o, mat, bone)


def helmet():
    c = Vector(JOINTS['head'])
    shell('helmet dome', c+Vector((0, .01, .02)), (.18, .19, .20), (0, 2*math.pi), (.12, math.pi/2), .035,
          'ceramic', 'head', seg=(20, 6))
    shell('helmet nape', c+Vector((0, .01, .02)), (.18, .19, .20), (1.3, 2*math.pi-1.3), (-.45, .14), .035,
          'ceramic', 'head', seg=(12, 3))
    shell('helmet brow', c+Vector((0, -.005, .03)), (.195, .20, .06), (-1.75, 1.75), (-.25, .45), .03,
          'ceramic-dark', 'head', seg=(16, 3))
    for side in (-1, 1):
        shell('cheek guard', c+Vector((side*.13, -.03, -.08)), (.08, .12, .12),
              (.5, 2.2) if side > 0 else (-2.2, -.5), (-.9, .6), .025, 'ceramic', 'head', seg=(6, 5))
    # Kiln grille faceplate: an iron mask, amber furnace glow behind four horizontal bars.
    shell('face mask', c+Vector((0, -.02, -.03)), (.16, .19, .15), (-1.3, 1.3), (-.95, .25), .03, 'iron', 'head',
          seg=(8, 4), levels=0)
    rounded('grille glow', c+Vector((0, -.205, -.03)), (.19, .02, .13), 'amber', 'head', bevel=.01)
    for i in range(4):
        z = .02-i*.035
        tube('grille bar', c+Vector((-.11, -.225, z)), c+Vector((.11, -.225, z)), .014, 'iron', 'head', verts=10)
    # Crest: a tall fired fin from brow to nape in ownership enamel, on an iron base.
    fin('crest', c+Vector((0, .01, .0)), .19, .33, -.95, 1.55, .065, 'team', 'head')
    fin('crest base', c+Vector((0, .01, .0)), .185, .215, -1.0, 1.6, .09, 'iron', 'head')


def torso_armor():
    c = Vector(JOINTS['chest'])
    shell('breastplate', c+Vector((0, -.03, -.02)), (.30, .24, .32), (-1.8, 1.8), (-.8, 1.0), .055,
          'ceramic', 'torso', seg=(8, 5), levels=0)
    shell('backplate', c+Vector((0, .02, -.03)), (.27, .22, .30), (1.55, 4.73), (-.75, .95), .05,
          'ceramic-dark', 'torso', seg=(12, 7))
    for i, z in enumerate((1.20, 1.27)):
        shell(f'abdomen lame {i}', (0, -.01, z), (.25-.01*i, .21, .05), (-1.9, 1.9), (-.4, .4), .03,
              'ceramic-dark', 'torso', seg=(14, 2))
    shell('gorget', (0, 0, 1.63), (.18, .16, .09), (0, 2*math.pi), (-.5, .9), .035, 'iron', 'torso', seg=(16, 4))
    badge((0, c.y-.29, c.z+.05), .30, 'torso', 'team')
    tube('belt', (0, 0, 1.08), (0, 0, 1.17), .225, 'iron', 'hips', verts=28)
    rounded('belt buckle', (0, -.235, 1.125), (.14, .045, .10), 'ceramic-dark', 'hips', bevel=.015)
    for side in (-1, 1):
        rounded('belt pouch', (side*.18, -.18, 1.08), (.10, .08, .11), 'cloth', 'hips', bevel=.02)
    # Heat-cloth tabard front and back (oxide, scorched hem), the badge embossed in iron on the front.
    for name, y, sign in (('tabard front', -.21, -1), ('tabard back', .20, 1)):
        bm = bmesh.new()
        rows, cols = 8, 4
        verts = [[bm.verts.new((-.15+.30*i/cols, sign*.025*math.sin(math.pi*i/cols)+.012*math.sin(j*1.9),
                                -.56*j/rows)) for i in range(cols+1)] for j in range(rows+1)]
        for j in range(rows):
            for i in range(cols):
                bm.faces.new((verts[j][i], verts[j][i+1], verts[j+1][i+1], verts[j+1][i]))
        mesh = bpy.data.meshes.new('Warden '+name)
        bm.to_mesh(mesh)
        bm.free()
        o = bpy.data.objects.new('Warden '+name, mesh)
        o.location = (0, y, 1.10)
        o.rotation_euler = (sign*-.10, 0, 0)
        sol = o.modifiers.new('Cloth thickness', 'SOLIDIFY')
        sol.thickness = .022
        sub = o.modifiers.new('Cloth smooth', 'SUBSURF')
        sub.levels = sub.render_levels = 1
        finish(o, 'cloth', 'hips')
    badge((0, -.245, .90), .20, 'hips', 'iron')


def pauldrons():
    for side, key in ((-1, 'l'), (1, 'r')):
        x, z = side*.41, 1.61
        tilt = (0, side*.45, 0)
        shell(f'pauldron cap {key}', (x, 0, z), (.215, .23, .12), (0, 2*math.pi), (0, math.pi/2), .045, 'team',
              'torso', rot=tilt, seg=(10, 3), levels=0)
        shell(f'pauldron rim {key}', (x, 0, z), (.232, .247, .035), (0, 2*math.pi), (-.15, .2), .03, 'iron',
              'torso', rot=tilt, seg=(10, 1), levels=0)
        for i in range(2):   # two ceramic lames hanging down the outer arm
            shell(f'pauldron lame {key}{i}', (x+side*.03*(i+1), 0, z-.08*(i+1)), (.225+.01*i, .24+.01*i, .06),
                  (0, 2*math.pi), (-.35, .45), .03, 'ceramic', 'torso', rot=tilt, seg=(10, 2), levels=0)
        for k in range(6):   # rivet row along the rim
            a = -1.3+k*.52
            ball('pauldron rivet', (x+side*.03+math.sin(a)*.16, -math.cos(a)*.19, z+side*-math.sin(a)*.0+.03),
                 .017, 'iron', 'torso')


def limbs_armor():
    for side, key in ((-1, 'l'), (1, 'r')):
        hip, knee, ankle, toe = (point(f'{n}_{key}') for n in ('hip', 'knee', 'ankle', 'toe'))
        mid = (hip+knee)/2
        shell(f'tasset {key}', (mid.x+side*.04, mid.y-.03, mid.z+.14), (.16, .145, .19), (-2.0, 2.0), (-.9, .9), .04,
              'ceramic', f'hip_{key}', seg=(7, 3), levels=0)
        tube(f'thigh guard {key}', hip+(knee-hip)*.35, hip+(knee-hip)*.9, .125, 'iron', f'hip_{key}', verts=8, r1=.105)
        shell(f'knee cop {key}', (knee.x, knee.y-.08, knee.z+.01), (.10, .08, .10), (-1.4, 1.4), (-1.0, 1.3), .03,
              'ceramic-dark', f'knee_{key}', seg=(6, 3), levels=0)
        tube(f'greave {key}', knee+(ankle-knee)*.15, knee+(ankle-knee)*.85, .10, 'iron', f'knee_{key}', verts=8,
             r1=.125)
        shell(f'greave ridge {key}', ((knee+ankle)/2).to_tuple(), (.075, .15, .20), (-.7, .7), (-1.1, 1.1), .035,
              'ceramic', f'knee_{key}', seg=(4, 4), levels=0)
        # Heavy stepped boots: iron sole, dark ceramic upper, glazed toe cap.
        rounded(f'boot sole {key}', (ankle.x, ankle.y-.06, .04), (.20, .36, .08), 'iron', f'knee_{key}', bevel=.03)
        rounded(f'boot upper {key}', (ankle.x, ankle.y-.03, .135), (.17, .25, .16), 'ceramic-dark', f'knee_{key}',
                bevel=.04)
        shell(f'toe cap {key}', (toe.x, toe.y-.02, .09), (.09, .10, .075), (-1.6, 1.6), (0, math.pi/2), .025,
              'ceramic', f'knee_{key}', seg=(8, 4))
        sh, el, wr = (point(f'{n}_{key}') for n in ('shoulder', 'elbow', 'wrist'))
        tube(f'rerebrace {key}', sh+(el-sh)*.3, sh+(el-sh)*.9, .085, 'iron', f'shoulder_{key}', verts=8)
        tube(f'vambrace {key}', el+(wr-el)*.15, el+(wr-el)*.75, .088, 'ceramic', f'elbow_{key}', verts=8, r1=.07)
        ball(f'elbow cop {key}', el, .07, 'iron', f'shoulder_{key}')
        rounded(f'gauntlet {key}', wr, (.11, .13, .11), 'iron', f'elbow_{key}', bevel=.035)


def chimney():
    """Back kiln cell with one tall finned stack (asymmetric, left) and a short exhaust (right)."""
    rounded('kiln cell', (0, .31, 1.36), (.38, .18, .42), 'iron', 'back', bevel=.05)
    rounded('kiln cell door', (.05, .405, 1.33), (.20, .02, .22), 'ceramic-dark', 'back', bevel=.012)
    for i in range(3):
        tube('cell vent', (-.02, .42, 1.27+i*.05), (.12, .42, 1.27+i*.05), .011, 'amber', 'back', verts=8)
    x = -.14
    tube('flue', (x, .33, 1.52), (x, .33, 2.00), .07, 'iron', 'back')
    for k in range(4):
        tube('cooling fin', (x, .33, 1.64+k*.075), (x, .33, 1.66+k*.075), .105, 'ceramic-dark', 'back', verts=20)
    tube('flue cap', (x, .33, 2.00), (x, .33, 2.10), .075, 'iron', 'back', r1=.115)
    tube('ember glow', (x, .33, 2.095), (x, .33, 2.105), .068, 'amber', 'back', verts=16)
    tube('exhaust', (.15, .35, 1.55), (.15, .35, 1.76), .04, 'iron', 'back')
    tube('exhaust cap', (.15, .35, 1.76), (.15, .35, 1.80), .045, 'ceramic-dark', 'back', r1=.06)


def carbine():
    """Kiln carbine, oversized for readability: ceramic stock, finned shroud, drum, cyan cell."""
    a, b2 = Vector(GUN[0]), Vector(GUN[1])
    axis = (b2-a).normalized()
    at = lambda t: a+axis*t
    rot = axis.to_track_quat('-Y', 'Z').to_euler()
    rounded('carbine receiver', at(.32), (.10, .40, .15), 'iron', 'weapon', rot=rot, bevel=.025)
    rounded('carbine stock', at(.03), (.09, .24, .13), 'ceramic', 'weapon', rot=rot, bevel=.03)
    rounded('carbine handguard', at(.55), (.085, .16, .10), 'ceramic', 'weapon', rot=rot, bevel=.025)
    tube('carbine shroud', at(.60), at(.82), .05, 'iron', 'weapon')
    for k in range(4):
        tube('shroud fin', at(.64+k*.045), at(.655+k*.045), .07, 'ceramic-dark', 'weapon', verts=16)
    tube('carbine muzzle', at(.82), at(.89), .04, 'iron', 'weapon', r1=.05)
    tube('drum magazine', at(.34)+Vector((0, 0, -.14)), at(.34)+Vector((0, 0, -.06)), .075, 'ceramic-dark', 'weapon')
    rounded('induction cell', at(.25)+Vector((0, 0, .09)), (.055, .12, .045), 'cyan', 'weapon', rot=rot, bevel=.01)


def build_trooper(root):
    armature(root)
    undersuit()
    helmet()
    torso_armor()
    pauldrons()
    limbs_armor()
    chimney()
    carbine()


# ------------------------------------------------------------------ studio
def studio(name):
    global SCENE
    s = bpy.data.scenes.new('FC Warden '+name)
    SCENE = s
    bpy.context.window.scene = s
    s.render.engine = 'CYCLES'
    s.cycles.device = 'CPU'
    s.cycles.samples = SAMPLES
    s.cycles.use_denoising = True
    s.cycles.seed = 91
    s.render.threads_mode, s.render.threads = 'FIXED', 4
    s.render.film_transparent = True
    s.render.image_settings.file_format = 'PNG'
    s.render.image_settings.color_mode = 'RGBA'
    s.render.resolution_x = s.render.resolution_y = FRAME*SUPER
    s.render.resolution_percentage = 100
    s.view_settings.view_transform, s.view_settings.look = 'Standard', 'None'
    s.view_settings.exposure = -.55
    s.world = bpy.data.worlds.new('Warden studio '+name)
    s.world.use_nodes = True
    bg = s.world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (.30, .31, .33, 1)
    bg.inputs['Strength'].default_value = .30
    target = Vector((0, 0, TARGET_Z))
    cam_data = bpy.data.cameras.new('Warden sprite camera')
    cam_data.type, cam_data.ortho_scale = 'ORTHO', ORTHO
    cam = bpy.data.objects.new('Warden sprite camera', cam_data)
    s.collection.objects.link(cam)
    cam.location = target+Vector((0, -8, 8))   # same direction as every pvphit sprite camera
    cam.rotation_euler = (target-cam.location).to_track_quat('-Z', 'Y').to_euler()
    s.camera = cam
    # Warm key, cool fill, strong rim from behind for silhouette separation.
    for lname, loc, power, size, color in (('key', (-3.5, -4.5, 6.5), 620, 4, (1, .93, .84)),
                                           ('fill', (4.5, -2.5, 3.0), 190, 5, (.78, .86, 1)),
                                           ('rim', (1.5, 5.5, 5.0), 900, 2.5, (1, .95, .88))):
        ld = bpy.data.lights.new('Warden '+lname, 'AREA')
        ld.energy, ld.size, ld.color = power, size, color
        lo = bpy.data.objects.new('Warden '+lname, ld)
        s.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 1.2))-Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return s


def build(names=NAMES):
    global ROOT
    d.ready()
    out = {}
    if any((SOURCE_DIR/(n+'.blend')).exists() for n in names):
        raise FileExistsError('Sources already exist; render loads them instead')
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    previous = bpy.context.window.scene
    try:
        for name in names:
            s = studio(TITLES[name])
            library()
            s['fc_asset'] = name
            s['fc_review_only'] = True
            s['fc_style'] = 'Kiln Warden'
            s['fc_scale'] = .5
            s['fc_frame'] = FRAME
            ROOT = bpy.data.objects.new('Warden ground anchor', None)
            s.collection.objects.link(ROOT)
            ROOT['fc_root'] = 'ground'
            {'trooper': build_trooper}[name](ROOT)
            path = SOURCE_DIR/(name+'.blend')
            bpy.data.libraries.write(str(path), {s}, fake_user=True, compress=True)
            out[name] = {'scene': s.name, 'objects': len(s.objects), 'sha256': sha(path)}
    finally:
        bpy.context.window.scene = previous
    return out


def load(name):
    with bpy.data.libraries.load(str(SOURCE_DIR/(name+'.blend')), link=False) as (src, dst):
        matches = [n for n in src.scenes if n.startswith('FC Warden ')]
        if len(matches) != 1:
            raise ValueError('Expected one Warden scene in '+name)
        dst.scenes = matches
    return dst.scenes[0]


# ------------------------------------------------------------------ render
def probe_pose(s, kind):
    rig = next(o for o in s.objects if o.type == 'ARMATURE')
    for pb in rig.pose.bones:
        pb.rotation_euler = (0, 0, 0)
    rig.location, rig.rotation_euler = (0, 0, 0), (0, 0, 0)
    if kind == 'stride':
        for key, sgn in (('l', 1), ('r', -1)):
            rig.pose.bones[f'hip_{key}'].rotation_euler = (.55*sgn, 0, 0)
            rig.pose.bones[f'knee_{key}'].rotation_euler = (-.35, 0, 0)
        rig.pose.bones['torso'].rotation_euler = (-.15, 0, 0)
    elif kind == 'lying':
        rig.rotation_euler = (0, math.pi/2, 0)
        rig.location = (-1.12, .25, .22)


def downscale(master, final):
    final.parent.mkdir(parents=True, exist_ok=True)
    subprocess.check_call(['magick', str(master), '-filter', 'Lanczos', '-resize', f'{FRAME}x{FRAME}',
                           '-unsharp', '0x0.6+0.5+0', '-define', 'png:color-type=6', 'PNG32:'+str(final)])


def render(output, verify=False):
    d.ready()
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    if verify and (MOD/'art') in output.parents:
        raise ValueError('Verification renders must be written outside the art tree')
    output.mkdir(parents=True)
    state = {'running': True, 'done': 0, 'total': 0, 'error': None, 'outputs': [], 'verify': verify,
             'sources': {n: sha(SOURCE_DIR/(n+'.blend')) for n in NAMES},
             'scripts': {p.name: sha(p) for p in (Path(__file__), HERE/'directorate_expansion_visuals.py',
                                                  HERE/'refine_visuals.py')},
             'blender': bpy.app.version_string, 'frame': FRAME, 'supersample': SUPER, 'samples': SAMPLES,
             'ortho_scale': ORTHO, 'camera_target_z': TARGET_Z, 'anchor_px': {}}

    def status():
        tmp = output/'render-status.tmp'
        tmp.write_text(json.dumps(state, indent=2)+'\n')
        tmp.replace(output/'render-status.json')

    previous = bpy.context.window.scene
    try:
        for name in NAMES:
            s = load(name)
            bpy.context.window.scene = s
            root = next(o for o in s.objects if o.get('fc_root') == 'ground')
            cam = s.camera
            rest = (cam.location.copy(), cam.data.ortho_scale)
            bpy.context.view_layer.update()
            v = world_to_camera_view(s, cam, Vector((0, 0, 0)))
            state['anchor_px'][name] = [round(v.x*FRAME, 2), round((1-v.y)*FRAME, 2)]
            jobs = [('rest', 0), ('rest', 3), ('stride', 2)] if verify else \
                [('rest', f) for f in FACINGS]+[('stride', 2), ('stride', 0), ('lying', 0),
                                                 ('hero', 1), ('turn', 0), ('turn', 2), ('turn', 4)]
            state['total'] += len(jobs)
            team = [(o, i) for o in s.objects if o.type == 'MESH' for i, m in enumerate(o.data.materials)
                    if m and m.get('fc_material') == 'team']
            # Presentation red for hero/turnaround (unused materials are not saved, so made here).
            review = flat('review', (.62, .06, .035), 0, .32, coat=.4)
            for kind, facing in jobs:
                presentation = kind in ('hero', 'turn')
                probe_pose(s, kind if kind in ('stride', 'lying') else 'rest')
                root.rotation_euler.z = math.radians(facing*45)
                for o, i in team:
                    o.data.materials[i] = review if presentation else MATS_team(o, i, s)
                if presentation:
                    s.render.resolution_x = s.render.resolution_y = HERO if kind == 'hero' else 480
                    cam.data.ortho_scale = 2.7
                    cam.location = rest[0]+Vector((0, 0, -.18))
                else:
                    s.render.resolution_x = s.render.resolution_y = FRAME*SUPER
                    cam.location, cam.data.ortho_scale = rest[0].copy(), rest[1]
                rel = (f'{name}/hero.png' if kind == 'hero' else f'{name}/turn/{facing}.png' if kind == 'turn'
                       else f'{name}/{kind}/{facing}.png' if kind == 'rest' else f'{name}/probe/{kind}-{facing}.png')
                master = output/'master'/rel
                master.parent.mkdir(parents=True, exist_ok=True)
                s.render.filepath = str(master)
                bpy.ops.render.render(write_still=True, scene=s.name)
                if presentation:
                    (output/rel).parent.mkdir(parents=True, exist_ok=True)
                    master.replace(output/rel)
                else:
                    downscale(master, output/rel)
                state['outputs'].append(rel)
                state['done'] += 1
            for o, i in team:
                o.data.materials[i] = MATS_team(o, i, s)
            probe_pose(s, 'rest')
            root.rotation_euler.z = 0
            cam.location, cam.data.ortho_scale = rest
        state['running'] = False
    except Exception:
        state.update(running=False, error=traceback.format_exc())
        raise
    finally:
        bpy.context.window.scene = previous
        status()
    return {k: state[k] for k in ('done', 'total', 'error', 'anchor_px')}


def MATS_team(o, i, s):
    return next(m for m in bpy.data.materials if m.get('fc_material') == 'team')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--source-dir', type=Path, default=SOURCE_DIR,
                        help='draft source directory for look iteration (default: the reviewed source path)')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    SOURCE_DIR = args.source_dir.resolve()
    if args.command == 'build':
        print(json.dumps(build()))
    else:
        if args.output is None:
            parser.error('render needs --output NEW_DIR')
        print(json.dumps(render(args.output, args.verify)))
