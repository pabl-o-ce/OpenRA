"""Create and run a private Kiln Warden infantry lab (production, costs, facings, damage, reload, range,
death art per damage type, crushing, Engineer capture and repair).

Only ignored .work fixtures are generated; existing maps, profiles and accounts are untouched.
Saves `--check-yaml` and `--check-missing-sprites` output into the run directory first.
Requires Xvfb/FFmpeg/ImageMagick. Pattern: check_gatewatch.py (no UI input needed here).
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


def fixture(path):
    path.mkdir(parents=True, exist_ok=False)
    size = 64; count = size*size
    tiles = b''.join(struct.pack('<HB', 60004 if 3 <= x <= 60 and 2 <= y <= 60 else 60000, 0)
                     for x in range(size) for y in range(size))
    (path/'map.bin').write_bytes(struct.pack('<BHHIII', 2, size, size, 17, 0, 17+count*3)+tiles+bytes(count*2))
    header = (MOD/'maps/foundry-visual-yard/map.yaml').read_text().split('Actors:')[0]
    header = header.replace('Industrial Visual Yard', 'Infantry Laboratory').replace('48,48', '64,64') \
                   .replace('1,1,46,46', '1,1,62,62')
    actors = []

    def add(name, kind, x, y, owner='Tester', extra=''):
        actors.append(f'\t{name}: {kind}\n\t\tOwner: {owner}\n\t\tLocation: {x},{y}\n'+extra)
    # 8 facings (north, then clockwise) per unit for the Tester, plus a Blue Trooper row for ownership.
    for row, (kind, owner) in enumerate((('trooper', 'Tester'), ('breacher', 'Tester'), ('engineer', 'Tester'),
                                         ('trooper', 'Blue'))):
        for i in range(8):
            add(f'Show{owner}{kind.title()}{i}', f'inflab.show-{kind}', 5+i*2, 3+row*2, owner,
                f'\t\tFacing: {(1024-i*128) % 1024}\n')
    add('HQ', 'fc.hq', 3, 40)
    add('Generator', 'fc.generator', 7, 40)
    add('Muster', 'fc.muster', 10, 40)
    add('Factory', 'fc.factory', 14, 40)
    rules = '''
Rules: pvphit|rules/slice.yaml
\tINFLAB.SHOW-TROOPER:
\t\tInherits: FC.TROOPER
\t\t-Buildable:
\t\tAutoTarget:
\t\t\tInitialStance: HoldFire
\t\tMapEditorData:
\t\t\tCategories: System
\tINFLAB.SHOW-BREACHER:
\t\tInherits: FC.BREACHER
\t\t-Buildable:
\t\tAutoTarget:
\t\t\tInitialStance: HoldFire
\t\tMapEditorData:
\t\t\tCategories: System
\tINFLAB.SHOW-ENGINEER:
\t\tInherits: FC.ENGINEER
\t\t-Buildable:
\t\tMapEditorData:
\t\t\tCategories: System
\tINFLAB.TARGET-NONE:
\t\tInherits: INFLAB.SHOW-TROOPER
\t\tHealth:
\t\t\tHP: 1000000
\tINFLAB.CRUSHEE:
\t\tInherits: INFLAB.SHOW-TROOPER
\t\tCrushable:
\t\t\tWarnProbability: 0
\tINFLAB.TARGET-LIGHT:
\t\tInherits: FC.SCOUT
\t\t-Buildable:
\t\tHealth:
\t\t\tHP: 1000000
\t\tAutoTarget:
\t\t\tInitialStance: HoldFire
\t\tMapEditorData:
\t\t\tCategories: System
\tINFLAB.TARGET-HEAVY:
\t\tInherits: INFLAB.TARGET-LIGHT
\t\tArmor:
\t\t\tType: Heavy
\tWorld:
\t\t-SpawnStartingUnits:
\t\t-MapStartingLocations:
\t\tLuaScript:
\t\t\tScripts: infantry.lua
\t\tMissionData:
\t\t\tBriefing: Kiln Warden infantry checks. Do not issue manual orders while the automated suite runs.
\tPlayer:
\t\t-ConquestVictoryConditions:
\t\tShroud:
\t\t\tFogCheckboxEnabled: false
\t\t\tExploredMapCheckboxEnabled: true
\t\t\tFogCheckboxLocked: true
\t\t\tExploredMapCheckboxLocked: true
FluentMessages: pvphit|fluent/slice.ftl
'''
    (path/'map.yaml').write_text(header+'Actors:\n'+''.join(actors)+rules)
    (path/'infantry.lua').write_text((MOD/'tools/infantry_lab.lua').read_text())


def utility_checks(work):
    env = dict(os.environ, ENGINE_DIR=str(ROOT), XDG_CONFIG_HOME=str(MOD/'.work/config'))
    for name, flag in (('yaml', '--check-yaml'), ('sprites', '--check-missing-sprites')):
        result = subprocess.run([str(MOD/'.work/dotnet/dotnet'), str(ROOT/'bin/OpenRA.Utility.dll'), 'pvphit', flag],
                                cwd=ROOT, env=env, capture_output=True, text=True)
        (work/f'{name}.log').write_text(result.stdout+result.stderr)
        if result.returncode != 0:
            raise RuntimeError(f'{flag} failed; see {work/(name+".log")}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':137')
    parser.add_argument('--seconds', type=int, default=420)
    args = parser.parse_args()
    work = MOD/'.work'/('infantry-lab-'+args.tag); work.mkdir(parents=True, exist_ok=False)
    utility_checks(work)
    breacher = (MOD/'rules/fc-infantry.yaml').read_text().split('FC.BREACHER:', 1)[1].split('\n\n', 1)[0]
    if '\t\tPrerequisites: ~fc.infantry, fc.factory, fc.lab\n' not in breacher:
        raise RuntimeError('FC.BREACHER must require ~fc.infantry, fc.factory and fc.lab (owner 2026-12-15)')
    support = work/'support'; maps = support/'maps/pvphit/{DEV_VERSION}'
    fixture(maps/'infantry-lab')
    (support/'Content').symlink_to(MOD/'.work/support/Content')
    (support/'settings.yaml').write_text('Player:\n\tName: Infantry-Review\nGame:\n\tViewportEdgeScroll: False\n\tMouseScroll: Disabled\nSound:\n\tMusicVolume: 0\nGraphics:\n\tMode: Windowed\n\tVSync: False\n\tWindowedSize: 1280,1000\n\tViewportDistance: Native\nServer:\n\tAdvertiseOnline: False\n')
    env = dict(os.environ, DISPLAY=args.display, LIBGL_ALWAYS_SOFTWARE='1', ALSOFT_DRIVERS='null',
               SDL_VIDEODRIVER='x11', LP_NUM_THREADS='2')
    env.pop('PVPHIT_MATCH_ID', None)
    processes = []; handles = []; seen = set(); captures = []
    try:
        socket = Path('/tmp/.X11-unix/X'+args.display[1:])
        if socket.exists(): raise RuntimeError('Display occupied')

        def launch(command, name):
            handle = open(work/(name+'.log'), 'w'); handles.append(handle)
            child = subprocess.Popen(list(map(str, command)), cwd=ROOT, env=env, stdout=handle, stderr=subprocess.STDOUT)
            processes.append(child); return child
        display = launch(['Xvfb', args.display, '-screen', '0', '1280x1000x24', '-nolisten', 'tcp'], 'display')
        for _ in range(50):
            if display.poll() is not None: raise RuntimeError('Xvfb failed')
            if socket.exists(): break
            time.sleep(.1)
        game = launch([MOD/'.work/dotnet/dotnet', ROOT/'bin/OpenRA.dll', 'Engine.EngineDir='+str(ROOT),
                       'Engine.SupportDir='+str(support), 'Game.Mod=pvphit', 'Launch.Map=infantry-lab',
                       'Graphics.ViewportDistance=Native', 'Graphics.CapFramerate=True', 'Graphics.MaxFramerate=30'], 'game')
        launch(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'x11grab', '-framerate', '15', '-video_size', '1280x1000',
                '-i', args.display, '-t', str(args.seconds), '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '20',
                work/'review.mkv'], 'record')
        print(str(work), flush=True)
        start = time.monotonic()
        while time.monotonic()-start < args.seconds:
            text = (work/'game.log').read_text()
            if game.poll() is not None or 'FAILED:' in text or 'Fatal Lua Error' in text or 'Exception of type' in text:
                raise RuntimeError(text[-5000:])
            for line in text.splitlines():
                if 'INFLAB' not in line or line in seen: continue
                seen.add(line); print(line, flush=True)
                if 'INFLAB CAPTURE:' in line:
                    name = line.split('INFLAB CAPTURE:', 1)[1].strip()
                    time.sleep(.1)
                    subprocess.run(['magick', 'import', '-window', 'root', str(work/(name+'.png'))], env=env, check=True)
                    captures.append({'name': name, 'wall_seconds': round(time.monotonic()-start, 3)})
            if 'INFLAB PASSED: suite complete' in text:
                (work/'checks.json').write_text(json.dumps({'complete': True, 'captures': captures,
                    'scope': 'Private Linux Xvfb lab; owner-accepted values (2026-12-03); no human balance or listening acceptance'},
                    indent=2)+'\n')
                return
            time.sleep(.2)
        raise RuntimeError('Infantry lab timed out')
    finally:
        for child in reversed(processes):
            if child.poll() is None:
                child.terminate()
                try: child.wait(timeout=10)
                except subprocess.TimeoutExpired: child.kill(); child.wait()
        for handle in handles: handle.close()


if __name__ == '__main__': main()
