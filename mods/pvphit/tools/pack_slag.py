"""Validate and copy the reviewed slag density sheet; never regenerate other art."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess

import provenance

MOD = Path(__file__).resolve().parents[1]
REVIEW = MOD / 'art/resources/slag-review'
OUT = MOD / 'art/resources/slag-runtime'
COUNTS = [58, 115, 164, 184, 220, 255, 257, 270, 300, 320, 342, 348]
SEQUENCE = '''# Density states, not an animation. Preserve the ResourceRenderer mapping.
fc-slag:
	idle:
		Filename: pvphit|art/resources/slag-runtime/slag.png
		Length: 12
		Scale: 1
		Offset: 0,0
'''


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pixels(path, frame=None):
    args = ['magick', str(path)]
    if frame is not None:
        args += ['-crop', f'24x24+{24 * frame}+0', '+repage']
    return subprocess.check_output(args + ['-depth', '8', 'RGBA:-'])


def png_contract(path, width, frames=None):
    raw = path.read_bytes()
    if raw[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError(f'Not PNG: {path}')
    if struct.unpack('>2I5B', raw[16:29]) != (width, 24, 8, 6, 0, 0, 0):
        raise ValueError(f'Expected 8-bit RGBA {width}x24: {path}')
    offset, fields = 8, {}
    while offset < len(raw):
        size = struct.unpack('>I', raw[offset:offset + 4])[0]
        if raw[offset + 4:offset + 8] == b'tEXt':
            key, value = raw[offset + 8:offset + 8 + size].split(b'\0', 1)
            fields[key.decode()] = value.decode()
        offset += size + 12
    if frames is not None and (fields.get('FrameSize') != '24,24' or fields.get('FrameAmount') != str(frames)):
        raise ValueError(f'Missing engine metadata: {path}')


def validate():
    manifest = json.loads((REVIEW / 'export-manifest.json').read_text())
    source = MOD / 'art/source/resources/slag-layout.json'
    checks = [(source, manifest['source_sha256']),
              (MOD / 'art/effects/slag.png', manifest['original_sheet_sha256']),
              (REVIEW / 'slag.png', manifest['sheet_sha256'])]
    for path, digest in checks:
        if sha(path) != digest:
            raise ValueError(f'Review input changed: {path}')
    # Tools recorded at review time pass only unchanged or via tools/tool-revisions.json.
    tools = [('slag_visuals.py', manifest['renderer_sha256']), *manifest['helpers'].items()]
    for name, digest in tools:
        if not provenance.accepted(name, digest):
            raise ValueError(f'Review input changed: {MOD / "tools" / name}')
    if manifest['contract'] != {'frame_size': [24, 24], 'frames': 12, 'scale': 1, 'offset': [0, 0]}:
        raise ValueError('Review contract changed')
    if (REVIEW / 'slag.yaml').read_text() != 'FrameSize: 24,24\nFrameAmount: 12\n':
        raise ValueError('Sidecar changed')
    png_contract(REVIEW / 'slag.png', 288, 12)
    frames, previous = [], set()
    for i, count in enumerate(COUNTS):
        name = f'{i:02d}.png'
        path = REVIEW / 'frames' / name
        png_contract(path, 24)
        data = pixels(path)
        if hashlib.sha256(data).hexdigest() != manifest['frames'][name]['rgba_sha256']:
            raise ValueError(f'Review frame changed: {name}')
        if data != pixels(REVIEW / 'slag.png', i):
            raise ValueError(f'Sheet order/pixels differ: {name}')
        if data[3::4] != pixels(MOD / 'art/effects/slag.png', i)[3::4]:
            raise ValueError(f'Original alpha changed: {name}')
        coverage = {j for j, a in enumerate(data[3::4]) if a}
        if set(data[3::4]) != {0, 255} or len(coverage) != count or not previous <= coverage:
            raise ValueError(f'Density coverage changed: {name}')
        previous = coverage
        frames.append(data)
    if len(set(frames)) != 12:
        raise ValueError('Density frames are not distinct')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--validate-only', action='store_true')
    args = parser.parse_args()
    reviewed = validate()
    if not args.validate_only:
        OUT.mkdir(parents=True, exist_ok=True)
        for name in ('slag.png', 'slag.yaml'):
            shutil.copy2(REVIEW / name, OUT / name)
        sequence = MOD / 'sequences/slag.yaml'
        sequence.write_text(SEQUENCE)
        receipt = {
            'source': 'art/source/resources/slag-layout.json',
            'source_sha256': reviewed['source_sha256'],
            'review_manifest_sha256': sha(REVIEW / 'export-manifest.json'),
            'packer_sha256': sha(Path(__file__)),
            'sheet_sha256': sha(OUT / 'slag.png'),
            'sequence_sha256': sha(sequence),
            'contract': reviewed['contract'], 'frames': reviewed['frames'],
            'original_alpha_unchanged': True, 'sheet_byte_identical_to_review': True,
            'density_mapping': 'floor(11 * density / 12), density 1..12; no sprite at zero',
        }
        (OUT / 'export-manifest.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print('Validated twelve distinct 24x24 RGBA density frames, order, exact alpha and engine metadata.')


if __name__ == '__main__':
    main()
