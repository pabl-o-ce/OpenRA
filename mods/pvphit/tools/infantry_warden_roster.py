"""Kiln Warden Phase B: Coil Breacher and Foundry Engineer on the accepted Warden rig and kit.

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- build [--source-dir DIR]
  ALSOFT_DRIVERS=null blender --background --factory-startup --python this_file -- render --output NEW_DIR [--verify]

Imports the accepted Phase A tool (tools/infantry_warden_visuals.py) unchanged and reuses its
shader library, studio, armature, under-suit and armour kit; only per-unit joints, weapon and
back rigs are new. build writes breacher.blend and engineer.blend next to the accepted
trooper.blend (refuses to replace saved sources). render renders all three Wardens with the
Phase A renderer, so the Trooper frames can be checked against the accepted Phase A frames.
Art direction: docs/infantry-art-direction.md. Offline review art only.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('warden_kit', HERE/'infantry_warden_visuals.py')
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
NEW = ('breacher', 'engineer')
TITLES = {'breacher': 'Coil Breacher', 'engineer': 'Foundry Engineer'}
BASE_JOINTS, BASE_GUN, BASE_BONES = dict(w.JOINTS), w.GUN, list(w.BONES)


def use_rig(joints, gun):
    """Per-unit pose of the shared skeleton: same bone names, different rest arms and weapon socket."""
    w.JOINTS = {**BASE_JOINTS, **joints}
    w.GUN = gun
    w.BONES = [('weapon', gun[0], gun[1], 'torso') if b[0] == 'weapon' else b for b in BASE_BONES]


def pauldron(side, scale=1., z=1.61, x=.41, team=True):
    """The accepted forged pauldron (cap, iron rim, two lames, rivets) at any scale."""
    key = 'l' if side < 0 else 'r'
    x, tilt = side*x, (0, side*.45, 0)
    w.shell(f'pauldron cap {key}', (x, 0, z), (.215*scale, .23*scale, .12*scale), (0, 2*math.pi), (0, math.pi/2),
            .045, 'team' if team else 'ceramic', 'torso', rot=tilt, seg=(10, 3), levels=0)
    w.shell(f'pauldron rim {key}', (x, 0, z), (.232*scale, .247*scale, .035), (0, 2*math.pi), (-.15, .2), .03,
            'iron', 'torso', rot=tilt, seg=(10, 1), levels=0)
    for i in range(2):
        w.shell(f'pauldron lame {key}{i}', (x+side*.03*(i+1), 0, z-.08*(i+1)*scale),
                ((.225+.01*i)*scale, (.24+.01*i)*scale, .06*scale), (0, 2*math.pi), (-.35, .45), .03, 'ceramic',
                'torso', rot=tilt, seg=(10, 2), levels=0)
    for k in range(6):
        a = -1.3+k*.52
        w.ball('pauldron rivet', (x+side*.03+math.sin(a)*.16*scale, -math.cos(a)*.19*scale, z+.03), .017, 'iron',
               'torso')


# ------------------------------------------------------------------ Coil Breacher
BREACHER_GUN = ((.36, .52, 1.90), (.36, -.88, 1.90))


def breacher():
    use_rig({'shoulder_r': (.34, 0, 1.56), 'elbow_r': (.47, -.06, 1.34), 'wrist_r': (.37, -.28, 1.70),
             'shoulder_l': (-.34, 0, 1.56), 'elbow_l': (-.26, -.36, 1.36), 'wrist_l': (.22, -.62, 1.72),
             'knee_l': (-.23, -.08, .56), 'ankle_l': (-.27, -.02, .14), 'toe_l': (-.28, -.20, .07)}, BREACHER_GUN)
    w.armature(w.ROOT)
    w.undersuit()
    w.helmet()
    w.torso_armor()
    pauldron(-1, 1.18)            # extra-heavy bracing pauldron on the off side
    pauldron(1, .9, team=False)   # the launcher rides on the right; its housing carries the team colour
    w.limbs_armor()
    x, z = BREACHER_GUN[0][0], BREACHER_GUN[0][2]
    y0, y1 = BREACHER_GUN[0][1], BREACHER_GUN[1][1]
    # Induction lance-launcher: iron tube, cyan coil bands between iron rings, finned heat sink at the rear,
    # ceramic housing with a team stripe, flared muzzle, sight with a cyan lens, front grip.
    w.tube('launcher tube', (x, y0, z), (x, y1+.10, z), .095, 'iron', 'weapon', verts=16)
    w.tube('launcher muzzle', (x, y1+.10, z), (x, y1, z), .10, 'iron', 'weapon', verts=16, r1=.135)
    w.tube('launcher rear vent', (x, y0, z), (x, y0+.08, z), .115, 'ceramic-dark', 'weapon', verts=16, r1=.08)
    for k in range(5):
        y = -.70+k*.10
        w.tube('coil ring', (x, y, z), (x, y+.04, z), .13, 'iron', 'weapon', verts=20)
        w.tube('coil glow', (x, y+.04, z), (x, y+.10, z), .108, 'cyan', 'weapon', verts=20)
    for k in range(4):
        y = .26+k*.06
        w.tube('heat sink fin', (x, y, z), (x, y+.022, z), .155, 'ceramic-dark', 'weapon', verts=12)
    w.rounded('launcher housing', (x, .02, z+.02), (.25, .42, .22), 'ceramic', 'weapon', bevel=.04)
    w.rounded('launcher stripe', (x, .02, z+.135), (.12, .40, .03), 'team', 'weapon', bevel=.01)
    for side in (-1, 1):
        w.rounded('housing flank', (x+side*.13, .02, z), (.03, .30, .10), 'team', 'weapon', bevel=.01)
    w.rounded('launcher sight', (x-.15, -.28, z+.08), (.07, .14, .08), 'iron', 'weapon', bevel=.015)
    w.rounded('sight lens', (x-.15, -.355, z+.08), (.05, .01, .05), 'cyan', 'weapon', bevel=.005)
    w.tube('front grip', (x, -.30, z-.08), (x, -.30, z-.20), .03, 'iron', 'weapon', verts=10)
    w.tube('rear grip', (x, -.08, z-.10), (x, -.08, z-.24), .03, 'iron', 'weapon', verts=10)
    w.rounded('shoulder cradle', (x, .06, 1.74), (.22, .26, .06), 'iron', 'torso', bevel=.02)
    # Big cell pack: kiln cell, two cyan induction cells, the chimney stack on the left, a feed cable.
    w.rounded('cell pack', (0, .33, 1.36), (.46, .22, .48), 'iron', 'back', bevel=.05)
    w.rounded('cell pack door', (.06, .445, 1.30), (.24, .02, .22), 'ceramic-dark', 'back', bevel=.012)
    for side in (-1, 1):
        w.tube('induction cell', (side*.11+.06, .47, 1.18), (side*.11+.06, .47, 1.48), .045, 'cyan', 'back', verts=12)
    xs = -.17
    w.tube('flue', (xs, .33, 1.56), (xs, .33, 1.96), .07, 'iron', 'back')
    for k in range(3):
        w.tube('cooling fin', (xs, .33, 1.66+k*.075), (xs, .33, 1.68+k*.075), .105, 'ceramic-dark', 'back', verts=20)
    w.tube('flue cap', (xs, .33, 1.96), (xs, .33, 2.05), .075, 'iron', 'back', r1=.115)
    w.tube('ember glow', (xs, .33, 2.045), (xs, .33, 2.055), .068, 'amber', 'back', verts=16)
    w.tube('feed cable', (.20, .42, 1.55), (x, .42, z-.06), .028, 'iron', 'back', verts=10)


# ------------------------------------------------------------------ Foundry Engineer
ENGINEER_GUN = ((.22, -.22, 1.12), (.22, -.64, 1.02))   # kiln-torch, held forward and low


def engineer():
    use_rig({'shoulder_r': (.33, 0, 1.56), 'elbow_r': (.40, -.06, 1.28), 'wrist_r': (.22, -.30, 1.12),
             'shoulder_l': (-.33, 0, 1.56), 'elbow_l': (-.42, .0, 1.30), 'wrist_l': (-.40, -.10, 1.04)},
            ENGINEER_GUN)
    w.armature(w.ROOT)
    w.undersuit()
    w.helmet()
    c = Vector(w.JOINTS['head'])
    # Heat-cloth work hood under the helmet: drapes the sides, nape and shoulders.
    w.shell('work hood', c+Vector((0, .03, -.05)), (.24, .25, .24), (1.0, 2*math.pi-1.0), (-.75, .45), .025,
            'cloth', 'head', seg=(14, 5))
    w.torso_armor()
    pauldron(-1, .72, x=.37)      # lighter plate harness
    pauldron(1, .72, x=.37)
    w.limbs_armor()
    # Kiln-torch (right hand): iron body, ceramic nozzle, amber tip, fuel hose to the back.
    a, b = Vector(ENGINEER_GUN[0]), Vector(ENGINEER_GUN[1])
    w.tube('torch body', a, a+(b-a)*.7, .045, 'iron', 'weapon', verts=12)
    w.tube('torch nozzle', a+(b-a)*.7, b, .035, 'ceramic-dark', 'weapon', verts=12, r1=.022)
    w.ball('torch flame', b+(b-a).normalized()*.02, .03, 'amber', 'weapon')
    w.tube('torch guard', a+(b-a)*.45, a+(b-a)*.5, .07, 'ceramic', 'weapon', verts=12)
    w.tube('fuel hose', a+Vector((0, .05, 0)), (.22, .40, 1.20), .022, 'iron', 'back', verts=8)
    # Heavy wrench (left hand), hanging at the side.
    wr = Vector(w.JOINTS['wrist_l'])
    w.tube('wrench handle', wr, wr+Vector((-.02, -.03, -.40)), .028, 'iron', 'elbow_l', verts=10)
    w.tube('wrench grip', wr+Vector((0, 0, -.02)), wr+Vector((-.005, -.008, -.12)), .036, 'ceramic', 'elbow_l', verts=10)
    w.rounded('wrench jaw', wr+Vector((-.02, -.04, -.45)), (.17, .07, .10), 'iron', 'elbow_l', bevel=.02)
    # Chimney-crane tool rig: kiln cell, chimney stack (left), crane mast (right) with a jib swung
    # forward over the right shoulder, a hanging crucible lamp, and a team-colour counterweight.
    w.rounded('tool cell', (0, .31, 1.34), (.40, .19, .42), 'iron', 'back', bevel=.05)
    w.rounded('tool cell door', (-.04, .41, 1.30), (.18, .02, .20), 'ceramic-dark', 'back', bevel=.012)
    xs = -.14
    w.tube('flue', (xs, .33, 1.52), (xs, .33, 1.92), .065, 'iron', 'back')
    for k in range(3):
        w.tube('cooling fin', (xs, .33, 1.62+k*.075), (xs, .33, 1.64+k*.075), .10, 'ceramic-dark', 'back', verts=20)
    w.tube('flue cap', (xs, .33, 1.92), (xs, .33, 2.01), .07, 'iron', 'back', r1=.105)
    w.tube('ember glow', (xs, .33, 2.005), (xs, .33, 2.015), .063, 'amber', 'back', verts=16)
    mx, my = .22, .40
    top = Vector((mx, my, 2.32))
    tip = Vector((.62, -.30, 2.22))
    w.tube('crane mast', (mx, my, 1.40), top, .06, 'iron', 'back', verts=10)
    w.rounded('mast collar', (mx, my, 1.80), (.12, .12, .06), 'ceramic', 'back', bevel=.015)
    w.ball('crane pivot', top, .065, 'ceramic-dark', 'back')
    w.tube('crane jib', top, tip, .055, 'iron', 'back', verts=10)
    w.tube('jib brace', (mx, my, 2.05), top+(tip-top)*.45, .03, 'iron', 'back', verts=8)
    w.rounded('counterweight', top+Vector((-.03, .13, -.02)), (.16, .14, .13), 'team', 'back', bevel=.02)
    w.rounded('jib stripe', top+(tip-top)*.5+Vector((0, 0, .045)), (.05, .05, .02), 'team', 'back', bevel=.005)
    w.ball('jib pulley', tip, .06, 'ceramic-dark', 'back')
    w.tube('crucible chain', tip, tip+Vector((0, 0, -.22)), .018, 'iron', 'back', verts=6)
    w.tube('crucible', tip+Vector((0, 0, -.38)), tip+Vector((0, 0, -.22)), .085, 'iron', 'back', verts=16, r1=.125)
    w.tube('crucible glow', tip+Vector((0, 0, -.235)), tip+Vector((0, 0, -.225)), .115, 'amber', 'back', verts=16)


# ------------------------------------------------------------------ build / render
def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(names=NEW):
    w.d.ready()
    if any((w.SOURCE_DIR/(n+'.blend')).exists() for n in names):
        raise FileExistsError('Sources already exist; render loads them instead')
    w.SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    previous = bpy.context.window.scene
    out = {}
    try:
        for name in names:
            s = w.studio(TITLES[name])
            w.library()
            s['fc_asset'] = name
            s['fc_review_only'] = True
            s['fc_style'] = 'Kiln Warden'
            s['fc_scale'] = .5
            s['fc_frame'] = w.FRAME
            w.ROOT = bpy.data.objects.new('Warden ground anchor', None)
            s.collection.objects.link(w.ROOT)
            w.ROOT['fc_root'] = 'ground'
            {'breacher': breacher, 'engineer': engineer}[name]()
            path = w.SOURCE_DIR/(name+'.blend')
            bpy.data.libraries.write(str(path), {s}, fake_user=True, compress=True)
            out[name] = {'scene': s.name, 'objects': len(s.objects), 'sha256': sha(path)}
    finally:
        use_rig({}, BASE_GUN)
        bpy.context.window.scene = previous
    return out


_phase_a_probe = w.probe_pose


def probe_pose(s, kind):
    """The Phase A probes, except the Breacher falls on its left side: on the right side the shoulder
    launcher would sit under the body, below the ground (a real death drops or tips the launcher)."""
    _phase_a_probe(s, kind)
    if kind == 'lying' and s.get('fc_asset') == 'breacher':
        rig = next(o for o in s.objects if o.type == 'ARMATURE')
        rig.rotation_euler = (0, -math.pi/2, 0)
        rig.location = (1.12, .25, .22)


def render(output, verify=False):
    """Phase A renderer over all three Wardens; this script's hash is added to the receipt."""
    w.probe_pose = probe_pose
    w.NAMES = ('trooper',)+NEW
    result = w.render(output, verify)
    status = Path(output).resolve()/'render-status.json'
    receipt = json.loads(status.read_text())
    receipt['scripts'][Path(__file__).name] = sha(__file__)
    status.write_text(json.dumps(receipt, indent=2)+'\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('build', 'render'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--source-dir', type=Path, default=w.SOURCE_DIR,
                        help='draft source directory (must also hold a copy of the accepted trooper.blend to render)')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    w.SOURCE_DIR = args.source_dir.resolve()
    if args.command == 'build':
        print(json.dumps(build()))
    else:
        if args.output is None:
            parser.error('render needs --output NEW_DIR')
        print(json.dumps(render(args.output, args.verify)))
