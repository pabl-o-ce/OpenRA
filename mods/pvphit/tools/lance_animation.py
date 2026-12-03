"""Offline L-9 Lance animation. Prepare a NEW saved source in one step, then render it.

Blender CLI: --background --factory-startup --python this_file -- prepare [--source NEW.blend]
             --background --factory-startup --python this_file -- render --output NEW_DIR
MCP: import into a fresh retained module; load_source(); start_render(NEW_DIR).
Movement and firing are presentation only; no weapon timing or balance is defined.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import math
import random
import sys
import traceback

import bpy
from mathutils import Matrix

HERE=Path(__file__).resolve().parent
MOD=HERE.parent
STATIC=MOD/'art/source/directorate-expansion/lance.blend'
SOURCE=MOD/'art/source/directorate-expansion/lance-animated.blend'
OUT=MOD/'art/directorate-expansion-animation/lance'
FACINGS=tuple(range(0,32,4))
LAYERS={'rest':(0,), 'move':tuple(range(1,9)), 'charge':tuple(range(11,19)),
        'fire-mechanics':tuple(range(21,33)), 'fire':tuple(range(21,33))}
STATE={}
SCENE=None
LOADED=SOURCE


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ready():
    if bpy.app.is_job_running('RENDER') or any(getattr(m,'STATE',{}).get('running')
            for m in bpy.app.driver_namespace.values()):
        raise RuntimeError('Another render batch is active')
    if bpy.context.mode!='OBJECT': raise RuntimeError('Leave edit/sculpt mode first')


def append_source(path):
    global SCENE
    ready()
    if SCENE is not None: raise RuntimeError('Load in a fresh module')
    with bpy.data.libraries.load(str(path),link=False) as (src,dst):
        if len(src.scenes)!=1: raise ValueError('Expected exactly one owned scene')
        dst.scenes=src.scenes
    SCENE=dst.scenes[0]
    if SCENE.get('fc_asset')!='lance': raise ValueError('Wrong source asset')
    return SCENE


def load_source(path=SOURCE):
    global LOADED
    s=append_source(path)
    if s.get('fc_animation_version')!=1: raise ValueError('Not an animated Lance source')
    LOADED=Path(path)
    return {'scene':s.name,'objects':len(s.objects),'source':str(LOADED)}


def curves(o):
    if not o.animation_data or not o.animation_data.action: return
    for layer in o.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags: yield from bag.fcurves


def keys(o,frame,location=None,rotation=None,scale=None):
    for prop,value in [('location',location),('rotation_euler',rotation),('scale',scale)]:
        if value is not None:
            setattr(o,prop,value);o.keyframe_insert(data_path=prop,frame=frame,
                group=o.get('fc_control',o.name))


def add_charge_rings(s,b,weapon,seams):
    if any(o.get('fc_effect_group')=='charge' for o in s.objects):
        raise ValueError('Charge rings already exist')
    strength_curve=(0,.08,.20,.36,.55,.76,.95,1.10)
    rings=[]
    for i,seam in enumerate(seams):
        ring=b.cyl('Lance raised cyan induction pulse',(0,seam.location.y,0),.23,.025,
                   'cyan',weapon,(math.pi/2,0,0))
        ring['fc_part']='animated induction pulse';ring['fc_effect_group']='charge'
        mat=b.MATS['cyan'].copy();mat.name=f'Lance protected pulse {i+1}'
        ring.data.materials.clear();ring.data.materials.append(mat)
        shader=mat.node_tree.nodes.get('Principled BSDF');strength=shader.inputs['Emission Strength']
        base=max(float(strength.default_value),.4)
        for frame in (0,1,9,10,19,20,32,41,48):
            strength.default_value=base;strength.keyframe_insert('default_value',frame=frame)
        for k,value in enumerate(strength_curve):
            strength.default_value=base+value;strength.keyframe_insert('default_value',frame=11+k)
        for k,value in enumerate((1.10,.78,.20,0,0,0,0,0,0,0,0,0)):
            strength.default_value=base+value;strength.keyframe_insert('default_value',frame=21+k)
        rings.append(ring)
    return rings


def prepare_source(destination=SOURCE):
    """Build the complete animated source from the static design in one step."""
    destination=Path(destination)
    if destination.exists(): raise FileExistsError('Animated source exists; use load_source()')
    previous=bpy.context.window.scene
    spec=importlib.util.spec_from_file_location('lance_studio',HERE/'refine_visuals.py')
    b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
    s=append_source(STATIC)
    try:
        bpy.context.window.scene=s
        s.name='FC L-9 Lance animated offline source'
        b.MATS={m.get('fc_material'):m for o in s.objects for m in getattr(o.data,'materials',[])
                if m and m.get('fc_material')}
        ground=next(o for o in s.objects if o.get('fc_root')=='ground')
        weapon=next(o for o in s.objects if o.get('fc_root')=='recoil')
        original=list(s.objects)
        for o in original: o['fc_original_asset']=True

        def control(name,parent,loc=(0,0,0)):
            o=b.empty('Lance '+name,parent);o.location=loc
            o.empty_display_type='PLAIN_AXES';o.empty_display_size=.16
            o['fc_control']=name
            return o

        chassis=control('Suspension',ground)
        gear={'track belt bed','road wheel','wheel hub','top track grouser','bottom track grouser','end belt tread'}
        for o in original:
            if o.parent==ground and o.get('fc_part') not in gear and o!=weapon:
                o.parent=chassis

        # Replace static end blocks with one uniform 28-shoe loop on each side.
        for o in original:
            if o.get('fc_part')=='end belt tread':
                o.hide_render=o.hide_viewport=True;o['fc_hidden_static_detail']=True
        radius,half=.2775,1.225
        perimeter=4*half+math.tau*radius
        pitch=perimeter/28
        def belt(distance,x):
            d=distance%perimeter
            if d<2*half:
                y,z,angle=-half+d,.66,0
            elif d<2*half+math.pi*radius:
                a=(d-2*half)/radius;y,z,angle=half+radius*math.sin(a),.3825+radius*math.cos(a),-a
            elif d<4*half+math.pi*radius:
                y,z,angle=half-(d-2*half-math.pi*radius),.105,-math.pi
            else:
                a=(d-4*half-math.pi*radius)/radius;y,z,angle=-half-radius*math.sin(a),.3825-radius*math.cos(a),-math.pi-a
            return (x,y,z),(angle,0,0)

        for side in (-1,1):
            x=side*.855
            shoes=[o for o in original if o.get('fc_part') in ('top track grouser','bottom track grouser')
                   and o.location.x*side>0]
            for _ in range(2):
                shoes.append(b.box('Lance circulating track shoe',(x,0,.66),(.56,.11,.045),'edge',ground,.008))
            for j,o in enumerate(shoes):
                o['fc_control']='Circulating track';o['fc_belt_side']=side;o['fc_belt_index']=j
                o.data.materials.clear();o.data.materials.append(b.MATS['edge'])
                for k in range(33):
                    loc,rot=belt(j*pitch-pitch*k/32,x);keys(o,1+k/4,location=loc,rotation=rot)
                loc,rot=belt(j*pitch,x)
                for frame in (0,10,11,19,20,21,32): keys(o,frame,location=loc,rotation=rot)
        for o in original:
            if o.get('fc_part') in ('road wheel','wheel hub'):
                o['fc_control']='Road wheel rotation';rest=o.rotation_euler.copy()
                for frame,phase in [(0,0),(1,0),(9,1),(10,0),(11,0),(19,0),(20,0),(21,0),(32,0)]:
                    rot=(rest.to_matrix()@Matrix.Rotation(-phase*math.tau/20,3,'Z')).to_euler()
                    keys(o,frame,rotation=rot)
        for k in range(9):
            phase=math.tau*k/8
            keys(chassis,1+k,location=(0,0,.010*math.sin(phase)),
                 rotation=(.006*math.sin(phase),.003*math.sin(2*phase),0))
        for frame in (0,10,11,19,20,21,32): keys(chassis,frame,location=(0,0,0),rotation=(0,0,0))

        # Animate only the three guarded cyan induction seams; preserve the source materials.
        seams=[o for o in original if o.get('fc_part')=='restrained induction seam']
        if len(seams)!=3: raise ValueError('Expected three protected induction seams')
        seam_materials=[]
        for i,o in enumerate(seams):
            mat=o.data.materials[0].copy();mat.name=f'Lance animated induction seam {i+1}'
            mat['fc_material']='cyan'
            o.data.materials.clear();o.data.materials.append(mat)
            shader=mat.node_tree.nodes.get('Principled BSDF')
            strength=shader.inputs['Emission Strength']
            base=float(strength.default_value)
            sequence=(base,base+.08,base+.18,base+.30,base+.42,base+.56,base+.67,base+.76)
            for frame in (0,1,9,10,19,20,32):
                strength.default_value=base;strength.keyframe_insert('default_value',frame=frame)
            for k,v in enumerate(sequence):
                strength.default_value=v;strength.keyframe_insert('default_value',frame=11+k)
            # Firing draws the charge back in with the shot.
            for k,v in enumerate((base+.76,base+.45,base+.10,base,base,base,base,base,base,base,base,base)):
                strength.default_value=v;strength.keyframe_insert('default_value',frame=21+k)
            seam_materials.append(mat)
        rings=add_charge_rings(s,b,weapon,seams)
        # The reviewed look has the rearmost seam glowing on the brighter ring curve (peak +1.10, not +.76).
        # It began as shared material animation in the old multi-step build and was kept on review.
        seam_materials[2].node_tree.animation_data.action=rings[0].data.materials[0].node_tree.animation_data.action

        # A narrow cyan-white muzzle pulse stays behind at the barrel tip as the breech recoils.
        flashroot=control('Muzzle discharge',ground,(0,-2.02,1.34));flashroot['fc_effect_group']='fire'
        flashmesh=bpy.data.meshes.new('Lance discharge cone mesh')
        sides=12;vertices=[]
        for y,r in ((0,.14),(-.24,.025*.14/.13)):
            vertices.extend((r*math.cos(math.tau*i/sides),y,r*math.sin(math.tau*i/sides)) for i in range(sides))
        faces=[(i,(i+1)%sides,(i+1)%sides+sides,i+sides) for i in range(sides)]
        flashmesh.from_pydata(vertices,[],faces);flashmesh.update()
        flash=bpy.data.objects.new('Lance cyan-white axial flash',flashmesh);s.collection.objects.link(flash)
        flash.parent=flashroot;flash['fc_effect_group']='fire'
        flashmat=b.material('Lance discharge light',(.42,.83,1),0,.9,False,.8)
        flashmat.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.8
        flash.data.materials.append(flashmat)
        for frame,a in [(0,0),(1,0),(20,0),(21,0),(22,.95),(23,.65),(24,.25),(25,0),(32,0)]:
            flash.scale=(1,1,1 if a else 0);flash.keyframe_insert('scale',frame=frame)
            alpha=flashmat.node_tree.nodes['Principled BSDF'].inputs['Alpha']
            alpha.default_value=a;alpha.keyframe_insert('default_value',frame=frame)

        # Axial discharge flecks trail along the bore axis for a few frames.
        rng=random.Random(919)
        flecks=[]
        for i in range(8):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=1)
            o=bpy.context.object;o.name=f'Lance discharge fleck {i:02d}';o.parent=flashroot
            o['fc_effect_group']='fire';o['fc_control']='Axial discharge'
            mat=b.material(o.name,(.55,.82,1),0,.85,False,.65);mat.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.75
            o.data.materials.append(mat)
            delay=rng.uniform(.0225,.09);x=rng.uniform(-.06,.06);z=rng.uniform(-.06,.06)
            for frame in (0,1,20,21,32):
                keys(o,frame,location=(0,0,0),scale=(0,0,0))
            for k,power in enumerate((0,.8,1,.68,.35,.08,0,0,0,0,0,0)):
                distance=delay+k*.01125
                keys(o,22+k,location=(x,-distance,z),scale=(.018*power,.07*power,.018*power))
            flecks.append(o)

        # A separate ground-centered impact animation; its output does not imply weapon range.
        impact=[];impactmats=[]
        for i in range(16):
            angle=math.tau*i/16;rng2=random.Random(1200+i)
            length=rng2.uniform(.24,.62);width=rng2.uniform(.026,.050)
            x,y=math.cos(angle),math.sin(angle)
            bpy.ops.mesh.primitive_cube_add(size=1,location=(x*.01,y*.01,.12))
            o=bpy.context.object;o.name=f'Lance impact shard {i:02d}';o.rotation_euler.z=angle
            o['fc_effect_group']='impact';o['fc_control']='Impact burst'
            o.scale=(length,width,width)
            o['fc_impact_dimensions']=(length,width)
            mat=b.material(o.name,(.24,.76,.96) if i%4 else (.85,.39,.12),0,.82,False,.8 if i%4 else .4)
            mat.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.8
            o.data.materials.append(mat);impactmats.append(mat);impact.append(o)
            for frame in (0,1,40,49): keys(o,frame,location=(x*.01,y*.01,.12),scale=(0,0,0))
            for k,power in enumerate((.25,.72,1,.82,.58,.34,.18,.07)):
                distance=.05+k*length/7
                keys(o,41+k,location=(x*distance,y*distance,.12+.035*math.sin(k*math.pi/7)),
                     scale=(length*power,width*power,width*power))
        for i in range(8):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=1,location=(0,0,.12))
            o=bpy.context.object;o.name=f'Lance impact core {i:02d}';o['fc_effect_group']='impact';o['fc_control']='Impact burst'
            mat=b.material(o.name,(.55,.9,1),0,.9,False,.65);mat.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.8
            o.data.materials.append(mat);impactmats.append(mat);impact.append(o)
            for frame in (0,1,41,48): keys(o,frame,location=(0,0,.12),scale=(0,0,0))
            for k,power in enumerate((0,.7,1,.72,.4,.18,.05,0)):
                angle=math.tau*i/8;dist=.04+k*.045
                keys(o,41+k,location=(math.cos(angle)*dist,math.sin(angle)*dist,.12+.035*math.sin(k*math.pi/7)),
                     scale=(.055*power,.055*power,.055*power))

        # Small recoil is isolated to the axial weapon group; no turret or aiming rig is implied.
        recoil=(0,.07,.14,.11,.075,.045,.02,.006,0,0,0,0)
        charge=(0,.018,.045,.075,.11,.15,.20,.25)
        for frame in (0,1,9,10,19,20,21,32): keys(weapon,frame,location=(0,-.35,1.34))
        for k,v in enumerate(charge): keys(weapon,11+k,location=(0,-.35,1.34-v*.08))
        for k,v in enumerate(recoil): keys(weapon,21+k,location=(0,-.35+v,1.34))
        # Recoil reads at 64px with a 1.3 gain (peak .182). Scaling the stored keys, rather than keying
        # pre-multiplied values, keeps the float32 keyframes bit-identical to the reviewed source.
        for fc in curves(weapon):
            if fc.data_path=='location' and fc.array_index==1:
                for point in fc.keyframe_points:
                    if 21<=point.co.x<=32: point.co.y=-.35+(point.co.y+.35)*1.3

        # Save linear controls and smooth scale visibility without baking simulations.
        for o in s.objects:
            for fc in curves(o):
                for p in fc.keyframe_points: p.interpolation='LINEAR'
        for mat in bpy.data.materials:
            if mat.node_tree and mat.node_tree.animation_data:
                for fc in curves(mat.node_tree):
                    for p in fc.keyframe_points: p.interpolation='LINEAR'
        flashroot['fc_refined']=True;flash['fc_discharge_polish']=2;s['fc_discharge_polish']=2
        s['fc_animation_version']=1;s['fc_review_only']=True;s['fc_static_source_sha256']=sha(STATIC)
        s['fc_animation_notes']=('Rest 0; Move 1-8; charge 11-18; fire 21-32; impact 41-48. Visual timing only.'
            ' Axial flash and flecks are kept within the full 128px transparent margin.'
            ' Brief axial flash and recoil are tuned for native 64px readability.')
        s['fc_clips']=json.dumps({**LAYERS,'impact':tuple(range(41,49))})
        s.render.fps=25;s.frame_start=0;s.frame_end=48;s.cycles.use_animated_seed=False;s.frame_set(0)
        for name,frame in [('REST',0),('MOVE',1),('CHARGE',11),('FIRE',21),('IMPACT',41)]: s.timeline_markers.new(name,frame=frame)
        bpy.context.view_layer.update()
        bpy.data.libraries.write(str(destination),{s},fake_user=True,compress=True)
        return {'source':str(destination),'sha256':sha(destination),'objects':len(s.objects)}
    finally: bpy.context.window.scene=previous


def start_render(output=OUT,samples=False,asynchronous=True):
    ready()
    if SCENE is None or STATE.get('running'): raise RuntimeError('Load source first; wait for batch')
    output=Path(output)
    if output.exists(): raise FileExistsError('Choose a fresh render directory')
    output.mkdir(parents=True)
    s=SCENE;ground=next(o for o in s.objects if o.get('fc_root')=='ground')
    groups={name:[o for o in s.objects if o.get('fc_effect_group')==name]
            for name in ('charge','fire','impact')}
    original=[o for o in s.objects if o.get('fc_original_asset')]
    samples_at=lambda n:(0,2,4,len(LAYERS[n])-1)
    jobs=[]
    for layer,frames in LAYERS.items():
        for facing in FACINGS:
            for step,frame in enumerate(frames):
                if not samples or step in samples_at(layer): jobs.append((layer,facing,step,frame))
    for step in (range(8) if not samples else (0,2,4,7)):
        jobs.append(('impact',0,step,41+step))
    previous=bpy.context.window.scene;frame_rest=s.frame_current;subframe_rest=s.frame_subframe
    ground_rest=ground.rotation_euler.copy();hidden={o:o.hide_render for o in original+
        groups['charge']+groups['fire']+groups['impact']}
    render_rest=(s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage,s.render.filepath)
    STATE.clear();STATE.update(running=True,done=0,total=len(jobs),error=None,outputs=[],samples=samples,
        source_sha256=sha(LOADED),static_source_sha256=sha(STATIC),
        scripts={p.name:sha(p) for p in (Path(__file__),HERE/'refine_visuals.py')},
        blender=bpy.app.version_string,frame_ms=40,layers={**LAYERS,'impact':tuple(range(41,49))},facings=FACINGS)
    def status():
        tmp=output/'render-status.tmp';tmp.write_text(json.dumps(STATE,indent=2)+'\n');tmp.replace(output/'render-status.json')
    def restore():
        s.frame_set(frame_rest,subframe=subframe_rest);ground.rotation_euler=ground_rest
        for o,v in hidden.items(): o.hide_render=v
        s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage,s.render.filepath=render_rest
        bpy.context.window.scene=previous
    def tick():
        try:
            layer,facing,step,frame=jobs.pop(0);bpy.context.window.scene=s;s.frame_set(frame)
            ground.rotation_euler.z=math.radians(facing*11.25)
            impact=layer=='impact'
            for o in original: o.hide_render=impact
            for name,objects in groups.items():
                visible={'charge':layer=='charge','fire':layer=='fire','impact':impact}[name]
                for o in objects: o.hide_render=not visible
            s.render.resolution_x=s.render.resolution_y=128;s.render.resolution_percentage=100
            path=output/'frames'/layer/(f'{step:02d}.png' if impact else f'{facing:02d}/{step:02d}.png')
            path.parent.mkdir(parents=True,exist_ok=True);s.render.filepath=str(path)
            bpy.ops.render.render(write_still=True,scene=s.name)
            STATE['outputs'].append(str(path.relative_to(output)))
            STATE.update(done=STATE['done']+1,running=bool(jobs))
            if not jobs: restore()
            status();return .1 if jobs else None
        except Exception:
            STATE.update(running=False,error=traceback.format_exc())
            try: restore()
            finally: status()
            return None
    try:
        status()
        if asynchronous: bpy.app.timers.register(tick,first_interval=.5)
        else:
            while STATE['running']: tick()
            if STATE['error']: raise RuntimeError(STATE['error'])
    except Exception: restore();raise
    return dict(STATE)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('prepare','render'));parser.add_argument('--output',type=Path,default=OUT)
    parser.add_argument('--source',type=Path,default=SOURCE,help='animated .blend to create (prepare) or render')
    parser.add_argument('--samples',action='store_true');args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    bpy.app.driver_namespace['fc_lance_animation_cli']=sys.modules[__name__]
    if args.command=='prepare': print(json.dumps(prepare_source(args.source)))
    else:
        load_source(args.source);print(json.dumps(start_render(args.output,args.samples,asynchronous=False)))
