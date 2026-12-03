"""Four original Directorate expansion candidates, authored/exported through Blender MCP.

build() creates new owned scenes and refuses to replace saved models. load_sources()
loads editable saved scenes without rebuilding or saving them. Outputs are offline
review assets; no live mod, sequence, gameplay rule or existing source is changed.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import traceback

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
SOURCE = MOD/'art/source/directorate-expansion'
OUT = MOD/'art/directorate-expansion'
NAMES = ('cinder', 'lance', 'refit', 'laboratory')
TITLES = {'cinder':'Cinder Assault Carrier', 'lance':'L-9 Lance Destroyer',
          'refit':'Refit Gantry', 'laboratory':'Induction Laboratory'}
spec = importlib.util.spec_from_file_location('directorate_expansion_studio', HERE/'refine_visuals.py')
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
ASSETS, STATE = {}, {}
SCENE = ROOT = None


def ready():
    if bpy.app.is_job_running('RENDER') or any(
            getattr(m, 'STATE', {}).get('running') or
            getattr(getattr(m, 'base', None), 'STATE', {}).get('running')
            for m in bpy.app.driver_namespace.values()):
        raise RuntimeError('Another Blender render/export batch is active')
    if bpy.context.mode != 'OBJECT':
        raise RuntimeError('Leave edit/sculpt mode before creating owned scenes')


def box(name, loc, size, mat='ceramic', parent=None, bevel=.025):
    o = b.box('Expansion '+name, loc, size, mat, parent or ROOT, bevel)
    o['fc_part'] = name
    return o


def cyl(name, loc, radius, depth, mat='edge', parent=None, rot=(0,0,0)):
    o = b.cyl('Expansion '+name, loc, radius, depth, mat, parent or ROOT, rot)
    o['fc_part'] = name
    return o


def plate(name, x, y, width, length, bottom, top, mat='ceramic', taper=.84, parent=None):
    cut = min(width,length)*.17
    points = [(-width/2+cut,-length/2),(width/2-cut,-length/2),
              (width/2,-length/2+cut),(width/2,length/2-cut),
              (width/2-cut,length/2),(-width/2+cut,length/2),
              (-width/2,length/2-cut),(-width/2,-length/2+cut)]
    vertices = [(x+px,y+py,bottom) for px,py in points]
    vertices += [(x+px*taper,y+py*taper,top) for px,py in points]
    faces = [tuple(reversed(range(8))),tuple(range(8,16))]
    faces += [(i,(i+1)%8,(i+1)%8+8,i+8) for i in range(8)]
    mesh = bpy.data.meshes.new('Expansion '+name)
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    o = bpy.data.objects.new('Expansion '+name,mesh)
    SCENE.collection.objects.link(o)
    b.finish(o,'Expansion '+name,mat,parent or ROOT)
    o['fc_part'] = name
    bevel = o.modifiers.new('Fabricated edge','BEVEL')
    bevel.width, bevel.segments = .018, 2
    o.modifiers.new('Plate normals','WEIGHTED_NORMAL')
    return o


def link(name, start, end, radius=.045, mat='edge', parent=None):
    start, end = Vector(start), Vector(end)
    o = cyl(name,(start+end)/2,radius,(end-start).length,mat,parent)
    o.rotation_euler = (end-start).to_track_quat('Z','Y').to_euler()
    return o


def hose(name, points, radius=.035, parent=None):
    curve = bpy.data.curves.new('Expansion '+name,'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth, curve.bevel_resolution = radius, 2
    line = curve.splines.new('POLY')
    line.points.add(len(points)-1)
    for point, xyz in zip(line.points,points):
        point.co = (*xyz,1)
    o = bpy.data.objects.new('Expansion '+name,curve)
    SCENE.collection.objects.link(o)
    b.finish(o,'Expansion '+name,'black',parent or ROOT)
    return o


def enamel(name, loc, width, depth, parent=None):
    x,y,z = loc
    box(name+' surround',(x,y,z),(width+.10,depth+.10,.055),'iron',parent,.012)
    return box(name+' ownership enamel',(x,y,z+.035),(width,depth,.018),'team',parent,.004)


def badge(loc, scale=1, front=False, parent=None):
    x,y,z = loc
    if front:
        box('Directorate badge',(x,y,z),(.60*scale,.05,.43*scale),'rust',parent,.008)
        for dx in (-.17,0,.17):
            box('three upright bars',(x+dx*scale,y-.031,z+.045*scale),(.075*scale,.018,.25*scale),'ceramic',parent,.002)
        box('badge crossbeam',(x,y-.031,z-.10*scale),(.46*scale,.018,.055*scale),'ceramic',parent,.002)
    else:
        box('Directorate badge',(x,y,z),(.60*scale,.43*scale,.04),'rust',parent,.008)
        for dx in (-.17,0,.17):
            box('three upright bars',(x+dx*scale,y+.045*scale,z+.027),(.075*scale,.25*scale,.018),'ceramic',parent,.002)
        box('badge crossbeam',(x,y-.10*scale,z+.027),(.46*scale,.055*scale,.018),'ceramic',parent,.002)


def lamp(x,y,z, parent=None):
    box('hooded work lamp',(x,y,z),(.22,.16,.14),'iron',parent,.018)
    box('amber lens',(x,y-.087,z),(.12,.018,.045),'amber',parent,.003)


def vents(x,y,z,width=.5, parent=None):
    box('recessed cooling bank',(x,y,z),(width+.12,.44,.10),'black',parent,.018)
    for j in range(4):
        box('cooling fin',(x,y-.15+j*.1,z+.057),(width,.035,.022),'edge',parent,.003)


def running_gear(length=2.6, width=2.25):
    """Separate editable belt plates and suspension; animation is a later stage."""
    for side in (-1,1):
        x = side*(width/2-.22)
        plate('track belt bed',x,0,.53,length,.12,.64,'black',.96)
        for y in (-length*.37,-length*.12,length*.12,length*.37):
            cyl('road wheel',(x+side*.25,y,.38),.27,.12,'iron',rot=(0,math.pi/2,0))
            cyl('wheel hub',(x+side*.32,y,.38),.10,.025,'edge',rot=(0,math.pi/2,0))
        for j in range(13):
            y = -length*.43+j*length*.86/12
            box('top track grouser',(x,y,.66),(.56,.11,.045),'edge',bevel=.008)
            box('bottom track grouser',(x,y,.105),(.56,.11,.045),'iron',bevel=.008)
        for end in (-1,1):
            box('end belt tread',(x,end*length*.48,.36),(.55,.065,.30),'edge',bevel=.012)
        plate('refractory shoulder',x,0,.70,length*.88,.68,.85)
        box('oxide side skirt',(x+side*.31,.10,.63),(.08,length*.64,.35),'rust')
        for y in (-length*.25,length*.25):
            box('skirt retaining strap',(x+side*.36,y,.65),(.045,.12,.40),'edge',bevel=.005)
        enamel('shoulder', (x,.36,.875), .38,.50)


def cinder():
    running_gear(2.55,2.50)
    plate('broad low chassis',0,0,2.05,2.65,.36,.78,'iron')
    plate('refractory wedge',0,-.30,1.85,1.75,.75,1.05)
    plate('front heat apron',0,-1.25,1.85,.40,.44,.75,'rust',.92)
    for side in (-1,1):
        for z in (.47,.61):
            box('front shield seam',(side*.49,-1.45,z),(.58,.045,.045),'iron',bevel=.004)
        lamp(side*.94,-1.02,.94)
    # Offset protected crew capsule leaves the pressure plumbing readable.
    plate('offset crew capsule',-.43,.04,.76,1.15,1.02,1.47)
    box('armored sight hood',(-.43,-.58,1.29),(.67,.18,.22),'iron')
    box('protected observation slit',(-.43,-.681,1.29),(.38,.018,.06),'black',bevel=.003)
    enamel('crew roof',(-.43,.08,1.49),.47,.40)
    cyl('crew hatch',(-.43,.42,1.48),.22,.07,'edge')
    badge((-.43,-.28,1.50),.54)
    # Twin transverse pressure vessels, not an exposed luminous fuel tank.
    for x in (.22,.64):
        cyl('pressure accumulator',(x,.66,1.12),.23,.87,'iron',rot=(math.pi/2,0,0))
        for y in (.34,.95):
            cyl('ceramic vessel collar',(x,y,1.12),.255,.09,'ceramic',rot=(math.pi/2,0,0))
        box('oxide vessel shield',(x,.66,1.34),(.34,.62,.10),'rust')
    box('rear pressure manifold',(.44,1.12,1.04),(.98,.22,.20),'edge')
    hose('feed hose',[(.65,.95,1.03),(.91,.91,.99),(.92,.20,.95),(.72,-.55,.97)],.055)
    vents(-.46,.95,1.04,.55)
    head = b.empty('Cinder pressure-projector pivot',ROOT)
    head['fc_root'] = 'projector'
    head.location = (.46,-.66,1.10)
    box('projector yoke',(0,.03,0),(.67,.50,.36),'iron',head)
    plate('projector ceramic hood',0,.01,.75,.62,.14,.28,parent=head)
    for x in (-.19,.19):
        cyl('projector jacket',(x,-.34,.025),.15,.40,'rust',head,(math.pi/2,0,0))
        cyl('projector muzzle rim',(x,-.56,.025),.16,.10,'edge',head,(math.pi/2,0,0))
        cyl('dark recessed nozzle',(x,-.617,.025),.10,.012,'black',head,(math.pi/2,0,0))
        box('nozzle separator',(x,-.628,.025),(.028,.014,.16),'iron',head,.003)
    box('rear towing beam',(0,1.35,.40),(1.45,.16,.14),'iron')
    for side in (-1,1):
        cyl('tow eye',(side*.53,1.40,.48),.085,.06,'edge',rot=(math.pi/2,0,0))


def lance():
    running_gear(2.85,2.15)
    plate('long low chassis',0,.03,1.72,2.95,.33,.72,'iron')
    plate('sloped glacis',0,-.72,1.66,1.25,.69,1.03)
    plate('fixed casemate',0,.24,1.52,1.75,.73,1.28)
    box('weapon longitudinal bed',(0,-.21,1.12),(.54,2.08,.28),'iron')
    # The barrel is fixed to the hull; this is a tank destroyer, not a K-6 turret.
    weapon = b.empty('Lance axial recoil assembly',ROOT)
    weapon['fc_root'] = 'recoil'
    weapon.location = (0,-.35,1.34)
    box('induction receiver',(0,.14,0),(.49,1.14,.36),'iron',weapon)
    plate('receiver ceramic spine',0,.10,.43,1.10,.15,.26,parent=weapon)
    cyl('forged axial barrel',(0,-.92,0),.105,1.40,'edge',weapon,(math.pi/2,0,0))
    for y in (-.40,-.63,-.86):
        cyl('induction collar',(0,y,0),.19,.14,'iron',weapon,(math.pi/2,0,0))
        cyl('restrained induction seam',(0,y-.075,0),.145,.026,'cyan',weapon,(math.pi/2,0,0))
    box('barrel upper guard',(0,-.73,.16),(.27,.91,.07),'ceramic',weapon,.012)
    cyl('muzzle brake',(0,-1.66,0),.17,.21,'iron',weapon,(math.pi/2,0,0))
    cyl('recessed bore',(0,-1.772,0),.095,.01,'black',weapon,(math.pi/2,0,0))
    for side in (-1,1):
        plate('casemate cheek',side*.53,-.01,.38,1.25,1.05,1.43)
        enamel('casemate identification',(side*.52,.27,1.45),.25,.49)
        box('rear heat shield',(side*.54,.94,1.11),(.34,.53,.20),'rust')
        vents(side*.50,1.15,1.20,.28)
        lamp(side*.69,-1.17,.95)
        link('front tow lug',(side*.48,-1.40,.44),(side*.48,-1.53,.50),.055)
    cyl('offset commander hatch',(-.51,.63,1.46),.22,.065,'edge')
    box('protected sight',(-.52,-.65,1.44),(.23,.35,.17),'iron')
    box('sight recess',(-.52,-.836,1.44),(.13,.018,.055),'black',bevel=.003)
    badge((.50,-.41,1.45),.44)
    box('rear counterweight',(0,1.31,.91),(.84,.30,.46),'rust')
    for x in (-.25,0,.25):
        box('counterweight rib',(x,1.48,.91),(.065,.06,.47),'iron',bevel=.009)


def foundation():
    plate('iron foundation',0,0,5.40,4.90,.04,.22,'iron',.98)
    plate('refractory foundation',0,0,5.13,4.65,.22,.36,'ceramic',.98)
    for x in (-2.35,2.35):
        for y in (-2.06,2.06):
            cyl('foundation anchor bolt',(x,y,.40),.11,.09,'edge')


def refit():
    foundation()
    # An open approach and exposed repair deck distinguish it from Armor Works.
    box('open service deck',(0,-.30,.40),(2.90,3.90,.13),'iron')
    for x in (-.81,.81):
        box('service rail',(x,-.27,.49),(.12,3.50,.10),'edge',bevel=.012)
    for y in (-1.7,-1.3,-.9,-.5,-.1,.3,.7,1.1):
        box('deck transverse groove',(0,y,.474),(2.35,.05,.02),'black',bevel=0)
    box('open-front approach plate',(0,-2.19,.34),(2.81,.40,.10),'edge')
    for side in (-1,1):
        x = side*1.97
        plate('gantry side service pod',x,.32,1.02,3.55,.36,1.24)
        box('pod oxide service panel',(x,-1.48,.85),(.69,.07,.55),'rust')
        box('pod front ownership',(x,-1.522,1.04),(.54,.022,.18),'team',bevel=.004)
        lamp(x,-1.58,1.30)
        for y in (-.75,.45,1.55):
            box('gantry pier base',(x,y,.72),(1.13,.47,.68),'iron')
            if y != .45:
                plate('gantry pier',x,y,.64,.58,.90,3.04)
                box('pier oxide inset',(x,y-.31,2.08),(.32,.08,1.15),'rust')
        box('longitudinal overhead rail',(x,.40,3.15),(.42,3.50,.30),'iron')
        box('overhead rail ceramic cap',(x,.40,3.35),(.49,3.58,.13))
        enamel('pod roof',(x,-.68,1.28),.54,.48)
        vents(x,1.22,1.28,.52)
    bridge = b.empty('Refit moving bridge',ROOT)
    bridge['fc_root'] = 'gantry_bridge'
    bridge.location = (0,.30,3.22)
    box('bridge iron beam',(0,0,0),(4.48,.48,.43),'iron',bridge)
    box('bridge refractory cap',(0,0,.28),(4.57,.56,.14),'ceramic',bridge)
    box('bridge front enamel',(0,-.254,.03),(1.26,.025,.22),'team',bridge,.004)
    for x in (-1.64,1.64):
        cyl('bridge pulley',(x,0,-.30),.20,.36,'edge',bridge,(math.pi/2,0,0))
    carriage = b.empty('Refit lifting carriage',bridge)
    carriage['fc_root'] = 'service_arm'
    carriage.location = (.52,0,-.45)
    box('lifting carriage',(0,0,0),(.75,.64,.30),'rust',carriage)
    link('hoist piston',(0,0,-.12),(0,0,-.77),.09,'edge',carriage)
    box('repair tool wrist',(0,0,-.84),(.43,.39,.25),'iron',carriage)
    for side in (-1,1):
        link('repair gripper',(side*.13,0,-.90),(side*.31,0,-1.20),.055,'edge',carriage)
        link('repair gripper tip',(side*.31,0,-1.20),(side*.14,0,-1.29),.05,'iron',carriage)
    hose('arm service cable',[(-.32,.12,.1),(-.40,.18,-.34),(-.30,.18,-.70),(-.13,.12,-.85)],.038,carriage)
    # Back wall stays low so the bay remains visibly open.
    box('rear instrument cabinet',(0,1.88,1.02),(2.34,.55,1.24),'iron')
    box('rear cabinet ceramic hood',(0,1.87,1.72),(2.50,.69,.18))
    for x in (-.81,-.27,.27,.81):
        box('service drawer',(x,1.575,.90),(.43,.07,.56),'rust')
        box('drawer pull',(x,1.525,1.02),(.23,.04,.06),'edge',bevel=.006)
    badge((0,1.56,1.48),.86,True)
    # Damage removes one outer pier cap, bends its cladding and exposes bracing.
    for o in SCENE.objects:
        if o.get('fc_part') == 'gantry pier' and o.location.x > 0 and o.location.y < 0:
            o['fc_damage_hide'] = True
        if o.get('fc_part') == 'pier oxide inset' and o.location.x > 0 and o.location.y < 0:
            o['fc_damage_tilt'] = [.10,.30,.04]
            o['fc_damage_scorch'] = True
    link('exposed pier brace',(1.97,-.75,1.18),(1.97,-.75,2.95),.10,'iron')
    fragment = box('fallen pier cladding',(1.52,-1.50,.55),(.57,.95,.18))
    fragment.rotation_euler = (.12,.15,-.28)
    fragment['fc_damage_only'] = True
    fragment.hide_render = True


def laboratory():
    foundation()
    plate('sealed laboratory lower block',0,.20,4.72,3.80,.36,1.10,'iron')
    plate('ceramic experimental deck',0,.20,4.55,3.72,1.02,1.28)
    plate('offset control vault',-1.38,.15,1.28,2.77,1.23,2.06)
    box('control optics hood',(-1.38,-1.35,1.76),(1.06,.20,.22),'iron')
    box('protected cyan instrument slit',(-1.38,-1.46,1.76),(.62,.018,.055),'cyan',bevel=.003)
    enamel('control vault roof',(-1.38,.10,2.08),.79,.78)
    badge((-1.38,-.71,2.09),.73)
    # Horizontal coil experiment, protected by three upright ceramic shield fins.
    axis_x = .60
    cyl('axial test chamber',(axis_x,.05,1.88),.43,2.30,'black',rot=(math.pi/2,0,0))
    for y in (-.86,-.43,0,.43,.86):
        cyl('induction iron ring',(axis_x,y,1.88),.60,.17,'iron',rot=(math.pi/2,0,0))
        cyl('oxide ring winding',(axis_x,y-.1,1.88),.54,.07,'rust',rot=(math.pi/2,0,0))
        if y in (-.86,0,.86):
            cyl('narrow cyan seam',(axis_x,y+.095,1.88),.46,.025,'cyan',rot=(math.pi/2,0,0))
    for x in (-.12,1.32):
        plate('coil support cradle',x,0,.30,2.75,1.26,1.82,'edge')
    for i,y in enumerate((-.55,.40,1.35)):
        plate('upright radiation shield',1.73,y,.42,.75,1.25,2.73+(i%2)*.38)
        box('shield iron back',(1.98,y,2.13),(.075,.56,1.52),'iron')
        box('oxide shield facing',(1.48,y,2.16),(.075,.42,.94),'rust')
    box('protected front terminal',(axis_x,-1.28,1.88),(1.34,.36,1.13),'iron')
    plate('front terminal ceramic lid',axis_x,-1.28,1.45,.56,2.40,2.56)
    box('front terminal ownership',(axis_x,-1.478,2.16),(.79,.025,.25),'team',bevel=.003)
    for x in (.22,.60,.98):
        box('terminal cooling slot',(x,-1.478,1.69),(.10,.025,.34),'black',bevel=.003)
    for side in (-1,1):
        lamp(side*1.93,-1.88,1.07)
        plate('front corner footing',side*1.94,-1.54,.62,.86,.36,.91)
        cyl('side ceramic insulator',(side*2.08,1.39,1.58),.22,.62,'ceramic')
        for z in (1.37,1.56,1.75):
            cyl('insulator flange',(side*2.08,1.39,z),.29,.07,'edge')
    box('rear power distribution',(0,1.79,1.47),(2.22,.39,.54),'iron')
    for x in (-.70,0,.70):
        vents(x,1.66,1.81,.38)
    hose('screened feed cable',[(-.80,1.54,1.36),(-.65,1.68,1.42),(.25,1.68,1.48),(.60,1.29,1.83)],.065)
    for o in SCENE.objects:
        if o.get('fc_part') == 'front terminal ceramic lid':
            o['fc_damage_hide'] = True
        if o.get('fc_part') == 'oxide shield facing' and o.location.y < 0:
            o['fc_damage_tilt'] = [.25,.12,-.13]
            o['fc_damage_scorch'] = True
    broken = box('displaced terminal plate',(.85,-1.75,.66),(.95,.48,.19))
    broken.rotation_euler = (.15,-.15,.21)
    broken['fc_damage_only'] = True
    broken.hide_render = True


def build():
    global SCENE, ROOT
    ready()
    if ASSETS or any((SOURCE/(name+'.blend')).exists() for name in NAMES):
        raise FileExistsError('Sources already exist; use load_sources() in a fresh module')
    previous = bpy.context.window.scene
    try:
        b.palette()
        for role,color,metal,rough in [('ceramic',(.30,.29,.24),.15,.72),
                ('iron',(.065,.082,.09),.70,.60),('rust',(.23,.045,.025),.25,.77),
                ('edge',(.23,.255,.26),.75,.46)]:
            b.MATS[role] = b.material('Expansion '+role,color,metal,rough,True)
        for role,mat in b.MATS.items():
            mat['fc_material'] = role
        SOURCE.mkdir(parents=True,exist_ok=True)
        for name,create in zip(NAMES,(cinder,lance,refit,laboratory)):
            building = name in ('refit','laboratory')
            SCENE = b.studio(TITLES[name],building=building)
            SCENE.name = 'FC Expansion '+TITLES[name]
            SCENE.cycles.seed = 91
            SCENE['fc_asset'] = name
            SCENE['fc_review_only'] = True
            SCENE['fc_building'] = building
            SCENE['fc_forward'] = '-Y'
            SCENE['fc_scale'] = .5
            SCENE['fc_offset'] = [0,-14 if building else -7]
            ROOT = b.empty(TITLES[name]+' ground anchor')
            ROOT['fc_root'] = 'ground'
            create()
            ASSETS[name] = SCENE
            bpy.data.libraries.write(str(SOURCE/(name+'.blend')),{SCENE},fake_user=True,compress=True)
    finally:
        bpy.context.window.scene = previous
    return {name:{'scene':s.name,'objects':len(s.objects),'source':str(SOURCE/(name+'.blend'))} for name,s in ASSETS.items()}


def load_sources(names=NAMES):
    ready()
    if ASSETS:
        raise RuntimeError('Use a fresh module when loading saved sources')
    for name in names:
        with bpy.data.libraries.load(str(SOURCE/(name+'.blend')),link=False) as (src,dst):
            matches = [n for n in src.scenes if n.startswith('FC Expansion ')]
            if len(matches) != 1:
                raise ValueError('Expected one expansion scene in '+name)
            dst.scenes = matches
        ASSETS[name] = dst.scenes[0]
    return {name:s.name for name,s in ASSETS.items()}


def start_render(output=None, verify=False):
    ready()
    if not ASSETS:
        raise RuntimeError('Build or load sources first')
    output = Path(output) if output else OUT
    output.mkdir(parents=True,exist_ok=True)
    if (output/'render-status.json').exists():
        raise FileExistsError('Choose a new output directory; retained review evidence is not overwritten')
    jobs = []
    for name,s in ASSETS.items():
        building = bool(s['fc_building'])
        facings = (0,) if building else ((0,8) if verify else tuple(range(0,32,4)))
        for damaged in ((False,True) if building else (False,)):
            jobs.extend((name,f,damaged,False) for f in facings)
        if not verify:
            jobs.append((name,28,False,True))
    previous = bpy.context.window.scene
    rest = {name:{o.name:(o.location.copy(),o.rotation_euler.copy(),o.scale.copy(),o.hide_render,
                         list(o.data.materials) if o.type in ('MESH','CURVE') else None) for o in s.objects}
            for name,s in ASSETS.items()}
    render_rest = {name:(s.render.resolution_x,s.render.resolution_y,s.render.filepath,s.camera.data.ortho_scale)
                   for name,s in ASSETS.items()}
    def restore(name):
        s = ASSETS[name]
        for o in s.objects:
            loc,rot,scale,hidden,mats = rest[name][o.name]
            o.location,o.rotation_euler,o.scale,o.hide_render = loc.copy(),rot.copy(),scale.copy(),hidden
            if mats is not None:
                o.data.materials.clear()
                for mat in mats:
                    o.data.materials.append(mat)
        s.render.resolution_x,s.render.resolution_y,s.render.filepath,s.camera.data.ortho_scale = render_rest[name]
    STATE.clear()
    STATE.update(running=True,done=0,total=len(jobs),error=None,outputs=[],
                 sources={name:hashlib.sha256((SOURCE/(name+'.blend')).read_bytes()).hexdigest() for name in ASSETS},
                 scripts={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),HERE/'refine_visuals.py')})
    def status():
        tmp = output/'render-status.tmp'
        tmp.write_text(json.dumps(STATE,indent=2)+'\n')
        tmp.replace(output/'render-status.json')
    def finish():
        for name in ASSETS:
            restore(name)
        bpy.context.window.scene = previous
    def tick():
        try:
            name,facing,damaged,hero = jobs.pop(0)
            restore(name)
            s = ASSETS[name]
            bpy.context.window.scene = s
            ground = next(o for o in s.objects if o.get('fc_root')=='ground')
            ground.rotation_euler.z = math.radians(facing*11.25)
            mats = {m.get('fc_material'):m for o in s.objects if o.type in ('MESH','CURVE') for m in o.data.materials if m}
            # Soot has no saved users in intact models; create it locally if needed.
            for role,args in [('soot',((.036,.031,.027),.1,.96,True)),('review',((.58,.055,.03),0,.68))]:
                if role not in mats:
                    mats[role] = b.material('Expansion '+role,*args)
                    mats[role]['fc_material'] = role
            for o in s.objects:
                if o.get('fc_damage_only'):
                    o.hide_render = not damaged
                if damaged and o.get('fc_damage_hide'):
                    o.hide_render = True
                if damaged and o.get('fc_damage_tilt'):
                    o.rotation_euler = tuple(a+d for a,d in zip(o.rotation_euler,o['fc_damage_tilt']))
                if o.type in ('MESH','CURVE'):
                    for i,mat in enumerate(o.data.materials):
                        if damaged and o.get('fc_damage_scorch'):
                            o.data.materials[i] = mats['soot']
                        elif hero and mat.get('fc_material')=='team':
                            o.data.materials[i] = mats['review']
            size = 640 if hero else 256 if s['fc_building'] else 128
            s.render.resolution_x = s.render.resolution_y = size
            path = output/name/('hero.png' if hero else ('damaged' if damaged else 'intact')+f'/{facing:02d}.png')
            path.parent.mkdir(parents=True,exist_ok=True)
            s.render.filepath = str(path)
            bpy.ops.render.render(write_still=True,scene=s.name)
            STATE['outputs'].append(str(path.relative_to(output)))
            STATE.update(done=STATE['done']+1,running=bool(jobs))
            if jobs:
                status()
                return .15
            finish()
            status()
        except Exception:
            STATE.update(running=False,error=traceback.format_exc())
            try:
                finish()
            finally:
                status()
        return None
    status()
    bpy.app.timers.register(tick,first_interval=.5)
    return dict(STATE)
