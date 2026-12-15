"""Private in-engine lab for the packed Skimmer and Anvil sprites (offsets, overlays, muzzle).

Everything is generated under .work: the lab map loads sequences/fc-aircraft.yaml through its own
`Sequences:` field and defines lab-only AIRLAB.* actors inline, so mods/pvphit/mod.yaml, rules,
maps, profiles and accounts are untouched (owner decision 2026-12-03). The actors use the
proposed rotor/armament offsets from art/aircraft-runtime/<unit>/export-manifest.json and
placeholder weapons (FCScoutGun / FCInduction); none of it is a gameplay value. The lab slows the
muzzle animation (Tick 400, map-local) so screenshots can catch the flash.
Requires Xvfb/FFmpeg/ImageMagick. Pattern: tools/check_expansion_vehicles.py.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import struct
import subprocess
import time

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[1]
RUNTIME = MOD / 'art/aircraft-runtime'
WEAPONS = {'skimmer': 'FCScoutGun', 'anvil': 'FCInduction'}


def offsets(unit):
    return json.loads((RUNTIME / unit / 'export-manifest.json').read_text())['proposed_offsets']


def actor(unit):
    o = offsets(unit)
    lines = [f'\tAIRLAB.{unit.upper()}:', '\t\tInherits: ^Helicopter', '\t\t-SpawnActorOnDeath:', '\t\t-ClassicFacingBodyOrientation:',
             '\t\tBodyOrientation:', '\t\t\tCameraPitch: 120', '\t\tRenderSprites:', f'\t\t\tImage: fc-{unit}',
             '\t\tTooltip:', '\t\t\tName: actor-heli.name', '\t\tHealth:', '\t\t\tHP: 1000000',
             '\t\tAircraft:', '\t\t\tSpeed: 100', '\t\t\tTurnSpeed: 16',
             '\t\tArmament:', f'\t\t\tWeapon: {WEAPONS[unit]}',
             '\t\t\tLocalOffset: ' + ','.join(map(str, o['Armament LocalOffset'])), '\t\t\tMuzzleSequence: muzzle',
             '\t\tWithMuzzleOverlay:', '\t\tAttackAircraft:', '\t\t\tFacingTolerance: 8', '\t\t\tAttackType: Hover',
             '\t\t\tPersistentTargeting: true', '\t\tAutoTarget:', '\t\t\tInitialStance: HoldFire',
             '\t\tMapEditorData:', '\t\t\tCategories: System']
    for key, value in o.items():
        if key.startswith('WithIdleOverlay@'):
            name = key.split('@')[1].split()[0]
            for suffix, seq, cond in (('', 'rotor', 'airborne'), ('_GROUND', 'slow-rotor', '!airborne')):
                lines += [f'\t\tWithIdleOverlay@{name}{suffix}:', '\t\t\tOffset: ' + ','.join(map(str, value)),
                          f'\t\t\tSequence: {seq}', f'\t\t\tRequiresCondition: {cond}']
    return '\n'.join(lines) + '\n'


def fixture(path):
    path.mkdir(parents=True, exist_ok=False)
    size = 64; count = size*size
    tiles = b''.join(struct.pack('<HB', 60004 if 3 <= x <= 60 and 2 <= y <= 60 else 60000, 0)
                     for x in range(size) for y in range(size))
    (path/'map.bin').write_bytes(struct.pack('<BHHIII', 2, size, size, 17, 0, 17+count*3)+tiles+bytes(count*2))
    header = (MOD/'maps/foundry-visual-yard/map.yaml').read_text().split('Actors:')[0]
    header = header.replace('Industrial Visual Yard', 'Aircraft Sprite Laboratory').replace('48,48', '64,64') \
                   .replace('1,1,46,46', '1,1,62,62')
    rules = 'Rules: pvphit|rules/slice.yaml\n' + actor('skimmer') + actor('anvil') + '''\tAIRLAB.TARGET:
\t\tInherits: FC.SCOUT
\t\t-Buildable:
\t\tHealth:
\t\t\tHP: 1000000
\t\tAutoTarget:
\t\t\tInitialStance: HoldFire
\t\tMapEditorData:
\t\t\tCategories: System
\tWorld:
\t\t-SpawnStartingUnits:
\t\t-MapStartingLocations:
\t\tLuaScript:
\t\t\tScripts: aircraft-lab.lua
\t\tMissionData:
\t\t\tBriefing: Aircraft sprite lab. Do not issue orders while the automated suite runs.
\tPlayer:
\t\t-ConquestVictoryConditions:
\t\tShroud:
\t\t\tFogCheckboxEnabled: false
\t\t\tExploredMapCheckboxEnabled: true
\t\t\tFogCheckboxLocked: true
\t\t\tExploredMapCheckboxLocked: true
Sequences: pvphit|sequences/fc-aircraft.yaml
\tfc-skimmer:
\t\tmuzzle:
\t\t\tTick: 400
\tfc-anvil:
\t\tmuzzle:
\t\t\tTick: 400
FluentMessages: pvphit|fluent/slice.ftl
'''
    (path/'map.yaml').write_text(header + 'Actors:\n' + rules)
    (path/'aircraft-lab.lua').write_text((MOD/'tools/aircraft_lab.lua').read_text())


def run(work, map_name, fixture_fn, display, seconds, summary):
    """Generate the map with fixture_fn, play it under Xvfb, take AIRLAB captures, write checks.json."""
    mod_sha = subprocess.check_output(['sha256sum', str(MOD/'mod.yaml')]).split()[0]
    support = work/'support'; maps = support/'maps/pvphit/{DEV_VERSION}'
    fixture_fn(maps/map_name)
    (support/'Content').symlink_to(MOD/'.work/support/Content')
    (support/'settings.yaml').write_text('Player:\n\tName: Aircraft-Lab\nGame:\n\tViewportEdgeScroll: False\n\tMouseScroll: Disabled\nSound:\n\tMusicVolume: 0\nGraphics:\n\tMode: Windowed\n\tVSync: False\n\tWindowedSize: 1280,1000\n\tViewportDistance: Native\nServer:\n\tAdvertiseOnline: False\n')
    env = dict(os.environ, DISPLAY=display, LIBGL_ALWAYS_SOFTWARE='1', ALSOFT_DRIVERS='null',
               SDL_VIDEODRIVER='x11', LP_NUM_THREADS='2')
    env.pop('PVPHIT_MATCH_ID', None)
    processes = []; handles = []; seen = set(); captures = []; passed = []; notes = []
    try:
        socket = Path('/tmp/.X11-unix/X'+display[1:])
        if socket.exists(): raise RuntimeError('Display occupied')

        def launch(command, name):
            handle = open(work/(name+'.log'), 'w'); handles.append(handle)
            child = subprocess.Popen(list(map(str, command)), cwd=ROOT, env=env, stdout=handle, stderr=subprocess.STDOUT)
            processes.append(child); return child
        xvfb = launch(['Xvfb', display, '-screen', '0', '1280x1000x24', '-nolisten', 'tcp'], 'display')
        for _ in range(50):
            if xvfb.poll() is not None: raise RuntimeError('Xvfb failed')
            if socket.exists(): break
            time.sleep(.1)
        game = launch([MOD/'.work/dotnet/dotnet', ROOT/'bin/OpenRA.dll', 'Engine.EngineDir='+str(ROOT),
                       'Engine.SupportDir='+str(support), 'Game.Mod=pvphit', 'Launch.Map='+map_name,
                       'Graphics.ViewportDistance=Native', 'Graphics.CapFramerate=True', 'Graphics.MaxFramerate=30'], 'game')
        launch(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'x11grab', '-framerate', '15', '-video_size', '1280x1000',
                '-i', display, '-t', str(seconds), '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '20',
                work/'review.mkv'], 'record')
        print(str(work), flush=True)
        start = time.monotonic()
        while time.monotonic()-start < seconds:
            text = (work/'game.log').read_text()
            debug = support/'Logs/debug.log'
            if debug.exists() and 'Failed to load rules' in debug.read_text():
                raise RuntimeError(debug.read_text()[:3000])
            if game.poll() is not None or 'FAILED:' in text or 'Fatal Lua Error' in text or 'Exception of type' in text:
                raise RuntimeError(text[-5000:])
            for line in text.splitlines():
                if 'AIRLAB' not in line or line in seen: continue
                seen.add(line); print(line, flush=True)
                if 'AIRLAB PASSED:' in line: passed.append(line.split('AIRLAB PASSED:', 1)[1].strip())
                if 'AIRLAB NOTE:' in line: notes.append(line.split('AIRLAB NOTE:', 1)[1].strip())
                if 'AIRLAB INPUT:' in line:   # space-separated tools/yard_input.py actions (XTest)
                    actions = line.split('AIRLAB INPUT:', 1)[1].split()
                    subprocess.run(['python3', str(MOD/'tools/yard_input.py'), *actions], env=env, check=True,
                                   stdout=subprocess.DEVNULL)
                if 'AIRLAB CAPTURE:' in line:
                    name = line.split('AIRLAB CAPTURE:', 1)[1].strip()
                    subprocess.run(['magick', 'import', '-window', 'root', str(work/(name+'.png'))], env=env, check=True)
                    captures.append({'name': name, 'wall_seconds': round(time.monotonic()-start, 3)})
            if 'AIRLAB PASSED: suite complete' in text:
                if subprocess.check_output(['sha256sum', str(MOD/'mod.yaml')]).split()[0] != mod_sha:
                    raise RuntimeError('mod.yaml changed during the lab run (another session?)')
                (work/'checks.json').write_text(json.dumps({
                    'complete': True, 'passed': passed, 'notes': notes, 'captures': captures, **summary}, indent=2)+'\n')
                return
            time.sleep(.2)
        raise RuntimeError('Aircraft lab timed out')
    finally:
        for child in reversed(processes):
            if child.poll() is None:
                child.terminate()
                try: child.wait(timeout=10)
                except subprocess.TimeoutExpired: child.kill(); child.wait()
        for handle in handles: handle.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':141')
    parser.add_argument('--seconds', type=int, default=180)
    args = parser.parse_args()
    work = MOD/'.work'/('aircraft-lab-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    run(work, 'aircraft-lab', fixture, args.display, args.seconds, {
        'offsets': {u: offsets(u) for u in WEAPONS}, 'weapons_placeholder': WEAPONS,
        'scope': 'Private Linux Xvfb lab; lab-only actors and placeholder weapons; muzzle Tick 400 in the '
                 'lab map only'})


if __name__ == '__main__': main()
