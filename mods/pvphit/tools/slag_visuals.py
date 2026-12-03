"""Refine the saved 24-pixel slag layout into an offline density review set.

The editable JSON owns layout and palette. No broad legacy generator, Blender
scene, live sequence, map, or resource rule is changed by this tool.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import tempfile

from environment_ground import png
from review_emplacement import label_canvas, paste, note, sha, rgba, recolor, write_png

MOD=Path(__file__).resolve().parents[1]
SOURCE=MOD/'art/source/resources/slag-layout.json'
OUT=MOD/'art/resources/slag-review'


def render(source, frame):
    pixels=bytearray(24*24*4)
    colors=source['palette']
    for index,rock in enumerate(source['rocks'][:source['rocks_per_step']*(frame+1)]):
        cx,cy=rock['center'];radius=rock['radius']
        variation=(index*7)%11-5
        for y in range(max(0,cy-radius),min(24,cy+radius+1)):
            for x in range(max(0,cx-radius),min(24,cx+radius+1)):
                dx,dy=x-cx,y-cy
                distance=abs(dx)+abs(dy)
                if distance>radius+1:continue
                if distance==radius+1:
                    role='highlight' if dy<0 and dx<=0 else 'edge'
                elif dy<0:
                    role='top'
                elif dx>0:
                    role='dark_face'
                else:
                    role='body'
                # A short asymmetric cleavage, not random per-frame noise.
                if index%3==0 and dx==1 and dy in (-1,0):role='fracture'
                if dx==0 and dy==-radius:role='highlight'
                color=tuple(max(0,min(255,v+variation)) for v in colors[role])
                offset=(y*24+x)*4
                pixels[offset:offset+4]=bytes((*color,255))
    return bytes(pixels)


def run(*args):
    return subprocess.check_output(list(map(str,args)))


def validate_source(source):
    if source['frame_size']!=[24,24] or source['density_frames']!=12 or source['rocks_per_step']!=2:
        raise ValueError('Resource-family contract changed')
    if len(source['rocks'])!=24:raise ValueError('Expected 24 cumulative clasts')
    for rock in source['rocks']:
        if len(rock['center'])!=2 or not all(isinstance(v,int) and 0<=v<24 for v in rock['center']):
            raise ValueError('Invalid clast center')
        if rock['radius'] not in (2,3):raise ValueError('Invalid clast radius')
    for color in source['palette'].values():
        if len(color)!=3 or not all(isinstance(v,int) and 0<=v<=255 for v in color):
            raise ValueError('Invalid RGB palette entry')


def boards(out,original):
    with tempfile.TemporaryDirectory(prefix='slag-boards-') as temporary:
        tmp=Path(temporary)
        density=out/'density-review.png'
        label_canvas(density,1016,455,'HARVESTABLE SLAG / TWELVE DENSITY STATES',
                     'Existing layout and alpha coverage preserved - enlarged 3x nearest-neighbor / native 24px below')
        for row,label in enumerate(('CURRENT','PROPOSED')):
            note(density,label,20,88+row*150,14)
            for frame in range(12):
                tile=tmp/f'{row}-{frame}.png'
                source=original if row==0 else out/'slag.png'
                run('magick',source,'-crop',f'24x24+{frame*24}+0','+repage',tile)
                large=tmp/'large.png';run('magick',tile,'-filter','point','-resize','300%',large)
                paste(density,large,20+frame*82,100+row*150)
                paste(density,tile,44+frame*82,176+row*150)
                note(density,str(frame+1),49+frame*82,218+row*150)
        note(density,'Density labels 1-12 correspond to the existing frame order; these are offline previews.',20,414,13)
        note(density,'Warm fractured faces, dark iron-rich sides, restrained highlights. No glow or ownership mask.',20,437,13)

        fields=out/'native-fields.png'
        label_canvas(fields,1020,660,'RESOURCE READABILITY / NATIVE GAMEPLAY SIZE',
                     'Offline composites on existing ground - current left / proposed right - no map or rule changes')
        units=out/'native-unit-readability.png'
        label_canvas(units,1020,660,'UNIT READABILITY / NATIVE GAMEPLAY SIZE',
                     'Offline previews - red Slag Hauler / blue K-6 - existing unit sprites, scale 0.5 and offset (0,-7)')
        unit_images=[]
        for asset,color in [('hauler',(205,48,42)),('tank',(61,116,222))]:
            body=tmp/(asset+'.png')
            run('magick',MOD/f'art/motion/{asset}/body.png','-crop','128x128+512+0','+repage',body)
            if asset=='tank':
                turret=tmp/'turret.png'
                run('magick',MOD/'art/motion/tank/turret.png','-crop','128x128+512+0','+repage',turret)
                run('magick',body,turret,'-compose','over','-composite',body)
            data,_=rgba(body,128)
            data,_=recolor(data,color)
            write_png(body,data,128)
            run('magick',body,'-resize','50%',body)
            unit_images.append(body)
        for row,ground_index in enumerate((0,4)):
            tile=tmp/f'ground-{row}.png'
            run('magick',MOD/'art/environment/ground.png','-crop',f'24x24+{ground_index*24}+0','+repage',tile)
            for col,sheet in enumerate((original,out/'slag.png')):
                panel=tmp/f'field-{row}-{col}.png'
                run('magick','-size','456x240','tile:'+str(tile),panel)
                # Repeat real density frames, centered as the resource renderer
                # places them. Do not add shadow offsets or sprite scaling.
                for x in range(19):
                    for y in range(10):
                        dist=((x-9)**2/35+(y-4.5)**2/12)**.5
                        if dist>1.20:continue
                        frame=max(0,min(11,int((1.25-dist)*12)))
                        piece=tmp/'piece.png'
                        run('magick',sheet,'-crop',f'24x24+{frame*24}+0','+repage',piece)
                        paste(panel,piece,x*24,y*24)
                paste(fields,panel,30+col*500,85+row*280)
                note(fields,('Current' if col==0 else 'Proposed')+(' / ash' if row==0 else ' / concrete'),
                     30+col*500,346+row*280,14)
                for image,x in zip(unit_images,(124,268)):
                    paste(panel,image,x,93)
                paste(units,panel,30+col*500,85+row*280)
                note(units,('Current' if col==0 else 'Proposed')+(' / ash' if row==0 else ' / concrete'),
                     30+col*500,346+row*280,14)
        return [density,fields,units]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=SOURCE)
    parser.add_argument('--output',type=Path,default=OUT)
    parser.add_argument('--frames-only',action='store_true',help='Isolated reproduction without review boards')
    args=parser.parse_args()
    source=json.loads(args.source.read_text());validate_source(source)
    original=MOD/source['original_sheet']
    if sha(original)!=source['original_sheet_sha256']:raise ValueError('Original resource sheet changed')
    frames=[render(source,i) for i in range(12)]
    if len(set(frames))!=12:raise ValueError('Density frames are not distinct')
    masks=[];records={}
    for i,frame in enumerate(frames):
        old=run('magick',original,'-crop',f'24x24+{i*24}+0','+repage','-depth','8','RGBA:-')
        if frame[3::4]!=old[3::4]:raise ValueError('Original resource coverage changed at frame '+str(i))
        mask={j for j,a in enumerate(frame[3::4]) if a}
        if masks and not masks[-1].issubset(mask):raise ValueError('Density coverage regressed')
        masks.append(mask)
        records[f'{i:02d}.png']={'rgba_sha256':hashlib.sha256(frame).hexdigest(),'covered_pixels':len(mask),
                                 'original_alpha_unchanged':True}
    out=args.output.resolve()
    # A review tool must never write into the active asset family.
    if out==original.parent.resolve() or original.resolve().is_relative_to(out):
        raise ValueError('Use a separate review output directory')
    out.mkdir(parents=True,exist_ok=True);(out/'frames').mkdir(exist_ok=True)
    for i,frame in enumerate(frames):png(out/'frames'/f'{i:02d}.png',24,24,frame)
    pixels=b''.join(frames[i][y*24*4:(y+1)*24*4] for y in range(24) for i in range(12))
    png(out/'slag.png',288,24,pixels,{'FrameSize':'24,24','FrameAmount':12})
    (out/'slag.yaml').write_text('FrameSize: 24,24\nFrameAmount: 12\n')
    products=[] if args.frames_only else boards(out,original)
    manifest={'status':'offline artwork review; live resources unchanged','source':(str(args.source.resolve().relative_to(MOD.parents[1])) if args.source.resolve().is_relative_to(MOD.parents[1]) else str(args.source.resolve())),
              'source_sha256':sha(args.source),'renderer_sha256':sha(Path(__file__)),
              'helpers':{name:sha(MOD/'tools'/name) for name in ('environment_ground.py','review_emplacement.py')},
              'preview_inputs':{name:sha(MOD/name) for name in
                                ('art/environment/ground.png','art/motion/hauler/body.png',
                                 'art/motion/tank/body.png','art/motion/tank/turret.png')},
              'original_sheet_sha256':sha(original),'sheet_sha256':sha(out/'slag.png'),
              'contract':{'frame_size':[24,24],'frames':12,'scale':1,'offset':[0,0]},
              'frames':records,'products':{p.name:sha(p) for p in products},'runtime_changed':False}
    (out/'export-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({'frames':12,'covered_pixels':[len(m) for m in masks],'original_coverage_unchanged':True,
                      'output':str(out)}),flush=True)


if __name__=='__main__':main()
