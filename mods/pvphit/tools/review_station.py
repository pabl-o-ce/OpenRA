"""Validate pressure-meter review renders and create explicitly offline boards."""
from pathlib import Path
import argparse
import hashlib
import json
import tempfile
import review_emplacement as r

MOD=r.MOD
ART=MOD/'art/stations/pressure-meter'
SOURCE=MOD/'art/source/stations/pressure-meter.blend'
COLORS={'neutral':(146,151,145),**r.COLORS}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verification-dir',type=Path)
    args=parser.parse_args()
    receipt=json.loads((ART/'review-status.json').read_text())
    expected={f'frames/{state}/{f:02d}.png' for state in ('intact','damaged') for f in range(4)}
    expected|={f'heroes/{state}/00.png' for state in ('intact','damaged')}
    assert not receipt['running'] and not receipt['error'] and receipt['done']==receipt['total']==10
    assert set(receipt['outputs'])==expected
    assert receipt['source_sha256']==r.sha(SOURCE)
    assert receipt['script_sha256']==r.sha(MOD/'tools/station_visuals.py')
    decoded={};frames={}
    for name in sorted(expected):
        data,bounds=r.rgba(ART/name,768 if name.startswith('heroes') else 256)
        decoded[name]=data
        frames[name]={'sha256':r.sha(ART/name),'rgba_sha256':hashlib.sha256(data).hexdigest(),'alpha_bounds':bounds}
    for state in ('intact','damaged'):
        assert len({decoded[f'frames/{state}/{f:02d}.png'] for f in range(4)})==4,'Frozen cooling loop'
    for f in range(4):
        assert decoded[f'frames/intact/{f:02d}.png']!=decoded[f'frames/damaged/{f:02d}.png'],'Missing damage state'
    masks={name:r.recolor(data,r.COLORS['red'])[1] for name,data in decoded.items() if name.startswith('frames')}
    matches=[]
    if args.verification_dir:
        verify=json.loads((args.verification_dir/'verify-status.json').read_text())
        assert not verify['running'] and not verify['error'] and verify['done']==verify['total']==2
        assert all(verify[k]==receipt[k] for k in ('source_sha256','script_sha256'))
        for state in ('intact','damaged'):
            name=f'frames/{state}/00.png'
            data,_=r.rgba(args.verification_dir/name,256)
            assert data==decoded[name],name
            matches.append(name)
    with tempfile.TemporaryDirectory(prefix='fc-station-review-') as tmp:
        tmp=Path(tmp)
        design=ART/'design-review.png'
        r.label_canvas(design,1000,660,'PRESSURE METER / EXISTING INCOME STATION',
                       'Artwork proposal - saved-model refinement - intact and damaged - no runtime replacement')
        for i,state in enumerate(('intact','damaged')):
            p=tmp/(state+'.png')
            r.run('magick',ART/'heroes'/state/'00.png','-trim','+repage','-resize','440x450',
                  '-gravity','center','-background','none','-extent','480x480',p)
            r.paste(design,p,10+i*490,65)
            r.note(design,state.upper(),32+i*490,565,17)
        r.note(design,'Protected pressure risers / paired gauges / ceramic deck / amber work lamps / ownership enamel',30,600,14)
        r.note(design,'Damage: exposed right riser, displaced ceramic, bent shield and mast. Existing source preserved.',30,628,13)

        ownership=ART/'native-ownership.png'
        r.label_canvas(ownership,1040,450,'NATIVE SIZE / NEUTRAL AND FOUR OWNERS',
                       'Offline mask previews on existing ash and concrete - 0.5 scale / (0,-14) offset - engine check pending')
        for row,index in enumerate((0,4)):
            tile=tmp/f'ground-{index}.png'
            r.run('magick',MOD/'art/environment/ground.png','-crop',f'24x24+{index*24}+0','+repage',tile)
            for col,(color,rgb) in enumerate(COLORS.items()):
                data,_=r.recolor(decoded['frames/intact/00.png'],rgb)
                p=tmp/f'{color}.png';r.write_png(p,data,256)
                r.run('magick',p,'-resize','50%',p)
                cell=tmp/'cell.png'
                r.run('magick','-size','192x148','tile:'+str(tile),cell)
                r.paste(cell,p,32,10)
                r.paste(ownership,cell,20+202*col,76+180*row)
                r.note(ownership,color+(' / ash' if row==0 else ' / concrete'),25+202*col,242+180*row)

        comparison=ART/'native-comparison.png'
        r.label_canvas(comparison,850,300,'NATIVE SCALE / BEFORE AND AFTER',
                       'Live station remains unchanged - reference sheets and proposal shown at the same building scale')
        entries=[('Current station',MOD/'art/roster/facility/idle.png'),
                 ('Proposed station',ART/'frames/intact/00.png'),
                 ('Proposed damaged',ART/'frames/damaged/00.png'),
                 ('Existing generator',MOD/'art/core-buildings/generator/idle.png')]
        for i,(label,path) in enumerate(entries):
            p=tmp/f'comparison-{i}.png'
            r.run('magick',path,'-crop','256x256+0+0','+repage','-resize','50%',p)
            r.paste(comparison,p,40+i*205,100)
            r.note(comparison,label,30+i*205,260,13)
        animation=ART/'native-operation.gif'
        for i in range(4):
            p=tmp/f'anim-{i}.png'
            r.run('magick',ART/f'frames/intact/{i:02d}.png','-resize','50%',
                  '-background','#555b57','-alpha','remove',p)
        r.run('magick','-delay','8',*[tmp/f'anim-{i}.png' for i in range(4)],'-loop','0',animation)
    manifest={'asset':'Pressure Meter income station','status':'offline design review only',
              'source':str(SOURCE.relative_to(MOD)),'source_sha256':r.sha(SOURCE),
              'original_source':'art/source/roster/facility.blend',
              'original_source_sha256':r.sha(MOD/'art/source/roster/facility.blend'),
              'scripts':{str(p.relative_to(MOD)):r.sha(p) for p in
                         [MOD/'tools/station_visuals.py',MOD/'tools/review_station.py',
                          MOD/'tools/emplacement_visuals.py',MOD/'tools/refine_visuals.py',
                          MOD/'tools/review_emplacement.py']},
              'contract':{'frame_size':[256,256],'scale':.5,'offset':[0,-14],
                          'camera_ortho_scale':9.8,'operating_frames':4,'frame_ms':80},
              'frames':frames,'mask_pixels':masks,'reproduced_samples':matches,
              'products':{p.name:r.sha(p) for p in (design,ownership,comparison,animation)},
              'runtime_changed':False,'in_game_validation':False}
    (ART/'export-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({'validated_frames':len(frames),'reproduced_samples':len(matches),'products':list(manifest['products'])}))


if __name__=='__main__':main()
