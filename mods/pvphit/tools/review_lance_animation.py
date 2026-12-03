"""Validate saved-source Lance animation and compose native-scale offline reviews."""
import argparse
import colorsys
import hashlib
import json
from pathlib import Path
import tempfile

import review_emplacement as r

MOD=r.MOD
ART=MOD/'art/directorate-expansion-animation/lance'
SOURCE=MOD/'art/source/directorate-expansion/lance-animated.blend'
STATIC=MOD/'art/source/directorate-expansion/lance.blend'
FACINGS=tuple(range(0,32,4))
LENGTHS={'rest':1,'move':8,'charge':8,'fire-mechanics':12,'fire':12}


def path(layer,facing,step):
    return f'frames/{layer}/{facing:02d}/{step:02d}.png' if layer!='impact' else f'frames/impact/{step:02d}.png'


def validate_directory(directory,expected,source_status,compare=None):
    status=json.loads((directory/'render-status.json').read_text())
    if status['running'] or status['error'] or status['done']!=status['total'] or status['total']!=len(expected):
        raise ValueError('Incomplete render batch: '+str(directory))
    if set(status['outputs'])!=expected or len(status['outputs'])!=len(expected):
        raise ValueError('Unexpected render inventory: '+str(directory))
    actual={str(p.relative_to(directory)) for p in (directory/'frames').rglob('*.png')}
    if actual!=expected: raise ValueError('Unexpected frame files: '+str(directory))
    for key in ('source_sha256','static_source_sha256','scripts'):
        if status[key]!=source_status[key]: raise ValueError('Render inputs differ: '+key)
    decoded={}
    for name in sorted(expected):
        pixels,bounds=r.rgba(directory/name,128)
        if name.startswith('frames/impact/'):
            # Impact frames are intentionally separate from the vehicle ownership mask.
            if not any(pixels[i+3] for i in range(0,len(pixels),4)):
                raise ValueError('Empty impact frame: '+name)
        else:
            r.recolor(pixels,r.COLORS['red'])
        if compare is not None:
            other,_=r.rgba(compare/name,128)
            if pixels!=other: raise ValueError('Saved-source pixel mismatch: '+name)
        decoded[name]=pixels
    return status,decoded


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir',type=Path,required=True)
    parser.add_argument('--baseline',type=Path,required=True)
    parser.add_argument('--mcp-verification-dir',type=Path)
    parser.add_argument('--validate-only',action='store_true')
    args=parser.parse_args()
    # A reproduction inside the reviewed art would compare the export with itself.
    args.verification_dir=r.isolated_verification(args.verification_dir,ART)
    if args.mcp_verification_dir:
        args.mcp_verification_dir=r.isolated_verification(args.mcp_verification_dir,ART)
    main_expected={path(layer,f,k) for layer,n in LENGTHS.items() for f in FACINGS for k in range(n)}
    main_expected|={path('impact',0,k) for k in range(8)}
    receipt=json.loads((ART/'render-status.json').read_text())
    if receipt['running'] or receipt['error'] or receipt['done']!=len(main_expected) or receipt['total']!=len(main_expected):
        raise ValueError('Main Lance batch incomplete')
    if receipt['source_sha256']!=r.sha(SOURCE) or receipt['static_source_sha256']!=r.sha(STATIC):
        raise ValueError('A Blender source changed since export')
    for n,d in receipt['scripts'].items():
        if r.sha(MOD/'tools'/n)!=d: raise ValueError('Renderer helper changed: '+n)
    receipt,decoded=validate_directory(ART,main_expected,receipt)
    expected_samples={path('rest',f,0) for f in FACINGS}
    steps={'move':(0,2,4,7),'charge':(0,2,4,7),'fire-mechanics':(0,2,4,11),'fire':(0,2,4,11)}
    expected_samples|={path(layer,f,k) for layer,values in steps.items() for f in FACINGS for k in values}
    expected_samples|={path('impact',0,k) for k in (0,2,4,7)}
    verification_receipt=json.loads((args.verification_dir/'render-status.json').read_text())
    if verification_receipt['total']==len(main_expected):
        verification,verified=validate_directory(args.verification_dir,main_expected,receipt,compare=ART)
        reproduced=len(main_expected)
    elif verification_receipt['total']==len(expected_samples):
        verification,verified=validate_directory(args.verification_dir,expected_samples,receipt)
        if not all(verified[name]==decoded[name] for name in expected_samples):
            raise ValueError('Sample reproduction differs from final export')
        reproduced=None
    else:
        raise ValueError('Reproduction batch has neither full nor sampled inventory')
    mcp_count=None
    if args.mcp_verification_dir:
        mcp,mpixels=validate_directory(args.mcp_verification_dir,expected_samples,receipt)
        if any(mpixels[n]!=decoded[n] for n in expected_samples): raise ValueError('Blender MCP pixel mismatch')
        mcp_count=len(expected_samples)

    baseline=json.loads(args.baseline.read_text())['files']
    changed=[n for n,d in baseline.items() if not (MOD/n).is_file() or r.sha(MOD/n)!=d]
    if changed: raise ValueError('Preexisting files changed: '+repr(changed))

    products={}
    if not args.validate_only:
        products=compose(decoded)
        manifest={'status':'offline L-9 Lance animation candidate; no gameplay integration',
            'source':str(SOURCE.relative_to(MOD)),'source_sha256':receipt['source_sha256'],
            'static_source_sha256':receipt['static_source_sha256'],'renderer_scripts':receipt['scripts'],
            'review_scripts':{n:r.sha(MOD/'tools'/n) for n in ('review_lance_animation.py','review_emplacement.py')},
            'frame_size':[128,128],'scale':.5,'offset':[0,-7],'camera_ortho_scale':4.9,
            'directions':FACINGS,'frame_ms':40,'frames':{},'products':products,
            'saved_source_frames_reproduced':reproduced,'mcp_sample_frames_reproduced':mcp_count,
            'runtime_changed':False,'in_game_verified':False,'weapon_mechanics_defined':False,
            'ownership_verification':'Illustrative HSV only; no engine PlayerColorShift verification'}
        for name,pixels in decoded.items():
            _,bounds=r.rgba(ART/name,128)
            masks=(r.recolor(pixels,r.COLORS['red'])[1] if not name.startswith('frames/impact/') else 0)
            manifest['frames'][name]={'sha256':r.sha(ART/name),'rgba_sha256':hashlib.sha256(pixels).hexdigest(),
                'alpha_bounds':bounds,'ownership_mask_pixels':masks}
        (ART/'export-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        (ART/'preservation.json').write_text(json.dumps({'baseline':str(args.baseline),
            'baseline_sha256':r.sha(args.baseline),'preexisting_files_checked':len(baseline),
            'changed':changed,'runtime_changed':False},indent=2)+'\n')
    print(json.dumps({'frames':len(decoded),'saved_source_frames_reproduced':reproduced,
        'mcp_samples_reproduced':mcp_count,'preexisting_files_unchanged':len(baseline),'products':list(products)}))


def compose(decoded):
    products=[]
    with tempfile.TemporaryDirectory(prefix='lance-review-') as temporary:
        tmp=Path(temporary);sprites={}
        def sprite(layer,facing,step,color='red'):
            key=(layer,facing,step,color)
            if key not in sprites:
                p=tmp/('-'.join(map(str,key))+'.png');data=decoded[path(layer,facing,step)]
                if layer!='impact': data=r.recolor(data,r.COLORS[color])[0]
                r.write_png(p,data,128);r.run('magick',p,'-resize','50%',p);sprites[key]=p
            return sprites[key]
        grounds=[]
        for index in (0,4):
            p=tmp/f'ground-{index}.png';r.run('magick',MOD/'art/environment/ground.png','-crop',f'24x24+{index*24}+0','+repage',p);grounds.append(p)
        def board(path_,w,h,title,subtitle):r.label_canvas(path_,w,h,title,subtitle)
        def composite(canvas,placements,destination):
            args=['magick',canvas]
            for image,x,y in placements:args += [image,'-geometry',f'+{x}+{y}','-compose','over','-composite']
            r.run(*args,destination)
        def gif(paths,destination,pause=True):
            args=['magick','-delay','4']+paths
            if pause:args+=['-delay','60',paths[-1]]
            r.run(*args,'-loop','0','-layers','Optimize',destination);products.append(destination)
        for layer,title in [('move','MOVEMENT / EIGHT DIRECTIONS'),('charge','RESTRAINED AXIAL CHARGE'),
                ('fire-mechanics','COIL RELEASE + RECOIL / EFFECT HIDDEN'),('fire','AXIAL DISCHARGE / EIGHT DIRECTIONS')]:
            bg=tmp/(layer+'-bg.png');board(bg,1060,330,'L-9 LANCE / '+title,
                'Offline / native 64px canvas / 40 ms per pose / ash above, concrete below / HSV ownership preview')
            places=[]
            for row,tile in enumerate(grounds):
                cell=tmp/f'{layer}-ground-{row}.png';r.run('magick','-size','124x100','tile:'+str(tile),cell)
                for col,f in enumerate(FACINGS):places.append((cell,18+col*130,82+row*122))
            composite(bg,places,bg)
            for col,f in enumerate(FACINGS):r.note(bg,f'{f*11.25:g} deg',42+col*130,77,12)
            frames=[]
            for k in range(LENGTHS[layer]):
                p=tmp/f'{layer}-board-{k:02d}.png'
                composite(bg,[(sprite(layer,f,k),48+col*130+col*0,99+row*122)
                    for row in range(2) for col,f in enumerate(FACINGS)],p);frames.append(p)
            gif(frames,ART/f'native-{layer}.gif',pause=layer!='move')
            if layer=='fire':r.run('magick',frames[2],ART/'native-peak-discharge.png');products.append(ART/'native-peak-discharge.png')

        ownership=ART/'native-ownership.png';board(ownership,1080,1015,'L-9 LANCE / PEAK DISCHARGE + OWNERSHIP',
            'Eight directions / four illustrative HSV colors / ash left, concrete right / no PlayerColorShift verification')
        places=[]
        for row,f in enumerate(FACINGS):
            r.note(ownership,f'{f*11.25:g} deg',18,91+row*115,12)
            for col,color in enumerate(r.COLORS):
                for ground,tile in enumerate(grounds):
                    cell=tmp/f'ownership-{ground}.png'
                    if not cell.exists():r.run('magick','-size','120x88','tile:'+str(tile),cell)
                    x,y=20+col*265+ground*120,98+row*115
                    places.extend([(cell,x,y),(sprite('fire',f,2,color),x+28,y+12)])
        composite(ownership,places,ownership);products.append(ownership)

        phases=ART/'native-fire-phases.png';board(phases,1100,440,'L-9 LANCE / CHARGE, DISCHARGE, RECOVERY',
            '64px canvases / left to right: 0-440 ms / visual timing only, no reload contract')
        places=[]
        for row,(layer,f,label) in enumerate([('fire',0,'Front / axial discharge'),('fire',8,'Broadside / axial discharge'),('fire-mechanics',28,'Coil + recoil / effect hidden')]):
            r.note(phases,label,20,91+row*113,13)
            for k in range(12):places.append((sprite(layer,f,k),20+k*90,105+row*113));r.note(phases,f'{k*40} ms',22+k*90,186+row*113,11)
        composite(phases,places,phases);products.append(phases)

        impact=ART/'native-impact.gif';bg=tmp/'impact-bg.png';board(bg,850,250,'L-9 LANCE / INDUCTION IMPACT',
            'Ground-level visual study on muted ash and concrete / impact placement and damage remain undefined')
        cells=[]
        for i,tile in enumerate(grounds):
            p=tmp/f'impact-cell-{i}.png';r.run('magick','-size','180x130','tile:'+str(tile),p);cells.append(p)
        frames=[]
        for k in range(8):
            p=tmp/f'impact-{k}.png';places=[]
            for row in range(1):
                for col,tile in enumerate(cells):places.append((tile,30+col*395,82))
            for col in range(2):
                rgba=decoded[path('impact',0,k)];sprite_path=tmp/f'impact-sprite-{k}.png'
                r.write_png(sprite_path,rgba,128);r.run('magick',sprite_path,'-resize','50%',sprite_path)
                places.append((sprite_path,87+col*395,115))
            composite(bg,places,p);frames.append(p)
        gif(frames,impact);r.run('magick',frames[2],ART/'native-impact-peak.png');products.append(ART/'native-impact-peak.png')

        rest=ART/'native-rest-comparison.png';board(rest,1060,285,'L-9 LANCE / PRESERVED DESIGN AND ANIMATION REST',
            'Original static source above / animated rest below / same native scale and ownership treatment')
        places=[]
        for col,f in enumerate(FACINGS):
            p=tmp/f'old-{f:02d}.png';pixels,_=r.rgba(MOD/f'art/directorate-expansion/lance/intact/{f:02d}.png',128)
            r.write_png(p,r.recolor(pixels,r.COLORS['red'])[0],128);r.run('magick',p,'-resize','50%',p)
            places.extend([(p,48+col*130,89),(sprite('rest',f,0),48+col*130,193)])
            r.note(rest,f'{f*11.25:g} deg',42+col*130,77,12)
        composite(rest,places,rest);products.append(rest)
    return {p.name:r.sha(p) for p in products}


if __name__=='__main__':main()
