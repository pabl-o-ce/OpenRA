"""Sagger Troop Carrier (FC.SAGGER): saved-source static design exporter. Offline review art only.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- build [--source DRAFT]
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render \
      --mode samples|review|verify --output DIR [--source DRAFT]

Owner decisions 2026-12-24 (GitHub #25, step R): tracked armored transport for five infantry; a
tall slab-sided ceramic box (a sagger is the ceramic box that protects ware in a kiln) with iron
clamp bands, an oxide lid rim, a small twin-gun turret and a hinged rear ramp.
128 px frame at the vehicle world scale (ortho 4.9 = 26.1 px/BU), scale 0.5, offset 0,-7.

The accepted tools/flue_visuals.py is loaded unchanged and pointed at the Sagger through its module
globals (SOURCE, OUT, RECOIL_PARTS, RENDERERS, pose, jobs_for); its render(), receipts and
capture/restore are reused. build() and load_source() are local because the host's name its asset.
Anchors: 'ground', 'turret' and 'ramp' (hinge on the bottom edge, closed at rest, opens about
local X by fc_open_degrees). Track parts keep the running_gear() names the crawler animation tools use.
No runtime file, sequence or rule is written by this tool.
"""
from pathlib import Path
import argparse
import importlib.util
import json
import math
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
SOURCE = MOD / 'art/source/sagger/sagger.blend'
OUT = MOD / 'art/sagger'


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


f = _load('flue_visuals_saggerhost', HERE / 'flue_visuals.py')
d, b = f.d, f.b
ROOTS = ['ground', 'ramp', 'turret']
LENGTH, WIDTH = 2.60, 2.00
ELEVATION = math.radians(6)
TURRET = 1.25          # owner request at gate S (2026-12-24): 25% larger turret and guns
RAMP_OPEN = -125
RAMP_FACINGS = (4, 12, 20, 28)
RAMP = 'ramp'          # traverse value of a ramp-open job


def hull(ground):
    box, cyl, plate, link = d.box, d.cyl, d.plate, d.link
    d.running_gear(LENGTH, WIDTH)
    # Ownership sits on the lid only; the shared gear's track-shoulder enamel is dropped.
    for o in [o for o in f.SCENE.objects if o.get('fc_part') in ('shoulder surround', 'shoulder ownership enamel')]:
        bpy.data.objects.remove(o, do_unlink=True)
    plate('carrier chassis', 0, 0, 1.30, 2.60, .34, .84, 'iron', .97)
    # Short sloped cab, well below the troop box so the box owns the silhouette.
    plate('sloped driving cab', 0, -.98, 1.30, .74, .80, 1.20, 'ceramic', .76)
    box('cab vision recess', (0, -1.24, 1.06), (.76, .10, .11), 'black', bevel=.005)
    box('armored cab glazing', (0, -1.295, 1.055), (.56, .02, .05), 'edge', bevel=.003)
    plate('front heat apron', 0, -1.27, 1.12, .22, .42, .80, 'rust', .92)
    for z in (.54, .67):
        box('front shield seam', (0, -1.39, z), (.90, .04, .035), 'iron', bevel=.004)
    for side in (-1, 1):
        f.blinking_lamp(side*.52, -1.28, .90)
    # The sagger: slab-sided ceramic box, iron clamp bands, oxide lid rim, ceramic lid.
    box('sagger troop box', (0, .29, 1.22), (1.50, 1.78, .84), 'ceramic', bevel=.05)
    for y in (-.50, 1.04):
        box('sagger clamp band', (0, y, 1.31), (1.68, .13, 1.02), 'iron', bevel=.012)
        for side in (-1, 1):
            box('clamp band latch', (side*.85, y, 1.42), (.05, .18, .16), 'edge', bevel=.008)
    box('oxide lid rim', (0, .29, 1.68), (1.62, 1.90, .11), 'rust', bevel=.018)
    box('sagger lid', (0, .29, 1.75), (1.42, 1.70, .09), 'ceramic', bevel=.02)
    for side in (-1, 1):
        d.enamel('lid shoulder ' + ('left' if side < 0 else 'right'), (side*.50, .54, 1.805), .24, .66)
        for y in (.10, .48):
            box('side firing port', (side*.755, y, 1.36), (.025, .20, .09), 'black', bevel=.004)
        box('side stowage rail', (side*.775, .29, 1.02), (.05, .76, .06), 'edge', bevel=.006)
    d.badge((0, .72, 1.81), .62)
    # Rear: iron door frame, dark troop bay with an amber glow, hinged ramp over it.
    box('rear door frame', (0, 1.17, 1.13), (1.22, .10, .98), 'iron', bevel=.014)
    box('troop bay recess', (0, 1.222, 1.12), (.92, .012, .80), 'black', bevel=.002)
    box('troop bay glow', (0, 1.230, 1.45), (.62, .010, .06), 'amber', bevel=.002)
    for side in (-1, 1):
        box('troop bay bench', (side*.34, 1.230, .92), (.18, .010, .24), 'rust', bevel=.002)
        f.blinking_lamp(side*.67, 1.22, 1.50, facing_back=True)
    ramp = b.empty('Sagger rear ramp hinge', ground)
    ramp['fc_root'] = 'ramp'
    ramp['fc_open_degrees'] = RAMP_OPEN
    ramp.location = (0, 1.26, .68)
    box('rear ramp', (0, .03, .44), (1.00, .07, .88), 'iron', ramp, .012)
    box('ramp ceramic facing', (0, .073, .47), (.80, .03, .56), 'ceramic', ramp, .008)
    for z in (.30, .47, .64):
        box('ramp tread', (0, .095, z), (.70, .025, .045), 'edge', ramp, .004)
    box('ramp oxide trim', (0, .06, .85), (1.02, .06, .06), 'rust', ramp, .006)
    for x in (-.30, 0, .30):
        box('ramp inner cleat', (x, -.012, .44), (.05, .02, .74), 'edge', ramp, .003)
    for side in (-1, 1):
        cyl('ramp hinge knuckle', (side*.42, 0, 0), .06, .14, 'edge', ramp, (0, math.pi/2, 0))


def turret_parts(turret):
    """Twin-repeater cupola; TURRET scales the geometry so the anchor keeps an identity scale."""
    box, cyl, plate, link, k = d.box, d.cyl, d.plate, d.link, TURRET
    cyl('turret ring bearing', (0, 0, .03*k), .31*k, .06*k, 'black', parent=turret)
    plate('gun cupola', 0, .03*k, .52*k, .54*k, .05*k, .27*k, 'iron', .78, parent=turret)
    box('cupola oxide cap', (0, .07*k, .285*k), (.30*k, .28*k, .035*k), 'rust', turret, .008)
    direction = Vector((0, -math.cos(ELEVATION), math.sin(ELEVATION)))
    for side in (-1, 1):
        start = Vector((side*.10, -.18, .17))*k
        at = lambda t: tuple(start + direction*t*k)
        link('repeater jacket', at(0), at(.26), .068*k, 'iron', turret)
        link('repeater barrel', at(.10), at(.62), .042*k, 'edge', turret)
        link('repeater coil band', at(.32), at(.39), .066*k, 'cyan', turret)
        muzzle = b.empty('Sagger muzzle ' + ('left' if side < 0 else 'right'), turret)
        muzzle.location = at(.64)
        muzzle['fc_muzzle'] = 'left' if side < 0 else 'right'


def build():
    """Create a new owned scene; refuse to replace any saved source."""
    f.ready()
    if f.SOURCE.exists() or f.SCENE is not None:
        raise FileExistsError('Source/module already exists: use load_source() in a fresh module')
    previous = bpy.context.window.scene
    try:
        b.palette()
        for key, color, metallic, rough in [('ceramic', (.30, .29, .24), .15, .72),
                ('iron', (.065, .082, .09), .70, .60), ('rust', (.23, .045, .025), .25, .77),
                ('edge', (.23, .255, .26), .75, .46)]:
            b.MATS[key] = b.material('Expansion ' + key, color, metallic, rough, True)
        for role, mat in b.MATS.items():
            mat['fc_material'] = role
        s = f.SCENE = d.SCENE = b.studio('Sagger')
        s.name = 'FC Sagger'
        s.render.resolution_x = s.render.resolution_y = f.SIZE
        s.camera.data.ortho_scale = f.ORTHO
        for key, value in {'fc_asset': 'sagger', 'fc_review_only': True, 'fc_forward': '-Y', 'fc_scale': .5,
                           'fc_offset': [0, -7], 'fc_frame': f.SIZE, 'fc_version': 1}.items():
            s[key] = value
        s.cycles.seed = 95
        ground = d.ROOT = b.empty('Sagger ground anchor')
        ground['fc_root'] = 'ground'
        hull(ground)
        turret = b.empty('Sagger turret anchor', ground)
        turret['fc_root'] = 'turret'
        turret.location = (0, -.04, 1.79)
        turret_parts(turret)
        f.tag(turret)
        bpy.context.view_layer.update()
        f.capture()
        f.SOURCE.parent.mkdir(parents=True, exist_ok=True)
        bpy.data.libraries.write(str(f.SOURCE), {s}, fake_user=True, compress=True)
        return {'source': str(f.SOURCE), 'objects': len(s.objects), 'sha256': f.sha(f.SOURCE)}
    finally:
        bpy.context.window.scene = previous


def load_source():
    f.ready()
    if f.SCENE is not None:
        raise RuntimeError('Use a fresh module when loading saved sources')
    with bpy.data.libraries.load(str(f.SOURCE), link=False) as (src, dst):
        if len(src.scenes) != 1:
            raise ValueError('Expected one owned Sagger scene')
        dst.scenes = src.scenes
    s = f.SCENE = dst.scenes[0]
    if s.get('fc_asset') != 'sagger':
        raise ValueError('Wrong source asset')
    if sorted(o.get('fc_root') for o in s.objects if o.get('fc_root')) != ROOTS:
        raise ValueError('Missing unique ground/turret/ramp anchors')
    if sorted(o.get('fc_muzzle') for o in s.objects if o.get('fc_muzzle')) != ['left', 'right']:
        raise ValueError('Missing muzzle empties')
    f.capture()
    return {'scene': s.name, 'objects': len(s.objects)}


_host_pose, _host_jobs = f.pose, f.jobs_for


def pose(facing, traverse=0, presentation=False):
    """The host pose; traverse=RAMP keeps the turret aligned and lowers the ramp."""
    _host_pose(facing, 0 if traverse == RAMP else traverse, presentation)
    if traverse == RAMP:
        for o in f.SCENE.objects:
            if o.get('fc_root') == 'ramp':
                o.rotation_euler.x += math.radians(o['fc_open_degrees'])


def jobs_for(mode):
    jobs = _host_jobs(mode)
    if mode == 'review':
        jobs += [(n, RAMP, False, f'ramp/{n:02d}.png') for n in RAMP_FACINGS]
    return jobs


f.SOURCE, f.OUT = SOURCE, OUT
f.ROOTS, f.ELEVATION = ROOTS, ELEVATION
f.RECOIL_PARTS = ('repeater barrel', 'repeater coil band')
f.RENDERERS = f.RENDERERS + (Path(__file__),)
f.pose, f.jobs_for = pose, jobs_for


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--mode', choices=('samples', 'review', 'verify'), default='samples')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--source', type=Path, default=SOURCE,
                        help='draft source for look iteration (default: the reviewed source path)')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    f.SOURCE = args.source.resolve()
    if args.command == 'build':
        print(json.dumps(build()))
    else:
        load_source()
        print(json.dumps(f.render(args.mode, args.output)))
