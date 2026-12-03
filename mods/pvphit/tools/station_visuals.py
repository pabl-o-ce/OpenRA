"""Refine the saved income station into a separate, review-only Blender source.

prepare_source() copies and refines the existing facility scene once; it refuses
replacement. load_source() preserves later manual edits. No runtime files change.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import traceback
import bpy

TOOLS = Path(__file__).resolve().parent
MOD = TOOLS.parent
SOURCE = MOD / 'art/source/stations/pressure-meter.blend'
ORIGINAL = MOD / 'art/source/roster/facility.blend'
OUT = MOD / 'art/stations/pressure-meter'
spec = importlib.util.spec_from_file_location('station_review_helpers', TOOLS / 'emplacement_visuals.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
b = m.b
STATE = {}


def prepare_source():
    m.ready()
    if SOURCE.exists() or m.SCENE is not None:
        raise FileExistsError('Use load_source() in a fresh module; source already exists')
    previous = bpy.context.window.scene
    try:
        with bpy.data.libraries.load(str(ORIGINAL), link=False) as (src, dst):
            if 'Directorate - facility' not in src.scenes:
                raise ValueError('Saved facility scene missing')
            dst.scenes = ['Directorate - facility']
        s = m.SCENE = dst.scenes[0]
        s.name = 'FC Pressure Meter review'
        s['fc_asset'] = 'pressure-meter'
        s['fc_review_only'] = True
        s['fc_original_sha256'] = hashlib.sha256(ORIGINAL.read_bytes()).hexdigest()
        bpy.context.window.scene = s
        s.cycles.samples = 24
        s.cycles.seed = 91
        b.palette()
        for role, color, metal, rough in [
                ('ceramic', (.30,.29,.24), .15,.72),
                ('iron', (.065,.082,.09), .70,.60),
                ('rust', (.23,.045,.025), .25,.77),
                ('edge', (.23,.255,.26), .75,.46)]:
            b.MATS[role] = b.material('Pressure Meter '+role, color, metal, rough, True)
        for role, mat in b.MATS.items():
            mat['fc_material'] = role
        root = next(o for o in s.objects if o.type == 'EMPTY' and 'Ground anchor' in o.name)
        root['fc_root'] = 'ground'
        roots = {'Refractory ceramic':'ceramic','Structural iron':'iron',
                 'Graphite machinery':'black','Oxide insulation':'rust','Identification green':'team'}
        original_objects = list(s.objects)
        for o in original_objects:
            if o.type != 'MESH':
                continue
            for i, mat in enumerate(o.data.materials):
                role = next((role for prefix,role in roots.items() if mat.name.startswith(prefix)),None)
                if role is None:
                    raise ValueError('Unknown source material: '+mat.name)
                o.data.materials[i] = b.MATS[role]
            o['fc_original_part'] = True
            if o.name.startswith('Directorate insignia'):
                o.hide_render = True  # Retained editable underneath the new front badge.
            if o.name.startswith('Antenna'):
                o['fc_damage_scorch'] = True
            if o.name.startswith('Ownership panel'):
                o.scale.x = 1.22
                o.location.y = -.58
                o.location.z = 2.10
            if o.name.startswith('Service hatch'):
                o['fc_damage_scorch'] = True

        def box(name, loc, size, mat='ceramic', parent=root, bevel=.025):
            return b.box('Meter '+name,loc,size,mat,parent,bevel)

        def cyl(name, loc, radius, depth, mat='edge', parent=root, rot=(0,0,0)):
            return b.cyl('Meter '+name,loc,radius,depth,mat,parent,rot)

        # Keep the inherited plinth, housing, meter head and mast. Build protected
        # industrial fittings around that silhouette; do not regenerate the roster.
        for x in (-1.40,1.40):
            box('foundation anchor',(x,0,.38),(.42,2.65,.30),'iron')
            for y in (-1.18,1.18):
                cyl('footing bolt',(x,y,.56),.095,.08,'edge')
            box('ceramic corner buttress',(x,.17,.98),(.34,1.68,1.25))
            box('oxide side heat shield',(x*1.04,.16,1.53),(.12,1.18,.60),'rust')
            for y in (-.45,.78):
                box('shield clamp',(x*1.085,y,1.53),(.08,.13,.72),'edge')
            cyl('protected pressure riser',(x*.84,.70,1.29),.14,1.66,'edge')
            for z in (.62,1.0,1.78,2.02):
                cyl('riser flange',(x*.84,.70,z),.21,.09,'iron')
            box('riser cap guard',(x*.84,.70,2.18),(.49,.52,.22))
            box('front enamel surround',(x*.83,-.985,1.26),(.38,.16,.82),'iron')
            box('front ownership enamel',(x*.83,-1.077,1.26),(.23,.025,.65),'team')
            box('hooded amber lamp',(x*.79,-1.09,1.86),(.32,.21,.20),'iron')
            box('amber lens',(x*.79,-1.206,1.85),(.19,.025,.065),'amber')

        box('foundation front sill',(0,-1.38,.47),(2.05,.27,.20),'edge')
        box('meter deck',(0,.13,1.99),(2.5,2.12,.16))
        for x in (-.95,.95):
            box('deck seam',(x,.08,2.08),(.055,1.80,.025),'iron')
        cyl('meter iron lower collar',(0,.15,2.10),.68,.19,'iron')
        cyl('meter ceramic crown',(0,.15,2.48),.70,.18)
        cyl('meter upper cap',(0,.15,2.60),.56,.10,'edge')
        for x in (-.49,.49):
            box('meter face cheek',(x,-.33,2.33),(.16,.36,.46))
        box('instrument face',(0,-.447,2.31),(.82,.12,.41),'black')
        for x in (-.20,.20):
            cyl('dial rim',(x,-.527,2.32),.15,.055,'edge',rot=(math.pi/2,0,0))
            cyl('pale dial',(x,-.563,2.32),.118,.025,'ceramic',rot=(math.pi/2,0,0))
            needle=box('dial pointer',(x,-.582,2.34),(.025,.018,.14),'black',bevel=0)
            needle.rotation_euler.y = -.6 if x<0 else .5
        box('service hatch border',(0,-1.018,.91),(1.53,.13,1.12),'iron')
        box('service hatch shield',(0,-1.104,.91),(1.29,.07,.89),'rust')
        box('service hinge',(-.57,-1.16,.92),(.12,.09,.72),'edge')
        box('service latch',(.43,-1.16,.94),(.10,.10,.28),'edge')
        for x in (-.24,0,.24):
            box('three upright Directorate bars',(x,-1.165,1.13),(.12,.026,.30),'ceramic')
        box('rear instrument cabinet',(0,.99,1.08),(1.37,.33,.97),'iron')
        box('rear ownership enamel',(0,1.18,1.24),(.77,.03,.25),'team')
        for x in (-.47,-.23,0,.23,.47):
            box('rear cooling fin',(x,1.21,.85),(.07,.12,.40),'edge')
        cyl('mast foot',(0,.15,2.74),.19,.22,'iron')
        for z in (2.89,3.24):
            cyl('mast insulator',(0,.15,z),.115,.12,'ceramic')
        box('telemetry hood',(0,.15,3.64),(.31,.27,.18),'iron')
        box('amber telemetry lens',(0,-.001,3.64),(.13,.025,.055),'amber')
        rig_mast()

        # Restrained cosmetic cooling loop, independent of cash or capture ticks.
        fan=b.empty('Meter cooling rotor',root)
        fan.location=(.80,-.50,2.10)
        fan['fc_spin']=True
        cyl('cooling recess',(.80,-.50,2.085),.25,.04,'black')
        cyl('rotor hub',(0,0,.02),.065,.07,'edge',fan)
        for i in range(3):
            angle=i*math.tau/3
            blade=box('cooling blade',(.12*math.cos(angle),.12*math.sin(angle),.01),
                      (.23,.075,.025),'edge',fan,bevel=.01)
            blade.rotation_euler.z=angle

        # Asymmetric local damage exposes the pressure riser and preserves the mast.
        for o in s.objects:
            if o.name.startswith('FC2 Meter ceramic corner buttress') and o.location.x>0:
                o['fc_damage_hide']=True
            if o.name.startswith('FC2 Meter oxide side heat shield') and o.location.x>0:
                o['fc_damage_tilt']=[.13,.35,.08]
                o['fc_damage_scorch']=True
            if o.name.startswith('FC2 Meter riser cap guard') and o.location.x>0:
                o['fc_damage_hide']=True
        fragment=box('displaced ceramic fragment',(1.38,-.70,.65),(.46,.62,.18))
        fragment.rotation_euler=(.1,.24,.3)
        fragment['fc_damage_only']=True
        fragment.hide_render=True
        s['fc_damage_controls']='fc_damage_hide, fc_damage_tilt, fc_damage_scorch, fc_damage_only'
        m.capture()
        SOURCE.parent.mkdir(parents=True,exist_ok=True)
        bpy.data.libraries.write(str(SOURCE),{s},fake_user=True,compress=True)
        return {'source':str(SOURCE),'scene':s.name,'objects':len(s.objects)}
    finally:
        bpy.context.window.scene=previous


def rig_mast():
    """Keep mast fittings attached when the mast bends in the damage pose."""
    s=m.SCENE
    if any(o.get('fc_root')=='mast' for o in s.objects):
        raise ValueError('Mast rig already exists')
    root=next(o for o in s.objects if o.get('fc_root')=='ground')
    pivot=b.empty('Meter mast damage pivot',root)
    pivot.location=(0,.15,2.74)
    pivot['fc_root']='mast'
    pivot['fc_damage_tilt']=[.35,.20,0]
    for o in list(s.objects):
        if o.name.startswith(('Antenna','FC2 Meter mast insulator','FC2 Meter telemetry hood','FC2 Meter amber telemetry lens')):
            o.parent=pivot
            o.location-=pivot.location
            if 'fc_damage_tilt' in o:del o['fc_damage_tilt']


def load_source():
    m.ready()
    if m.SCENE is not None:
        raise RuntimeError('Use a fresh module to load a source')
    with bpy.data.libraries.load(str(SOURCE),link=False) as (src,dst):
        if len(src.scenes)!=1:raise ValueError('Expected one owned station scene')
        dst.scenes=src.scenes
    m.SCENE=dst.scenes[0]
    if m.SCENE.get('fc_asset')!='pressure-meter':raise ValueError('Wrong station source')
    m.capture()
    return {'scene':m.SCENE.name,'objects':len(m.SCENE.objects)}


def start_render(mode='samples',output=None):
    m.ready()
    if m.SCENE is None:raise RuntimeError('Load the source first')
    if mode not in ('samples','review','verify'):raise ValueError(mode)
    out=m.isolated_output(mode,output,OUT)
    jobs=[(damage,frame,False) for damage in (False,True)
          for frame in (range(4) if mode=='review' else (0,))]
    if mode=='review':jobs += [(damage,0,True) for damage in (False,True)]
    out.mkdir(parents=True,exist_ok=True)
    previous=bpy.context.window.scene
    s=m.SCENE
    settings=(s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage,
              s.render.filepath,s.camera.data.ortho_scale)
    m.capture()
    STATE.clear()
    STATE.update(running=True,done=0,total=len(jobs),mode=mode,error=None,outputs=[],
                 source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                 script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    def status():
        path=out/(mode+'-status.json');tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(STATE,indent=2)+'\n');tmp.replace(path)
    def restore():
        m.restore()
        (s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage,
         s.render.filepath,s.camera.data.ortho_scale)=settings
        bpy.context.window.scene=previous
    def tick():
        try:
            damaged,frame,hero=jobs.pop(0)
            bpy.context.window.scene=s
            m.pose(0,damaged,hero)
            for o in s.objects:
                if o.get('fc_spin'):o.rotation_euler.z+=frame*math.pi/6
                if o.get('fc_root')=='ground' and hero:o.rotation_euler.z=-math.pi/6
            size=768 if hero else 256
            s.render.resolution_x=s.render.resolution_y=size
            s.render.resolution_percentage=100
            s.camera.data.ortho_scale=6.6 if hero else 9.8
            path=out/('heroes' if hero else 'frames')/('damaged' if damaged else 'intact')/f'{frame:02d}.png'
            path.parent.mkdir(parents=True,exist_ok=True)
            s.render.filepath=str(path)
            bpy.ops.render.render(write_still=True,scene=s.name)
            STATE['outputs'].append(str(path.relative_to(out)))
            STATE.update(done=STATE['done']+1,running=bool(jobs))
            if jobs:status();return .15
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
