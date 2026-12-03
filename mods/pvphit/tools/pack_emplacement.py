"""Validate and pack the saved-source Gatewatch animations into PNG sheets.

Needs the 333 rendered frames under art/emplacements/gatewatch-runtime/frames/.
That directory is gitignored (large Blender renders), so a clean clone cannot run
even --validate-only; restore it from the local render or re-render with
emplacement_animation.py. The committed sheets stay authoritative meanwhile.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import tempfile

import provenance
from review_emplacement import rgba, sha

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[1]
ART = MOD/'art/emplacements/gatewatch-runtime'
SOURCE = MOD/'art/source/emplacements/gatewatch-sentry-animated.blend'
LAYERS = {'idle': (1,4), 'damaged-idle': (1,4), 'turret': (32,1),
          'damaged-turret': (32,1), 'recoil': (32,4), 'damaged-recoil': (32,4), 'make': (1,5)}


def run(*args, **kwargs):
    return subprocess.run(list(map(str,args)),check=True,**kwargs)


def metadata(path,count):
    raw=path.read_bytes();offset=8;fields={}
    while offset < len(raw):
        size=struct.unpack('>I',raw[offset:offset+4])[0]
        if raw[offset+4:offset+8]==b'tEXt':
            key,value=raw[offset+8:offset+8+size].split(b'\0',1)
            fields[key.decode()]=value.decode()
        offset+=size+12
    if fields.get('FrameSize')!='256,256' or fields.get('FrameAmount')!=str(count):
        raise ValueError('Missing engine PNG metadata: '+str(path))


def cells_match(sheet,expected,columns):
    """Decode every 256x256 sheet cell and compare it with its source frame.

    montage zeroes RGB beneath fully transparent pixels, so alpha must match
    exactly and RGB must match wherever alpha is non-zero.
    """
    for i,want in enumerate(expected):
        got=subprocess.check_output(['magick',str(sheet),'-crop',f'256x256+{i%columns*256}+{i//columns*256}',
                                     '+repage','-depth','8','RGBA:-'])
        if len(got)!=len(want) or got[3::4]!=want[3::4] or any(
                got[p:p+3]!=want[p:p+3] for p in range(0,len(want),4) if want[p+3]):
            raise ValueError(f'Packed pixels changed: {sheet.name} cell {i}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dotnet',default=str(MOD/'.work/dotnet/dotnet'))
    parser.add_argument('--validate-only',action='store_true')
    args = parser.parse_args()
    if not (ART/'frames').is_dir():
        raise ValueError('Missing '+str(ART/'frames')+'/: these 333 renders are gitignored. '
                         'Restore them from the local render or re-render with emplacement_animation.py; '
                         'the committed sheets remain the reviewed runtime art.')
    receipt = json.loads((ART/'sprites-status.json').read_text())
    if receipt.get('running') or receipt.get('error') or receipt['done'] != receipt['total'] or receipt['total'] != 333:
        raise ValueError('Incomplete animation batch')
    if receipt['source_sha256'] != sha(SOURCE):
        raise ValueError('Source changed after rendering')
    for name,digest in receipt['scripts'].items():
        if not provenance.accepted(name,digest):
            raise ValueError('Renderer dependency changed: '+name)
    paths, pixels, hashes = {}, {}, {}
    for layer,(facings,length) in LAYERS.items():
        paths[layer] = [ART/'frames'/layer/f'{i:03d}.png' for i in range(facings*length)]
        if set(paths[layer]) != set((ART/'frames'/layer).glob('*.png')):
            raise ValueError('Incomplete or unexpected frames: '+layer)
        pixels[layer] = []
        for path in paths[layer]:
            data,bounds = rgba(path,256)
            pixels[layer].append(data)
            hashes[str(path.relative_to(ART))] = {'sha256':sha(path),'rgba_sha256':hashlib.sha256(data).hexdigest(),'bounds':bounds}
    for damaged in ('','damaged-'):
        if len(set(pixels[damaged+'idle'])) != 4:
            raise ValueError('Frozen operating loop')
        if len(set(pixels[damaged+'turret'])) != 32:
            raise ValueError('Duplicate turret facings')
        for f in range(32):
            sequence = pixels[damaged+'recoil'][f*4:f*4+4]
            if sequence[0] != pixels[damaged+'turret'][f] or sequence[-1] != sequence[0]:
                raise ValueError('Recoil endpoint mismatch')
            if len(set(sequence)) < 3:
                raise ValueError('Frozen firing motion')
    if len(set(pixels['make'])) != 5:
        raise ValueError('Frozen construction')
    if any(a==b for a,b in zip(pixels['turret'],pixels['damaged-turret'])):
        raise ValueError('Missing damaged turret state')
    def endpoint_pixels(directory):
        endpoint = Path(directory)/'endpoint.png'
        run('magick',paths['idle'][0],paths['turret'][0],'-compose','over','-composite','PNG32:'+str(endpoint))
        return endpoint, rgba(endpoint,256)[0]
    def expected(layer,endpoint):
        return pixels[layer][:-1]+[endpoint] if layer=='make' else pixels[layer]
    if args.validate_only:
        # Also decode the committed sheets and compare every cell with its source frame.
        with tempfile.TemporaryDirectory(prefix='gatewatch-validate-') as temporary:
            _, endpoint = endpoint_pixels(temporary)
            for layer in LAYERS:
                cells_match(ART/(layer+'.png'),expected(layer,endpoint),min(8,len(paths[layer])))
        print('Validated 333 frames, 32 facings, operating/recoil loops, damage states and packed cells.');return
    env = dict(os.environ,ENGINE_DIR=str(ROOT))
    sequences = ['# Generated by tools/pack_emplacement.py; preserve full canvases.', 'fc-gatewatch:']
    with tempfile.TemporaryDirectory(prefix='gatewatch-pack-',dir=ART) as temporary:
        stage = Path(temporary)
        # Separate layers have different shadow occlusion from a single scene.
        # Construct the final make frame from the EXACT idle layers shown at the
        # completion tick (engine facing 512 corresponds to source facing zero).
        endpoint, endpoint_rgba = endpoint_pixels(stage)
        for layer,(facings,length) in LAYERS.items():
            frames = list(paths[layer])
            if layer == 'make':frames[-1] = endpoint
            output = stage/(layer+'.png')
            run('magick','montage',*frames,'-background','none','-tile',f'{min(8,len(frames))}x',
                '-geometry','256x256+0+0','PNG32:'+str(output))
            output.with_suffix('.yaml').write_text(f'FrameSize: 256,256\nFrameAmount: {len(frames)}\n')
            run(args.dotnet,ROOT/'bin/OpenRA.Utility.dll','pvphit','--png-sheet-import',output,env=env,cwd=ROOT)
            metadata(output,len(frames))
            cells_match(output,expected(layer,endpoint_rgba),min(8,len(frames)))
            sequences += [f'\t{layer}:',f'\t\tFilename: pvphit|art/emplacements/gatewatch-runtime/{layer}.png',
                          '\t\tScale: 0.5','\t\tOffset: 0,-14',f'\t\tLength: {length}',
                          f'\t\tTick: {400 if layer=="make" else 80}']
            if facings > 1:
                order = [f*length+k for f in [*range(16,32),*range(16)] for k in range(length)]
                sequences += ['\t\tFacings: 32','\t\tUseClassicFacings: false',
                              '\t\tFrames: '+','.join(map(str,order))]
        # The final construction stage is retained separately for exact validation.
        run('magick',endpoint,'-trim','+repage','-resize','60x44','-gravity','center',
            '-background','#20272c','-extent','64x48','PNG32:'+str(stage/'icon.png'))
        sequences += ['\ticon:','\t\tFilename: pvphit|art/emplacements/gatewatch-runtime/icon.png',
                      '\tmuzzle:','\t\tFilename: pvphit|art/motion-effects/scout-muzzle.png',
                      '\t\tScale: 0.5','\t\tOffset: 0,0','\t\tLength: 6','\t\tTick: 40']
        # Stage every sheet and validate the engine metadata before replacing output.
        for path in stage.iterdir():
            if path.name != 'endpoint.png':shutil.copy2(path,ART/path.name)
        endpoint_hash = hashlib.sha256(rgba(endpoint,256)[0]).hexdigest()
    (MOD/'sequences/emplacement.yaml').write_text('\n'.join(sequences)+'\n')
    manifest = {'source':str(SOURCE.relative_to(MOD)),'source_sha256':sha(SOURCE),
                'renderer':receipt,'packer_sha256':sha(Path(__file__)),'frames':hashes,
                'sheets':{p.name:sha(p) for p in sorted(ART.glob('*.png')) if p.name in {l+'.png' for l in LAYERS}|{'icon.png'}},
                'contract':{'frame_size':[256,256],'scale':.5,'offset':[0,-14],'ortho_scale':9.8,
                            'facings':32,'engine_source_facings':[*range(16,32),*range(16)],
                            'operating_tick_ms':80,'recoil_tick_ms':80,'construction_tick_ms':400},
                'construction_endpoint':{'composition':'idle frame 0 + turret source facing 0',
                                         'engine_initial_facing':512,'rgba_sha256':endpoint_hash}}
    (ART/'export-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Packed 333 animation frames with an exact composited make endpoint and player-color icon.')


if __name__=='__main__':main()
