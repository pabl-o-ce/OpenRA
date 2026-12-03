"""Phase B additions to the v2 gothic parts (army_gothic_parts.py stays frozen after
the accepted Muster Hall v2 pilot, so its recorded hash remains valid).

- rotate_about(): re-orient a group of parts (e.g. a front-facing arcade turned to a
  side face, or an emblem laid flat on a pad) by composing each part's basis.
- arcade(): a run of small pointed arches on columns, facing -Y, centred on x=cx.
Original Kiln Directorate motifs only. Uses the bound directorate_expansion_visuals
module through army_gothic_parts (gp.bind(d) first).
"""
import math

from mathutils import Euler, Matrix, Vector

gp = None


def bind(parts):
    global gp
    gp = parts


def rotate_about(objects, pivot, rotation, offset=(0, 0, 0)):
    """Rotate parts about `pivot` by an XYZ Euler (radians), then move by `offset`."""
    pivot = Vector(pivot)
    matrix = Matrix.Translation(pivot + Vector(offset)) @ Euler(rotation).to_matrix().to_4x4() \
        @ Matrix.Translation(-pivot)
    for o in objects:
        o.matrix_basis = matrix @ o.matrix_basis
    return objects


def arcade(name, cx, y0, y1, z0, spring, span, count, column=.09, thickness=.07, mat='ceramic'):
    """`count` pointed arches across `span`, columns between them (end supports are the
    caller's piers). Springing at `spring`, columns from z0. Returns all parts."""
    d = gp.d
    pitch = span / count
    hw = pitch / 2 - column / 2
    radius = hw * 1.22
    parts = []
    for i in range(count):
        x = cx - span / 2 + pitch * (i + .5)
        parts += gp.pointed_arch(name + ' arch', x, y0, y1, spring, hw, radius, thickness, mat)
    for i in range(1, count):
        x = cx - span / 2 + pitch * i
        parts.append(d.box(name + ' column', (x, (y0 + y1) / 2, (z0 + spring) / 2),
                           (column, (y1 - y0) * .9, spring - z0), mat, None, .006))
        parts.append(d.box(name + ' capital', (x, (y0 + y1) / 2, spring),
                           (column * 1.5, (y1 - y0) * 1.1, .05), 'iron', None, .004))
    return parts
