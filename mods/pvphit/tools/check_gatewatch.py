"""Create and run a private Gatewatch lab with paid UI placement and native captures.

Only ignored .work fixtures are generated. Existing maps, profiles, accounts and
the environment congestion fixture remain untouched. Requires Xvfb/XTest/FFmpeg.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import time

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[1]


def fixture(path, controls=False):
    path.mkdir(parents=True,exist_ok=False)
    size=64;count=size*size
    tiles=b''.join(struct.pack('<HB',60004 if 7<=x<=47 and 6<=y<=58 else 60000,0)
                   for x in range(size) for y in range(size))
    (path/'map.bin').write_bytes(struct.pack('<BHHIII',2,size,size,17,0,17+count*3)+tiles+bytes(count*2))
    header=(MOD/'maps/foundry-visual-yard/map.yaml').read_text().split('Actors:')[0]
    header=header.replace('Industrial Visual Yard','Gatewatch Laboratory').replace('48,48','64,64').replace('1,1,46,46','1,1,62,62')
    actors=[]
    def add(name,kind,x,y,owner='Tester',extra=''):
        actors.append(f'\t{name}: {kind}\n\t\tOwner: {owner}\n\t\tLocation: {x},{y}\n'+extra)
    for damaged in (False,True):
        for i in range(32):
            add(('Damaged' if damaged else 'Intact')+str(i),'fc.gatewatch.display',12+(i%8)*4,
                (28 if damaged else 8)+(i//8)*4,('Tester','Blue','Yellow','Purple')[(i%8)//2],
                f'\t\tTurretFacing: {i*32}\n'+('\t\tHealth: 30\n' if damaged else ''))
    add('HQ','fc.hq',10,48)
    add('Generator','fc.generator',17,48)
    rules='''
Rules: pvphit|rules/slice.yaml
\tFC.GATEWATCH.DISPLAY:
\t\tInherits: FC.GATEWATCH
\t\t-Buildable:
\t\tPower:
\t\t\tAmount: 0
\t\tAutoTarget:
\t\t\tInitialStance: HoldFire
\t\tMapEditorData:
\t\t\tCategories: System
\tFC.GATEWATCH.TARGET-LIGHT:
\t\tInherits: FC.SCOUT
\t\t-Buildable:
\t\tHealth:
\t\t\tHP: 1000000
\t\tAutoTarget:
\t\t\tInitialStance: HoldFire
\t\tMapEditorData:
\t\t\tCategories: System
\tFC.GATEWATCH.TARGET-HEAVY:
\t\tInherits: FC.GATEWATCH.TARGET-LIGHT
\t\tArmor:
\t\t\tType: Heavy
\tFC.GATEWATCH.TARGET-AIR:
\t\tInherits: FC.GATEWATCH.TARGET-LIGHT
\t\tTargetable:
\t\t\tTargetTypes: AirborneActor
\tWorld:
\t\t-SpawnStartingUnits:
\t\t-MapStartingLocations:
\t\tLuaScript:
\t\t\tScripts: gatewatch.lua
\t\tMissionData:
\t\t\tBriefing: Gatewatch native animation, paid placement, targeting, power, damage and sale checks. Do not issue manual orders while the automated suite runs.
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
    script=(MOD/'tools/gatewatch_lab.lua').read_text()
    (path/'gatewatch.lua').write_text(('TestControls = true\n' if controls else '')+script)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag',default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display',default=':136')
    parser.add_argument('--seconds',type=int,default=180)
    parser.add_argument('--icon-slot',type=int,default=1,help='Zero-based slot in the Defense tab (the Kiln Fender is 0)')
    parser.add_argument('--controls',action='store_true',help='Also test paid repair and manual power UI controls')
    args=parser.parse_args()
    work=MOD/'.work'/('gatewatch-'+args.tag);work.mkdir(parents=True,exist_ok=False)
    support=work/'support';maps=support/'maps/pvphit/{DEV_VERSION}'
    fixture(maps/'foundry-gatewatch-lab',args.controls)
    (support/'Content').symlink_to(MOD/'.work/support/Content')
    (support/'settings.yaml').write_text('Player:\n\tName: Gatewatch-Review\nGame:\n\tViewportEdgeScroll: False\n\tMouseScroll: Disabled\nSound:\n\tMusicVolume: 0\nGraphics:\n\tMode: Windowed\n\tVSync: False\n\tWindowedSize: 1280,1000\n\tViewportDistance: Native\nServer:\n\tAdvertiseOnline: False\n')
    env=dict(os.environ,DISPLAY=args.display,LIBGL_ALWAYS_SOFTWARE='1',ALSOFT_DRIVERS='null',
             SDL_VIDEODRIVER='x11',LP_NUM_THREADS='2')
    env.pop('PVPHIT_MATCH_ID',None)
    processes=[];handles=[];seen=set();captures=[]
    try:
        socket=Path('/tmp/.X11-unix/X'+args.display[1:])
        if socket.exists():raise RuntimeError('Display occupied')
        def launch(command,name):
            handle=open(work/(name+'.log'),'w');handles.append(handle)
            child=subprocess.Popen(list(map(str,command)),cwd=ROOT,env=env,stdout=handle,stderr=subprocess.STDOUT)
            processes.append(child);return child
        display=launch(['Xvfb',args.display,'-screen','0','1280x1000x24','-nolisten','tcp'],'display')
        for _ in range(50):
            if display.poll() is not None:raise RuntimeError('Xvfb failed')
            if socket.exists():break
            time.sleep(.1)
        game=launch([MOD/'.work/dotnet/dotnet',ROOT/'bin/OpenRA.dll','Engine.EngineDir='+str(ROOT),
                     'Engine.SupportDir='+str(support),'Game.Mod=pvphit','Launch.Map=foundry-gatewatch-lab',
                     'Graphics.ViewportDistance=Native','Graphics.CapFramerate=True','Graphics.MaxFramerate=30'],'game')
        launch(['ffmpeg','-y','-loglevel','error','-f','x11grab','-framerate','15','-video_size','1280x1000',
                '-i',args.display,'-t',str(args.seconds),'-c:v','libx264','-preset','ultrafast','-crf','20',work/'review.mkv'],'record')
        print(str(work),flush=True)
        start=time.monotonic()
        while time.monotonic()-start < args.seconds:
            text=(work/'game.log').read_text()
            if game.poll() is not None or 'FAILED:' in text or 'Fatal Lua Error' in text or 'Exception of type' in text:
                raise RuntimeError(text[-5000:])
            for line in text.splitlines():
                if 'GATEWATCH' not in line or line in seen:continue
                seen.add(line);print(line,flush=True)
                if 'GATEWATCH INPUT: place' in line:
                    slot=args.icon_slot
                    subprocess.run(['python3',str(MOD/'tools/yard_input.py'),
                                    'move,1050,358','click,1','wait,0.4',   # Defense tab
                                    f'move,{1100+(slot%3)*60},{320+(slot//3)*48}','click,1','wait,0.2',
                                    'move,628,488','wait,0.2','click,1','move,950,700'],env=env,check=True,stdout=subprocess.DEVNULL)
                if 'GATEWATCH INPUT: control-' in line:
                    action=line.split('GATEWATCH INPUT: control-',1)[1].strip()
                    if action not in ('repair-start','repair-stop','repair-resume','power-off','power-on'):
                        raise ValueError('Unknown control action: '+action)
                    key='c' if action.startswith('repair-') else 'x'
                    subprocess.run(['python3',str(MOD/'tools/yard_input.py'),
                                    'down,'+key,'up,'+key,'wait,0.2','move,628,488','click,1',
                                    'click,3','move,950,700'],env=env,check=True,stdout=subprocess.DEVNULL)
                if 'GATEWATCH CAPTURE:' in line:
                    name=line.split('GATEWATCH CAPTURE:',1)[1].strip()
                    time.sleep(.1)
                    subprocess.run(['magick','import','-window','root',str(work/(name+'.png'))],env=env,check=True)
                    captures.append({'name':name,'wall_seconds':round(time.monotonic()-start,3)})
            if 'GATEWATCH PASSED: suite complete' in text:
                (work/'checks.json').write_text(json.dumps({'complete':True,'controls':args.controls,'captures':captures,
                    'scope':'Private Linux Xvfb lab; no human balance or listening acceptance'},indent=2)+'\n')
                return
            time.sleep(.2)
        raise RuntimeError('Gatewatch lab timed out')
    finally:
        for child in reversed(processes):
            if child.poll() is None:
                child.terminate()
                try:child.wait(timeout=10)
                except subprocess.TimeoutExpired:child.kill();child.wait()
        for handle in handles:handle.close()


if __name__=='__main__':main()
