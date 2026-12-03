"""Saved-source Gatewatch animation adapter. Never overwrites the approved model.

Use prepare_source() once; load_source() thereafter. Render samples, then sprites.
The approved source and its review exporter remain unchanged.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import traceback
import bpy

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('gatewatch_design', HERE/'emplacement_visuals.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
MOD = HERE.parent
SOURCE = MOD/'art/source/emplacements/gatewatch-sentry-animated.blend'
OUT = MOD/'art/emplacements/gatewatch-runtime'
STATE = {}
LAYERS = {'idle': (1, 4), 'damaged-idle': (1, 4),
          'turret': (32, 1), 'damaged-turret': (32, 1),
          'recoil': (32, 4), 'damaged-recoil': (32, 4), 'make': (1, 5)}


def prepare_source():
    if SOURCE.exists():
        raise FileExistsError('Animated source already exists; load_source() preserves edits')
    m.load_source()
    previous = bpy.context.window.scene
    try:
        s = m.SCENE
        bpy.context.window.scene = s
        s.name = 'FC Gatewatch animated source'
        s['fc_review_only'] = False
        s['fc_animation_version'] = 1
        ground = next(o for o in s.objects if o.get('fc_root') == 'ground')
        turret = next(o for o in s.objects if o.get('fc_root') == 'turret')
        m.b.MATS = {mat.get('fc_material'): mat for o in s.objects if o.type == 'MESH'
                    for mat in o.data.materials if mat and mat.get('fc_material')}
        m.b.cyl('Gatewatch cooling well', (0,-1.15,.38), .30, .06, 'black', ground)
        m.b.cyl('Gatewatch cooling rim', (0,-1.15,.40), .33, .03, 'edge', ground)
        m.b.cyl('Gatewatch cooling recess', (0,-1.15,.42), .275, .02, 'black', ground)
        rotor = m.b.empty('Gatewatch cooling rotor', ground)
        rotor.location = (0,-1.15,.44)
        rotor['fc_spin'] = True
        for i in range(3):
            angle = i*math.tau/3
            blade = m.b.box('Gatewatch cooling blade',
                            (.13*math.cos(angle),.13*math.sin(angle),0),
                            (.25,.085,.025), 'edge', rotor, .008)
            blade.rotation_euler.z = angle
        m.b.cyl('Gatewatch cooling hub', (0,-1.15,.46), .065, .04, 'iron', ground)
        for o in s.objects:
            parent = o
            while parent and parent != turret:
                parent = parent.parent
            o['fc_part'] = 'turret' if parent == turret else 'base'
            if o.type != 'MESH':
                continue
            role = o.data.materials[0].get('fc_material') if o.data.materials else ''
            if o['fc_part'] == 'turret':
                stage = 4 if role in ('ceramic','team','amber') else 3
            else:
                stage = 0 if 'footing' in o.name else 1
                if any(v in o.name for v in ('turntable','bearing')):
                    stage = 2
                if any(v in o.name for v in ('light','enamel','cooling')):
                    stage = 4
            o['fc_stage'] = stage
            o['fc_recoil'] = any(v in o.name for v in
                                ('receiver','barrel','muzzle','jacket band'))
        m.capture()
        bpy.data.libraries.write(str(SOURCE), {s}, fake_user=True, compress=True)
        return {'source':str(SOURCE), 'objects':len(s.objects)}
    finally:
        bpy.context.window.scene = previous


def load_source():
    m.SOURCE = SOURCE
    return m.load_source()


def pose(layer, facing, step):
    m.pose(facing, layer.startswith('damaged-'))
    for o in m.SCENE.objects:
        if o.get('fc_spin'):
            o.rotation_euler.z += (0 if layer == 'make' else step)*math.pi/6
        if o.type != 'MESH':
            continue
        if layer in ('idle','damaged-idle') and o.get('fc_part') == 'turret':
            o.hide_render = True
        if layer in ('turret','damaged-turret','recoil','damaged-recoil'):
            if o.get('fc_part') != 'turret':
                o.hide_render = True
            if 'recoil' in layer and o.get('fc_recoil'):
                o.location.y += (0,.14,.07,0)[step]
        if layer == 'make' and o.get('fc_stage',0) > step:
            o.hide_render = True


def start_render(mode='samples', output=None):
    m.ready()
    if STATE.get('running') or m.SCENE is None:
        raise RuntimeError('Busy or no source loaded')
    if mode not in ('samples','sprites','verify'):
        raise ValueError(mode)
    output = m.isolated_output(mode,output,OUT,('verify','samples'))
    output.mkdir(parents=True,exist_ok=True)
    if mode == 'sprites':
        jobs = [(layer,f,step) for layer,(facings,length) in LAYERS.items()
                for f in range(facings) for step in range(length)]
    else:
        jobs = [(layer,0,step) for layer in ('idle','damaged-idle','make')
                for step in range(LAYERS[layer][1])]
        jobs += [(layer,f,step) for layer in ('turret','damaged-turret','recoil','damaged-recoil')
                 for f in (0,8,16,24) for step in range(LAYERS[layer][1])]
    s = m.SCENE
    previous = bpy.context.window.scene
    render_rest = (s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage,s.render.filepath)
    m.capture()
    STATE.clear()
    STATE.update(running=True,mode=mode,done=0,total=len(jobs),error=None,
                 source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                 scripts={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
                          (Path(__file__),HERE/'emplacement_visuals.py',HERE/'refine_visuals.py')})

    def status():
        p = output/(mode+'-status.json')
        t = p.with_suffix('.tmp');t.write_text(json.dumps(STATE,indent=2)+'\n');t.replace(p)

    def restore():
        m.restore()
        s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage,s.render.filepath = render_rest
        bpy.context.window.scene = previous

    def tick():
        try:
            layer,f,step = jobs.pop(0)
            bpy.context.window.scene = s
            pose(layer,f,step)
            s.render.resolution_x = s.render.resolution_y = 256
            s.render.resolution_percentage = 100
            path = output/'frames'/layer/f'{f*LAYERS[layer][1]+step:03d}.png'
            path.parent.mkdir(parents=True,exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True,scene=s.name)
            STATE.update(done=STATE['done']+1,running=bool(jobs))
            if jobs:
                status();return .1
            restore();status()
        except Exception:
            STATE.update(running=False,error=traceback.format_exc())
            try:restore()
            finally:status()
        return None

    try:
        status();bpy.app.timers.register(tick,first_interval=.5)
    except Exception:
        STATE.update(running=False,error=traceback.format_exc());restore();raise
    return dict(STATE)
