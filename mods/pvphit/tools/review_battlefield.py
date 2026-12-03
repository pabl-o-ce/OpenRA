"""Capture the combined roster on a private copy of Pressure Station Nine at native zoom.

Only the private fixture and evidence outputs are written. Live art, rules and
maps are never edited. This is a presentation review, not the environment lab.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

from check_slag import close_window
from pack_slag import sha

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[1]
MAP = 'foundry-battlefield-art-review'


def fixture(destination):
    source = MOD / 'maps/pressure-station-nine'
    destination.mkdir(parents=True, exist_ok=False)
    shutil.copy2(source / 'map.bin', destination / 'map.bin')
    text = (source / 'map.yaml').read_text()
    header = text.split('Players:')[0].replace('Pressure Station Nine', 'Pressure Station Nine — Art Review')
    header = header.replace('Visibility: Lobby', 'Visibility: MissionSelector')
    players = (MOD / 'maps/foundry-visual-yard/map.yaml').read_text().split('Players:')[1].split('Actors:')[0]
    original_actors = text.split('Actors:')[1].split('\nRules:')[0]
    added = []
    def actor(name, kind, owner, x, y, extra=''):
        added.append(f'\t{name}: fc.{kind}\n\t\tOwner: {owner}\n\t\tLocation: {x},{y}\n'+extra)
    for side, owner, positions in (
        ('West', 'Tester', [(13,47), (17,45), (20,42), (13,51), (24,46)]),
        ('East', 'Blue', [(82,47), (79,45), (75,42), (82,51), (72,46)])):
        for kind, (x, y) in zip(('hq','generator','processor','factory','gatewatch'), positions):
            actor(side+kind.title(), kind, owner, x, y)
        actor(side+'Tank', 'tank', owner, 27 if side=='West' else 70, 50, '\t\tFacing: 384\n')
        actor(side+'Scout', 'scout', owner, 25 if side=='West' else 72, 49, '\t\tFacing: 384\n')
        actor(side+'Siege', 'siege', owner, 28 if side=='West' else 69, 47, '\t\tFacing: 384\n')
    actor('NorthScout', 'scout', 'Tester', 45, 20)
    actor('SouthScout', 'scout', 'Blue', 53, 79)
    for col, owner in enumerate(('Tester','Blue','Yellow','Purple')):
        for row, kind in enumerate(('tank','scout','siege')):
            actor(f'Center{col}_{row}', kind, owner, 43+col*4, 44+row*3,
                  f'\t\tFacing: {256+col*128}\n'+('\t\tDeployState: Deployed\n' if kind=='siege' else ''))
    rules = '''
Rules: pvphit|rules/slice.yaml, pvphit|rules/environment.yaml
	World:
		-SpawnStartingUnits:
		-MapStartingLocations:
		LuaScript:
			Scripts: review.lua
		MissionData:
			Briefing: Private native-zoom presentation review. Camera and damage states are scripted; do not issue orders during capture.
	Player:
		-ConquestVictoryConditions:
		Shroud:
			FogCheckboxEnabled: false
			ExploredMapCheckboxEnabled: true
			FogCheckboxLocked: true
			ExploredMapCheckboxLocked: true
FluentMessages: pvphit|fluent/slice.ftl
Sequences: pvphit|sequences/environment.yaml
'''
    (destination / 'map.yaml').write_text(header+'Players:'+players+'Actors:'+original_actors+'\n'+''.join(added)+rules)
    shutil.copy2(MOD / 'tools/battlefield_review.lua', destination / 'review.lua')
    return {'original_map_bin_sha256': sha(source/'map.bin'), 'fixture_map_bin_sha256': sha(destination/'map.bin'),
            'original_map_yaml_sha256': sha(source/'map.yaml'), 'original_actor_block_preserved': True,
            'added_actors': len(added), 'terrain_and_resource_bytes_unchanged': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':145')
    parser.add_argument('--seconds', type=int, default=150)
    args = parser.parse_args()
    work = MOD / '.work' / ('battlefield-review-'+args.tag)
    work.mkdir(parents=True, exist_ok=False)
    support = work / 'support'
    provenance = fixture(support / 'maps/pvphit/{DEV_VERSION}' / MAP)
    (support / 'Content').symlink_to(MOD / '.work/support/Content')
    (support / 'settings.yaml').write_text('Player:\n\tName: Battlefield-Art-Review\nGame:\n\tViewportEdgeScroll: False\n\tMouseScroll: Disabled\nSound:\n\tMusicVolume: 0\nGraphics:\n\tMode: Windowed\n\tVSync: False\n\tWindowedSize: 1280,1000\n\tViewportDistance: Native\nServer:\n\tAdvertiseOnline: False\n')
    env = dict(os.environ, DISPLAY=args.display, LIBGL_ALWAYS_SOFTWARE='1', ALSOFT_DRIVERS='null',
               SDL_VIDEODRIVER='x11', LP_NUM_THREADS='2')
    env.pop('PVPHIT_MATCH_ID', None)
    children, handles, captures, seen = [], [], [], set()
    def launch(command, name):
        handle = open(work / (name+'.log'), 'w')
        handles.append(handle)
        child = subprocess.Popen(list(map(str,command)), cwd=ROOT, env=env, stdout=handle, stderr=subprocess.STDOUT)
        children.append(child)
        return child
    try:
        socket = Path('/tmp/.X11-unix/X'+args.display[1:])
        if socket.exists() or Path('/tmp/.X'+args.display[1:]+'-lock').exists():
            raise RuntimeError('Display occupied')
        display = launch(['Xvfb',args.display,'-screen','0','1280x1000x24','-nolisten','tcp'],'display')
        for _ in range(50):
            if display.poll() is not None:
                raise RuntimeError('Xvfb failed')
            if socket.exists():
                break
            time.sleep(.1)
        game = launch([MOD/'.work/dotnet/dotnet', ROOT/'bin/OpenRA.dll', 'Engine.EngineDir='+str(ROOT),
                       'Engine.SupportDir='+str(support), 'Game.Mod=pvphit', 'Launch.Map='+MAP,
                       'Graphics.ViewportDistance=Native', 'Graphics.CapFramerate=True', 'Graphics.MaxFramerate=30'],'game')
        launch(['ffmpeg','-n','-loglevel','error','-f','x11grab','-framerate','15','-video_size','1280x1000',
                '-i',args.display,'-t',str(args.seconds),'-c:v','libx264','-preset','ultrafast','-crf','20',work/'review.mkv'],'record')
        print(work,flush=True)
        start = time.monotonic()
        while time.monotonic()-start < args.seconds:
            log = (work/'game.log').read_text()
            if game.poll() is not None or any(s in log for s in ('FAILED:', 'Fatal Lua Error', 'Exception of type')):
                raise RuntimeError(log[-4000:])
            for line in log.splitlines():
                if 'BATTLEFIELD' not in line or line in seen:
                    continue
                seen.add(line)
                print(line,flush=True)
                if 'BATTLEFIELD CAPTURE:' in line:
                    name = line.split('BATTLEFIELD CAPTURE:',1)[1].strip()
                    time.sleep(.2)
                    subprocess.run(['magick','import','-window','root',str(work/(name+'.png'))],env=env,check=True)
                    captures.append({'name':name,'wall_seconds':round(time.monotonic()-start,3)})
            if 'BATTLEFIELD PASSED: review tour complete' in log:
                if len(captures) != 11:
                    raise RuntimeError('Expected eleven review captures')
                time.sleep(2)
                close_window(args.display)
                if game.wait(timeout=15) != 0:
                    raise RuntimeError('Game did not close cleanly')
                replay = next((support/'Replays').rglob('*.orarep'))
                metadata = subprocess.check_output([str(MOD/'.work/dotnet/dotnet'),str(ROOT/'bin/OpenRA.Utility.dll'),
                    'pvphit','--replay-metadata',str(replay)],cwd=ROOT,
                    env=dict(env,ENGINE_DIR=str(ROOT),XDG_CONFIG_HOME=str(MOD/'.work/config')))
                # Record the replay path repo-relative so evidence carries no local home path.
                metadata=metadata.replace(str(replay).encode(),str(replay.relative_to(ROOT)).encode())
                (work/'replay-metadata.txt').write_bytes(metadata)
                (work/'checks.json').write_text(json.dumps({'complete':True,'captures':captures,'fixture':provenance,
                    'replay_sha256':sha(replay),'tools':{n:sha(MOD/'tools'/n) for n in
                        ('review_battlefield.py','battlefield_review.lua','check_slag.py')},
                    'scope':'Scripted presentation review on a private map copy; not human match or Step 7 acceptance'},indent=2)+'\n')
                return
            time.sleep(.2)
        raise RuntimeError('Battlefield review timed out')
    except BaseException as error:
        (work/'failure.json').write_text(json.dumps({'error':str(error)},indent=2)+'\n')
        raise
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
        for handle in handles:
            handle.close()


if __name__ == '__main__':
    main()
