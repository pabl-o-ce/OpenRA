#!/usr/bin/env python3
"""Stage only Furnace Covenant runtime data; never copy a developer support tree.

Art ships by reference only: an art/ PNG is staged when a shipped YAML names it as
pvphit|art/....png. Review boards, previews and offline frames are never staged, and
same-stem .yaml sidecars are not needed (the PNG loader reads embedded metadata).
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil

ROOT_FILES = ('mod.yaml', 'chrome.yaml', 'chrome-identity.yaml',
              'chrome-presentation.yaml', 'metrics.yaml')
DIRECTORIES = {'audio': {'.wav', '.yaml', '.json'},
               'chrome': {'.yaml'}, 'fluent': {'.ftl'}, 'rules': {'.yaml'},
               'sequences': {'.yaml'}, 'tilesets': {'.yaml'}, 'weapons': {'.yaml'}}
MAP_FILES = tuple('maps/pressure-station-nine/' + name for name in ('map.yaml', 'map.bin', 'map.png'))
ART_REFERENCE = re.compile(r'pvphit\|(art/[^\s,#]+?\.png)(?![^\s,#])')


def _check_regular(path, relative):
    if path.is_symlink():
        raise ValueError(f'Symlink is not runtime data: {relative}')


def art_references(source, yaml_files):
    """Map each pvphit|art/....png named by the given YAML files to its first referrer."""
    references = {}
    for path in yaml_files:
        if path.suffix != '.yaml' or not path.is_file():
            continue
        for line in path.read_text(errors='replace').splitlines():
            for match in ART_REFERENCE.finditer(line.split('#', 1)[0]):
                references.setdefault(match.group(1), path.relative_to(source))
    return dict(sorted(references.items()))


def inventory(source):
    selected = [source / name for name in ROOT_FILES]
    for name, extensions in DIRECTORIES.items():
        for path in sorted((source / name).rglob('*')):
            relative = path.relative_to(source)
            if 'source' in relative.parts or any(p.startswith('.') for p in relative.parts):
                continue
            if path.is_file() and path.suffix in extensions:
                _check_regular(path, relative)
                selected.append(path)
    selected.extend(source / name for name in MAP_FILES)
    yield from selected
    for reference, referrer in art_references(source, selected).items():
        parts = PurePosixPath(reference).parts
        if ('..' in parts or 'source' in parts or any(p.startswith('.') for p in parts)):
            raise ValueError(f'Art reference outside runtime art: {reference} (from {referrer})')
        path = source / reference
        _check_regular(path, reference)
        if not path.resolve().is_relative_to((source / 'art').resolve()):
            raise ValueError(f'Linked art directory is not runtime data: {reference}')
        if not path.is_file():
            raise ValueError(f'Referenced art missing: {reference} (from {referrer})')
        yield path


def write_manifest(destination):
    hashes = {str(p.relative_to(destination)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(destination.rglob('*'))
              if p.is_file() and p.name != 'runtime-files.json'}
    (destination / 'runtime-files.json').write_text(json.dumps(hashes, indent=2) + '\n')


def stage(source, destination):
    if destination.exists():
        raise ValueError('Destination must not exist; refusing to mix build contents')
    files = list(inventory(source))
    for path in files:
        if not path.is_file() or path.is_symlink():
            raise ValueError(f'Missing or linked runtime file: {path}')
    destination.mkdir(parents=True)
    for path in files:
        relative = path.relative_to(source)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    write_manifest(destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--manifest-only', action='store_true', help='Rehash staged data after version stamping')
    args = parser.parse_args()
    if args.manifest_only:
        write_manifest(args.destination)
    else:
        stage(args.source, args.destination)
