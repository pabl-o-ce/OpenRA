import importlib.util
import hashlib
import json
import subprocess
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('runtime', Path(__file__).with_name('pvphit_runtime.py'))
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)


def write_tree(source, names, contents=None):
    for name in names:
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text((contents or {}).get(name, name))


class RuntimePackageTest(unittest.TestCase):
    def test_developer_files_and_unapproved_maps_never_ship(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source'
            write_tree(source, (*runtime.ROOT_FILES, 'art/ui/logo.png', 'audio/presentation/test.wav',
                                'maps/pressure-station-nine/map.yaml', 'maps/pressure-station-nine/map.bin',
                                'maps/pressure-station-nine/map.png', '.work/player.oraid',
                                'art/source/model.blend', 'maps/laboratory/map.yaml', 'docs/capture.mp4',
                                'audio/.private/key.json', 'tools/fixture.py'),
                       {'chrome.yaml': 'logos:\n\tImage: pvphit|art/ui/logo.png\n'})
            target = root / 'target'
            runtime.stage(source, target)
            actual = {str(p.relative_to(target)) for p in target.rglob('*') if p.is_file()}
            self.assertEqual(actual, set(runtime.ROOT_FILES) | {
                'art/ui/logo.png', 'audio/presentation/test.wav', 'runtime-files.json',
                'maps/pressure-station-nine/map.yaml', 'maps/pressure-station-nine/map.bin',
                'maps/pressure-station-nine/map.png'})
            with self.assertRaises(ValueError):
                runtime.stage(source, target)

    def test_only_referenced_art_ships(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source'
            write_tree(source, (*runtime.ROOT_FILES, *runtime.MAP_FILES, 'sequences/unit.yaml',
                                'art/unit/sheet.png', 'art/unit/sheet.yaml', 'art/unit/previews/board.png',
                                'art/unit/frames/00.png', 'art/unit/old.png', 'art/tiles/ground.png'),
                       {'sequences/unit.yaml': 'unit:\n\tidle:\n\t\tFilename: pvphit|art/unit/sheet.png\n'
                                               '\t# Filename: pvphit|art/unit/old.png\n',
                        'maps/pressure-station-nine/map.yaml': 'Images: pvphit|art/tiles/ground.png\n'})
            target = root / 'target'
            runtime.stage(source, target)
            art = {str(p.relative_to(target)) for p in (target / 'art').rglob('*') if p.is_file()}
            self.assertEqual(art, {'art/unit/sheet.png', 'art/tiles/ground.png'})

    def test_missing_referenced_art_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            write_tree(source, ('rules/unit.yaml',), {'rules/unit.yaml': 'Image: pvphit|art/gone.png\n'})
            with self.assertRaisesRegex(ValueError, 'Referenced art missing: art/gone.png'):
                list(runtime.inventory(source))

    def test_reference_escape_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            write_tree(source, ('tools/x.png', 'art/source/x.png', 'rules/unit.yaml'),
                       {'rules/unit.yaml': 'Image: pvphit|art/../tools/x.png\n'})
            with self.assertRaisesRegex(ValueError, 'outside runtime art'):
                list(runtime.inventory(source))
            (source / 'rules/unit.yaml').write_text('Image: pvphit|art/source/x.png\n')
            with self.assertRaisesRegex(ValueError, 'outside runtime art'):
                list(runtime.inventory(source))

    def test_shared_version_stamping_updates_runtime_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'mod.yaml'
            path.write_text('Metadata:\n\tVersion: {DEV_VERSION}\n')
            runtime.write_manifest(root)
            subprocess.run(['sh', '-c', '. "$1"; set_mod_version fc-local-test "$2"',
                            'stamp-test', str(Path(__file__).with_name('functions.sh').resolve()),
                            str(path)], check=True)
            hashes = json.loads((root / 'runtime-files.json').read_text())
            self.assertEqual(hashes['mod.yaml'], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertIn('fc-local-test', path.read_text())

    def test_symlinked_asset_is_rejected_before_copying(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source'
            write_tree(source, ('sequences/unit.yaml',),
                       {'sequences/unit.yaml': 'Filename: pvphit|art/secret.png\n'})
            (source / 'art').mkdir(parents=True)
            (source / 'art/secret.png').symlink_to('/etc/passwd')
            with self.assertRaisesRegex(ValueError, 'Symlink'):
                list(runtime.inventory(source))


if __name__ == '__main__':
    unittest.main()
