"""Shared v2 "gothic industrial" parts and weathering for the army-expansion buildings.

Kiln Directorate originals only: pointed arches, buttresses, pinnacles, spires,
crenellations, ownership banners, chains, wax-seal tags, pipe runs, rivets and an
original kiln/flame emblem. No third-party insignia or iconography.

Geometry goes through the accepted, unchanged directorate_expansion_visuals.py
helpers (bind(d) with d.SCENE / d.ROOT already set by the caller). Every part carries
fc_part. Banners use the existing 'team' material so ownership masks and the red hero
swap work unchanged. weather() swaps the four structural roles for darker grimed
copies with NEW fc_material roles ('grime-<role>'); the renderers ignore those roles.
No simulation and no render-time randomness. Frozen once the Muster v2 pilot is
accepted; later additions go into a separate module so recorded hashes stay valid.
"""
import math

import bmesh
import bpy
from mathutils import Vector

d = b = None


def bind(module):
    """Use the caller's directorate_expansion_visuals module (and its refine_visuals)."""
    global d, b
    d, b = module, module.b


def _tag(o, name):
    o['fc_part'] = name
    return o


def _link_new(name, mesh, mat, parent):
    o = bpy.data.objects.new('Expansion ' + name, mesh)
    d.SCENE.collection.objects.link(o)
    b.finish(o, 'Expansion ' + name, mat, parent or d.ROOT)
    return _tag(o, name)


def prism(name, points, y0, y1, mat='ceramic', parent=None):
    """Extrude a simple XZ polygon (list of (x, z)) between y0 and y1."""
    bm = bmesh.new()
    front = [bm.verts.new((x, y0, z)) for x, z in points]
    back = [bm.verts.new((x, y1, z)) for x, z in points]
    n = len(points)
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[i], back[i], back[j], front[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new('Expansion ' + name)
    bm.to_mesh(mesh)
    bm.free()
    return _link_new(name, mesh, mat, parent)


def cone(name, loc, radius1, radius2, depth, mat='iron', parent=None, vertices=4, rot=(0, 0, math.pi / 4)):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius1, radius2=radius2, depth=depth,
                                    location=loc, rotation=rot)
    return _tag(b.finish(bpy.context.object, 'Expansion ' + name, mat, parent or d.ROOT), name)


def ball(name, loc, radius, mat='edge', parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, radius=radius, location=loc)
    o = bpy.context.object
    for poly in o.data.polygons:
        poly.use_smooth = True
    return _tag(b.finish(o, 'Expansion ' + name, mat, parent or d.ROOT), name)


def slab(name, start, end, width, thickness, mat='ceramic', parent=None):
    """Flat strut between two points; width runs along the axis closest to world X/Y."""
    start, end = Vector(start), Vector(end)
    o = d.box(name, (start + end) / 2, (width, thickness, (end - start).length), mat, parent, .01)
    o.rotation_euler = (end - start).to_track_quat('Z', 'Y').to_euler()
    return o


# --- gothic profile -------------------------------------------------------------

def _arc(cx, zs, hw, radius, inset=0., n=8, side=-1):
    """Points of one pointed-arch side from its springing to the apex.
    side=-1 is the left arc (centred right of the axis), side=+1 the right one."""
    centre = cx - side * (radius - hw)
    r = radius - inset
    apex = math.acos(min(1., (radius - hw) / r))
    return [(centre + side * r * math.cos(t), zs + r * math.sin(t))
            for t in (apex * i / n for i in range(n + 1))]


def pointed_profile(cx, zs, hw, radius, n=8):
    """Closed outline of a pointed arch (springing line at zs, half width hw)."""
    left = _arc(cx, zs, hw, radius, n=n, side=-1)
    right = _arc(cx, zs, hw, radius, n=n, side=1)
    return left + list(reversed(right))[1:]


def pointed_arch(name, cx, y0, y1, zs, hw, radius, thickness, mat='ceramic', parent=None, n=8):
    """Arch ring as two halves (each a simple polygon), springing at zs."""
    parts = []
    for side in (-1, 1):
        outer = _arc(cx, zs, hw, radius, n=n, side=side)
        inner = _arc(cx, zs, hw, radius, thickness, n=n, side=side)
        outer[-1] = (cx, outer[-1][1])
        inner[-1] = (cx, inner[-1][1])
        parts.append(prism(name, outer + list(reversed(inner)), y0, y1, mat, parent))
    return parts


def pointed_panel(name, cx, y0, y1, zs, hw, radius, bottom, mat='ceramic', parent=None, n=8):
    """Solid pointed-top panel (tympanum, lancet) from `bottom` up to the apex."""
    outline = pointed_profile(cx, zs, hw, radius, n)
    return prism(name, [(cx - hw, bottom)] + outline + [(cx + hw, bottom)], y0, y1, mat, parent)


def lancet(name, x, y, z0, z1, width, glow=True, parent=None):
    """Front-facing (-Y) lancet window: black pointed opening, optional amber glow."""
    hw = width / 2
    parts = [pointed_panel(name, x, y - .012, y + .012, z1 - width, hw, width * .9, z0, 'black', parent)]
    if glow:
        parts.append(d.box(name + ' glow', (x, y - .016, z0 + (z1 - z0) * .3), (width * .55, .006, (z1 - z0) * .22),
                           'amber', parent, 0))
    return parts


def pinnacle(name, x, y, z, width, shaft, spike, mat='ceramic', parent=None):
    """Square shaft, iron collar, pyramid spike and finial ball."""
    return [d.box(name + ' shaft', (x, y, z + shaft / 2), (width, width, shaft), mat, parent, .01),
            d.box(name + ' collar', (x, y, z + shaft), (width * 1.22, width * 1.22, .05), 'iron', parent, .006),
            cone(name + ' spike', (x, y, z + shaft + spike / 2), width * .78, 0, spike, 'iron', parent),
            ball(name + ' finial', (x, y, z + shaft + spike + width * .10), width * .16, 'edge', parent)]


def spire(name, x, y, z, radius, height, parent=None):
    """Octagonal spire with a collar ring and finial."""
    return [d.cyl(name + ' collar', (x, y, z + .03), radius * 1.15, .06, 'iron', parent),
            cone(name + ' spike', (x, y, z + .06 + height / 2), radius, 0, height, 'iron', parent, 8, (0, 0, 0)),
            ball(name + ' finial', (x, y, z + .06 + height + radius * .12), radius * .2, 'edge', parent)]


def buttress(name, x, y_wall, z0, z1, width, depth, face=-1, steps=2, parent=None):
    """Stepped buttress standing against a wall face, with sloped weathering caps."""
    parts, h = [], (z1 - z0) / steps
    for k in range(steps):
        dk = depth * (1 - .32 * k)
        yc = y_wall + face * dk / 2
        zb = z0 + k * h
        parts.append(d.box(name, (x, yc, zb + h / 2), (width, dk, h), 'ceramic', parent, .012))
        cap = d.box(name + ' cap', (x, y_wall + face * dk * .78, zb + h - .02), (width * 1.04, dk * .5, .07),
                    'iron', parent, .008)
        cap.rotation_euler = (face * -.55, 0, 0)
        parts.append(cap)
    return parts


def crenellation(name, start, end, z, count, size=(.14, .14, .14), mat='iron', parent=None):
    start, end = Vector(start), Vector(end)
    return [d.box(name, tuple(start + (end - start) * (i / max(1, count - 1))) [:2] + (z + size[2] / 2,),
                  size, mat, parent, .006) for i in range(count)]


# --- machinery ------------------------------------------------------------------

def rivet_row(name, start, end, count, radius=.022, rot=(math.pi / 2, 0, 0), parent=None):
    """Rivet heads sharing one mesh (linked duplicates)."""
    start, end = Vector(start), Vector(end)
    first = d.cyl(name, tuple(start), radius, .022, 'edge', parent, rot)
    parts = [first]
    for i in range(1, count):
        o = first.copy()
        o.location = start + (end - start) * (i / max(1, count - 1))
        d.SCENE.collection.objects.link(o)
        parts.append(o)
    return parts


def pipe_run(name, points, radius=.05, valves=(), valve_axis=(math.pi / 2, 0, 0), parent=None):
    """Pipe through `points` with joint collars and optional valve wheels at point indices."""
    parts = []
    for a, c in zip(points, points[1:]):
        parts.append(d.link(name, a, c, radius, 'rust', parent))
    for p in points[1:-1]:
        parts.append(ball(name + ' elbow', p, radius * 1.18, 'iron', parent))
    for p in (points[0], points[-1]):
        parts.append(d.cyl(name + ' flange', p, radius * 1.45, .04, 'iron', parent))
    for i in valves:
        x, y, z = points[i]
        parts.append(d.cyl(name + ' valve wheel', (x, y - radius * 2.2, z), radius * 2.1, .025, 'edge', parent,
                           valve_axis))
        parts.append(d.link(name + ' valve stem', (x, y, z), (x, y - radius * 2.2, z), radius * .3, 'iron', parent))
    return parts


def cable_bundle(name, points, strands=3, radius=.022, parent=None):
    parts = []
    for k in range(strands):
        off = (k - (strands - 1) / 2) * radius * 2.3
        o = d.hose(name, [(x, y, z + off) for x, y, z in points], radius, parent)
        parts.append(_tag(o, name))
    return parts


def chain(name, top, length, links=7, parent=None):
    x, y, z = top
    step = length / links
    parts = []
    for i in range(links):
        o = d.box(name, (x, y, z - step * (i + .5)), (.034, .012, step * 1.25), 'edge', parent, .004)
        o.rotation_euler = (0, 0, (math.pi / 2) * (i % 2))
        parts.append(o)
    return parts


def seal_tag(name, x, y, z, parent=None):
    """Wax seal (rust disc) with a parchment strip hanging from it; faces -Y."""
    strip = d.box(name + ' parchment', (x + .01, y + .006, z - .11), (.055, .008, .18), 'ceramic', parent, .002)
    strip.rotation_euler = (0, .12, 0)
    return [d.cyl(name + ' wax', (x, y, z), .05, .025, 'rust', parent, (math.pi / 2, 0, 0)), strip]


def banner(name, x, y, z_top, width, height, parent=None, tail_name=None):
    """Hanging ownership banner facing -Y: iron pole with finials, team cloth with a
    swallowtail, ceramic hem. The lower tail is a separate part so damage can tear it."""
    hw, t = width / 2, .022
    split = z_top - height * .62
    notch = height * .14
    parts = [d.link(name + ' pole', (x - hw - .06, y, z_top + .04), (x + hw + .06, y, z_top + .04), .022, 'iron',
                    parent)]
    for s in (-1, 1):
        parts.append(ball(name + ' pole finial', (x + s * (hw + .08), y, z_top + .04), .035, 'edge', parent))
    parts.append(prism(name + ' cloth', [(x - hw, z_top), (x + hw, z_top), (x + hw, split), (x - hw, split)],
                       y - t / 2, y + t / 2, 'team', parent))
    parts.append(prism(tail_name or name + ' tail',
                       [(x - hw, split + .002), (x + hw, split + .002), (x + hw, z_top - height),
                        (x, z_top - height + notch), (x - hw, z_top - height)],
                       y - t / 2, y + t / 2, 'team', parent))
    parts.append(d.box(name + ' hem', (x, y - t, z_top - .035), (width + .02, .012, .05), 'ceramic', parent, .003))
    return parts


def kiln_emblem(name, x, y, z, scale=1., parent=None):
    """Original Kiln Directorate emblem facing -Y: pointed kiln-mouth frame on a hearth
    bar with three amber flame tongues (tallest in the middle)."""
    s = scale
    parts = pointed_arch(name + ' kiln frame', x, y - .02 * s, y + .02 * s, z - .06 * s, .30 * s, .40 * s, .07 * s,
                         'iron', parent)
    for side in (-1, 1):
        parts.append(d.box(name + ' kiln jamb', (x + side * .265 * s, y, z - .16 * s), (.07 * s, .04 * s, .20 * s),
                           'iron', parent, .004))
    parts.append(d.box(name + ' hearth bar', (x, y, z - .29 * s), (.78 * s, .05 * s, .08 * s), 'iron', parent,
                       .004))
    for dx, h in ((-.11, .24), (0, .36), (.11, .24)):
        w = .055 * s
        fx, fz, fh = x + dx * s, z - .25 * s, h * s
        parts.append(prism(name + ' flame', [(fx - w, fz), (fx + w, fz), (fx + w * .55, fz + fh * .55),
                                             (fx, fz + fh), (fx - w * .55, fz + fh * .55)],
                           y - .03 * s, y - .01 * s, 'amber', parent))
    return parts


# --- weathering -----------------------------------------------------------------

GRIME = {'soot': (.030, .026, .022), 'streak': (.13, .045, .022)}


def grimed(mat, darken=.80, ground=(.40, 1.45), soot=.62, streak=.55):
    """Copy of a structural material: darker, soot rising from the ground line, and
    vertical rust streaks from a fixed world-space noise. Deterministic."""
    m = mat.copy()
    m.name = 'Grime ' + mat.name
    n, links = m.node_tree.nodes, m.node_tree.links
    p = n['Principled BSDF']
    base = p.inputs['Base Color']
    source = base.links[0].from_socket if base.links else None
    ramp = source.node if source else None
    if ramp is not None and ramp.type == 'VALTORGB':
        for e in ramp.color_ramp.elements:
            e.color = (*(c * darken for c in e.color[:3]), 1)
    else:
        base.default_value = (*(c * darken for c in base.default_value[:3]), 1)
    p.inputs['Roughness'].default_value = min(1., p.inputs['Roughness'].default_value + .08)
    geo = n.new('ShaderNodeNewGeometry')
    sep = n.new('ShaderNodeSeparateXYZ')
    links.new(geo.outputs['Position'], sep.inputs[0])
    band = n.new('ShaderNodeMapRange')
    band.clamp = True
    band.inputs['From Min'].default_value, band.inputs['From Max'].default_value = ground
    band.inputs['To Min'].default_value, band.inputs['To Max'].default_value = soot, 0
    links.new(sep.outputs['Z'], band.inputs['Value'])
    stretch = n.new('ShaderNodeVectorMath')
    stretch.operation = 'MULTIPLY'
    stretch.inputs[1].default_value = (9, 9, .9)
    links.new(geo.outputs['Position'], stretch.inputs[0])
    noise = n.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 2.4
    noise.inputs['Detail'].default_value = 2
    links.new(stretch.outputs[0], noise.inputs['Vector'])
    mask = n.new('ShaderNodeMapRange')
    mask.clamp = True
    mask.inputs['From Min'].default_value, mask.inputs['From Max'].default_value = .52, .66
    mask.inputs['To Min'].default_value, mask.inputs['To Max'].default_value = 0, streak
    links.new(noise.outputs['Fac'], mask.inputs['Value'])
    colour = source if source else None
    for factor, tint in ((mask, GRIME['streak']), (band, GRIME['soot'])):
        mix = n.new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        links.new(factor.outputs[0], mix.inputs['Factor'])
        if colour is None:
            mix.inputs['A'].default_value = base.default_value
        else:
            links.new(colour, mix.inputs['A'])
        mix.inputs['B'].default_value = (*tint, 1)
        colour = mix.outputs['Result']
    links.new(colour, base)
    m['fc_material'] = 'grime-' + mat.get('fc_material', 'unknown')
    return m


def weather(scene, roles=('ceramic', 'iron', 'edge', 'rust'), **kw):
    """Swap the structural roles on every mesh/curve in `scene` for grimed copies.
    The team mask, glass, lamps and soot are left alone. Returns the swap count."""
    copies, swaps = {}, 0
    for o in scene.objects:
        if o.type not in ('MESH', 'CURVE'):
            continue
        for i, mat in enumerate(o.data.materials):
            role = mat.get('fc_material') if mat else None
            if role not in roles:
                continue
            if mat not in copies:
                copies[mat] = grimed(mat, **kw)
            o.data.materials[i] = copies[mat]
            swaps += 1
    return swaps
