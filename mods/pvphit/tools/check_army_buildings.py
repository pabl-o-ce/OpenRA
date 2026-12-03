"""Create and run a private army-buildings lab (Muster Hall, Flak Stack, Lift Deck) with native captures.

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


def fixture(path):
    path.mkdir(parents=True,exist_ok=False)
    size=64;count=size*size
    tiles=b''.join(struct.pack('<HB',60004 if 7<=x<=47 and 6<=y<=58 else 60000,0)
                   for x in range(size) for y in range(size))
    (path/'map.bin').write_bytes(struct.pack('<BHHIII',2,size,size,17,0,17+count*3)+tiles+bytes(count*2))
    header=(MOD/'maps/foundry-visual-yard/map.yaml').read_text().split('Actors:')[0]
    header=header.replace('Industrial Visual Yard','Army Buildings Laboratory').replace('48,48','64,64').replace('1,1,46,46','1,1,62,62')
    actors=[]
    def add(name,kind,x,y,owner='Tester',extra=''):
        actors.append(f'\t{name}: {kind}\n\t\tOwner: {owner}\n\t\tLocation: {x},{y}\n'+extra)
    owners=('Blue','Yellow','Purple')
    for damaged,y in ((False,8),(True,22)):
        tag='Damaged' if damaged else 'Intact'
        health='\t\tHealth: 30\n' if damaged else ''
        for i,owner in enumerate(owners):
            add(f'{tag}Muster{i}','fc.muster',9+i*4,y,owner,health)
            add(f'{tag}Deck{i}','fc.liftdeck',22+i*3,y+1,owner,health)
        for i in range(8):
            add(f'{tag}Flak{i}','fc.army.flak-display',32+(i%4)*3,y+(i//4)*3,owners[i%3],
                f'\t\tTurretFacing: {i*128}\n'+health)
    add('HQ','fc.hq',10,48)
    add('Generator1','fc.generator',14,48)
    add('Generator2','fc.generator',14,51)
    add('Factory','fc.factory',10,52)
    add('TesterMuster','fc.muster',22,50)
    add('TesterDeck','fc.liftdeck',28,51)
    add('BlueGenerator','fc.generator',44,44,'Blue')
    add('YellowHQ','fc.hq',40,51,'Yellow')
    add('YellowGenerator','fc.generator',44,51,'Yellow')
    add('PurpleHQ','fc.hq',40,55,'Purple')
    add('PurpleGenerator','fc.generator',44,55,'Purple')
    add('PurpleFactory','fc.factory',36,55,'Purple')
    add('PurpleGenerator2','fc.generator',33,55,'Purple')
    rules='''
Rules: pvphit|rules/slice.yaml
\tFC.ARMY.FLAK-DISPLAY:
\t\tInherits: FC.FLAK
\t\t-Buildable:
\t\tPower:
\t\t\tAmount: 0
\t\tAutoTarget:
\t\t\tInitialStance: HoldFire
\t\tMapEditorData:
\t\t\tCategories: System
\tFC.ARMY.TARGET-GROUND:
\t\tInherits: FC.SCOUT
\t\t-Buildable:
\t\tHealth:
\t\t\tHP: 1000000
\t\tAutoTarget:
\t\t\tInitialStance: HoldFire
\t\tMapEditorData:
\t\t\tCategories: System
\tFC.ARMY.TARGET-AIR:
\t\tInherits: FC.ARMY.TARGET-GROUND
\t\tTargetable:
\t\t\tTargetTypes: AirborneActor
\tE1:
\t\tBuildable:
\t\t\tPrerequisites: fc.infantry
\tHELI:
\t\tBuildable:
\t\t\tPrerequisites: fc.aircraft
\t\tRearmable:
\t\t\tRearmActors: fc.liftdeck
\tWorld:
\t\t-SpawnStartingUnits:
\t\t-MapStartingLocations:
\t\tLuaScript:
\t\t\tScripts: armylab.lua
\t\tMissionData:
\t\t\tBriefing: Army-expansion buildings native animation, production, power, targeting and sale checks. Do not issue manual orders while the automated suite runs.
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
    (path/'armylab.lua').write_text((MOD/'tools/army_buildings_lab.lua').read_text())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag',default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display',default=':137')
    parser.add_argument('--seconds',type=int,default=320)
    args=parser.parse_args()
    work=MOD/'.work'/('army-buildings-'+args.tag);work.mkdir(parents=True,exist_ok=False)
    support=work/'support';maps=support/'maps/pvphit/{DEV_VERSION}'
    fixture(maps/'foundry-army-buildings-lab')
    (support/'Content').symlink_to(MOD/'.work/support/Content')
    (support/'settings.yaml').write_text('Player:\n\tName: ArmyBuildings-Review\nGame:\n\tViewportEdgeScroll: False\n\tMouseScroll: Disabled\nSound:\n\tMusicVolume: 0\nGraphics:\n\tMode: Windowed\n\tVSync: False\n\tWindowedSize: 1280,1000\n\tViewportDistance: Native\nServer:\n\tAdvertiseOnline: False\n')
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
                     'Engine.SupportDir='+str(support),'Game.Mod=pvphit','Launch.Map=foundry-army-buildings-lab',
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
                if 'ARMYLAB' not in line or line in seen:continue
                seen.add(line);print(line,flush=True)
                if 'ARMYLAB CAPTURE:' in line:
                    name=line.split('ARMYLAB CAPTURE:',1)[1].strip()
                    time.sleep(.1)
                    subprocess.run(['magick','import','-window','root',str(work/(name+'.png'))],env=env,check=True)
                    captures.append({'name':name,'wall_seconds':round(time.monotonic()-start,3)})
            if 'ARMYLAB PASSED: suite complete' in text:
                (work/'checks.json').write_text(json.dumps({'complete':True,'captures':captures,
                    'scope':'Private Linux Xvfb lab; no human balance or listening acceptance'},indent=2)+'\n')
                return
            time.sleep(.2)
        raise RuntimeError('Army buildings lab timed out')
    finally:
        for child in reversed(processes):
            if child.poll() is None:
                child.terminate()
                try:child.wait(timeout=10)
                except subprocess.TimeoutExpired:child.kill();child.wait()
        for handle in handles:handle.close()


if __name__=='__main__':main()
