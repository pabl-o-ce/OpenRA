"""Validate saved-source expansion renders and compose explicitly offline review boards."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

import review_emplacement as r

MOD = r.MOD
ART = MOD/'art/directorate-expansion'
SOURCE = MOD/'art/source/directorate-expansion'
NAMES = ('cinder','lance','refit','laboratory')
TITLES = {'cinder':'Cinder Assault Carrier','lance':'L-9 Lance Destroyer',
          'refit':'Refit Gantry','laboratory':'Induction Laboratory'}
ROLES = {'cinder':'Close-range pressure projectors / light-target assault',
         'lance':'Fixed axial induction weapon / deliberate anti-armor',
         'refit':'Open vehicle service bay / repair support',
         'laboratory':'Protected coil machinery / advanced technology'}


def size_for(name):
    return 256 if name in ('refit','laboratory') else 128


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir',type=Path,required=True)
    args = parser.parse_args()
    # Checked before anything is read or written: the boards below rewrite ART.
    args.verification_dir = r.isolated_verification(args.verification_dir, ART)
    receipt = json.loads((ART/'render-status.json').read_text())
    expected = {f'{name}/hero.png' for name in NAMES}
    expected |= {f'{name}/intact/{f:02d}.png' for name in ('cinder','lance') for f in range(0,32,4)}
    expected |= {f'{name}/{state}/00.png' for name in ('refit','laboratory') for state in ('intact','damaged')}
    if receipt['running'] or receipt['error'] or receipt['done'] != receipt['total'] or receipt['total'] != 24:
        raise ValueError('Incomplete render batch')
    if set(receipt['outputs']) != expected:
        raise ValueError('Unexpected review frame set')
    for name,digest in receipt['sources'].items():
        if r.sha(SOURCE/(name+'.blend')) != digest:
            raise ValueError('Source changed: '+name)
    for name,digest in receipt['scripts'].items():
        if r.sha(MOD/'tools'/name) != digest:
            raise ValueError('Renderer dependency changed: '+name)
    decoded, frames, masks = {}, {}, {}
    for name in sorted(expected):
        size = 640 if name.endswith('hero.png') else size_for(name.split('/')[0])
        data,bounds = r.rgba(ART/name,size)
        decoded[name] = data
        frames[name] = {'sha256':r.sha(ART/name),'rgba_sha256':hashlib.sha256(data).hexdigest(),
                        'size':size,'alpha_bounds':bounds}
        if not name.endswith('hero.png'):
            masks[name] = r.recolor(data,r.COLORS['red'])[1]
    for name in ('cinder','lance'):
        if len({decoded[f'{name}/intact/{f:02d}.png'] for f in range(0,32,4)}) != 8:
            raise ValueError('Duplicate vehicle directions: '+name)
    for name in ('refit','laboratory'):
        if decoded[f'{name}/intact/00.png'] == decoded[f'{name}/damaged/00.png']:
            raise ValueError('Missing building damage state: '+name)
    verify = json.loads((args.verification_dir/'render-status.json').read_text())
    if verify['running'] or verify['error'] or verify['done'] != verify['total'] or verify['total'] != 8:
        raise ValueError('Incomplete saved-source reproduction')
    if any(verify[key] != receipt[key] for key in ('sources','scripts')):
        raise ValueError('Verification inputs differ')
    reproduced = []
    for name in verify['outputs']:
        data,_ = r.rgba(args.verification_dir/name,size_for(name.split('/')[0]))
        if data != decoded[name]:
            raise ValueError('Saved-source render differs: '+name)
        reproduced.append(name)

    with tempfile.TemporaryDirectory(prefix='directorate-expansion-') as temporary:
        tmp = Path(temporary)
        design = ART/'design-review.png'
        r.label_canvas(design,1160,1010,'KILN DIRECTORATE / FIRST ROSTER EXPANSION',
                       'Four new editable models - offline design candidates - proposed roles, no live gameplay changes')
        for i,name in enumerate(NAMES):
            col,row = i%2,i//2
            p = tmp/(name+'-hero.png')
            r.run('magick',ART/name/'hero.png','-trim','+repage','-resize','510x350',
                  '-gravity','center','-background','none','-extent','550x365',p)
            r.paste(design,p,15+col*575,75+row*460)
            r.note(design,TITLES[name],30+col*575,466+row*460,21)
            r.note(design,ROLES[name],30+col*575,491+row*460,13)
        r.note(design,'Pale refractory ceramic / dark iron / oxide shields / amber lamps / separate ownership enamel',30,987,13)

        native = ART/'native-ownership.png'
        r.label_canvas(native,1120,875,'NATIVE GAMEPLAY SIZE / OWNERSHIP AND GROUND',
                       'Offline composites at scale 0.5 - ash left / concrete right within each cell - in-game integration pending')
        tiles = []
        for index in (0,4):
            tile = tmp/f'ground-{index}.png'
            r.run('magick',MOD/'art/environment/ground.png','-crop',f'24x24+{index*24}+0','+repage',tile)
            tiles.append(tile)
        for row,name in enumerate(NAMES):
            r.note(native,TITLES[name],20,87+row*196,17)
            for col,(color,rgb) in enumerate(r.COLORS.items()):
                cell = tmp/'cell.png'
                left,right = tmp/'left.png',tmp/'right.png'
                r.run('magick','-size','130x142','tile:'+str(tiles[0]),left)
                r.run('magick','-size','130x142','tile:'+str(tiles[1]),right)
                r.run('magick',left,right,'+append',cell)
                size = size_for(name)
                data,_ = r.recolor(decoded[f'{name}/intact/00.png'],rgb)
                p = tmp/'sample.png';r.write_png(p,data,size)
                r.run('magick',p,'-resize','50%',p)
                for x in (0,130):
                    r.paste(cell,p,x+(130-size//2)//2,(142-size//2)//2)
                r.paste(native,cell,20+col*275,99+row*196)
                r.note(native,color,24+col*275,259+row*196,13)

        directions = ART/'native-directions.png'
        r.label_canvas(directions,1000,410,'VEHICLE SILHOUETTES / EIGHT DIRECTIONS',
                       'Original 128px frames displayed at native 64px canvas - intact static samples, not animation')
        for row,name in enumerate(('cinder','lance')):
            r.note(directions,TITLES[name],20,90+row*150,17)
            for col,facing in enumerate(range(0,32,4)):
                p = tmp/'facing.png'
                data,_ = r.recolor(decoded[f'{name}/intact/{facing:02d}.png'],r.COLORS['red'])
                r.write_png(p,data,128)
                r.run('magick',p,'-resize','50%',p)
                r.paste(directions,p,35+col*120,107+row*150)
                r.note(directions,str(facing*11.25)+' deg',36+col*120,198+row*150,12)

        damage = ART/'native-damage.png'
        r.label_canvas(damage,840,280,'BUILDING DAMAGE / NATIVE GAMEPLAY SIZE',
                       'Offline intact and damaged concepts - mechanical damage is localized, ownership enamel retained')
        for col,(name,state) in enumerate((('refit','intact'),('refit','damaged'),('laboratory','intact'),('laboratory','damaged'))):
            p = tmp/'damage.png'
            data,_ = r.recolor(decoded[f'{name}/{state}/00.png'],r.COLORS['red'])
            r.write_png(p,data,256)
            r.run('magick',p,'-resize','50%',p)
            r.paste(damage,p,36+col*205,86)
            r.note(damage,('Refit' if name=='refit' else 'Laboratory')+' / '+state,24+col*205,252,13)

        comparison = ART/'native-roster-comparison.png'
        r.label_canvas(comparison,1000,470,'CURRENT ROSTER + EXPANSION / NATIVE SCALE',
                       'Offline scale comparison - current sheets and new candidate frames - red ownership shown throughout')
        items = [('Relay Scout','scout',128),('K-6 Tank','tank',128),
                 ('Cinder','cinder',128),('L-9 Lance','lance',128),
                 ('Headquarters','hq',256),('Generator','generator',256),
                 ('Refit Gantry','refit',256),('Induction Lab','laboratory',256)]
        reference_inputs = {'art/environment/ground.png':r.sha(MOD/'art/environment/ground.png')}
        for i,(label,name,size) in enumerate(items):
            p = tmp/'reference.png'
            if name in ('scout','tank'):
                body = MOD/f'art/motion/{name}/body.png'
                # The moving scout body retains the vehicle-family turret;
                # only the tank overrides both layers in its motion sequences.
                turret = MOD/('art/vehicles/scout/turret.png' if name == 'scout'
                              else 'art/motion/tank/turret.png')
                r.run('magick',body,'-crop','128x128+0+0','+repage',p)
                t = tmp/'turret.png'
                r.run('magick',turret,'-crop','128x128+0+0','+repage',t)
                r.run('magick',p,t,'-compose','over','-composite',p)
                for path in (body,turret):reference_inputs[str(path.relative_to(MOD))] = r.sha(path)
            elif name in ('hq','generator'):
                path = MOD/f'art/core-buildings/{name}/idle.png'
                r.run('magick',path,'-crop','256x256+0+0','+repage',p)
                reference_inputs[str(path.relative_to(MOD))] = r.sha(path)
            else:
                r.run('magick',ART/name/'intact/00.png',p)
            data,_ = r.rgba(p,size)
            data,_ = r.recolor(data,r.COLORS['red'])
            r.write_png(p,data,size)
            r.run('magick',p,'-resize','50%',p)
            col,row = i%4,i//4
            r.paste(comparison,p,40+col*245+(128-size//2)//2,100+row*170)
            r.note(comparison,label,35+col*245,205+row*225,15)

    products = [design,native,directions,damage,comparison]
    manifest = {'status':'offline expansion design candidates; not wired into the live mod',
                'assets':{name:{'title':TITLES[name],'proposed_role':ROLES[name],
                               'source':str((SOURCE/(name+'.blend')).relative_to(MOD)),
                               'source_sha256':receipt['sources'][name],
                               'frame_size':[size_for(name),size_for(name)],'scale':.5,
                               'offset':[0,-14 if size_for(name)==256 else -7],
                               'camera_ortho_scale':9.8 if size_for(name)==256 else 4.9} for name in NAMES},
                'renderer_scripts':receipt['scripts'],
                'review_scripts':{n:r.sha(MOD/'tools'/n) for n in ('review_directorate_expansion.py','review_emplacement.py')},
                'reference_inputs':reference_inputs,'frames':frames,'ownership_mask_pixels':masks,
                'saved_source_samples_reproduced':reproduced,
                'products':{p.name:r.sha(p) for p in products},'runtime_changed':False,
                'in_game_verified':False,'balance_values_defined':False}
    (ART/'export-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({'review_renders':len(frames),'saved_source_samples_reproduced':len(reproduced),
                      'products':list(manifest['products'])}))


if __name__ == '__main__':
    main()
