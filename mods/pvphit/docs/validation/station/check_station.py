"""Run a private income-station art/capture lab; never regenerate existing maps."""
import argparse
import datetime
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import time

MOD=Path(__file__).resolve().parents[1]
ROOT=MOD.parents[1]


def fixture(path):
    path.mkdir(parents=True,exist_ok=False)
    size=48; count=size*size
    tiles=b''.join(struct.pack('<HB',60004 if 7<=x<=40 and (8<=y<=15 or 30<=y<=40) else 60000,0)
                   for x in range(size) for y in range(size))
    (path/'map.bin').write_bytes(struct.pack('<BHHIII',2,size,size,17,0,17+count*3)+tiles+bytes(count*2))
    header=(MOD/'maps/foundry-visual-yard/map.yaml').read_text().split('Actors:')[0]
    header=header.replace('Industrial Visual Yard','Pressure Meter Laboratory')
    actors=[]
    for row in range(2):
        for col,owner in enumerate(('Neutral','Tester','Blue','Yellow','Purple')):
            actors.append(f'\tDisplay{row}_{col}: fc.facility.display\n\t\tOwner: {owner}\n'
                          f'\t\tLocation: {10+col*6},{11+row*9}\n'+('\t\tHealth: 30\n' if row else ''))
    for name,x in (('North',18),('South',27)):
        actors.append(f'\t{name}: fc.facility\n\t\tOwner: Neutral\n\t\tLocation: {x},34\n')
    rules='''
Rules: pvphit|rules/slice.yaml
\tFC.FACILITY.DISPLAY:
\t\tInherits: FC.FACILITY
\t\t-CashTrickler:
\tWorld:
\t\t-SpawnStartingUnits:
\t\t-MapStartingLocations:
\t\tLuaScript:
\t\t\tScripts: station.lua
\t\tMissionData:
\t\t\tBriefing: Private station ownership, damage, capture and income checks. Do not issue orders while the checks run.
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
    shutil.copy2(MOD/'tools/station_lab.lua',path/'station.lua')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag',default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display',default=':138')
    parser.add_argument('--seconds',type=int,default=180)
    args=parser.parse_args()
    work=MOD/'.work'/('station-'+args.tag);work.mkdir(parents=True,exist_ok=False)
    support=work/'support';fixture(support/'maps/pvphit/{DEV_VERSION}/foundry-station-lab')
    (support/'Content').symlink_to(MOD/'.work/support/Content')
    (support/'settings.yaml').write_text('Player:\n\tName: Station-Review\nGame:\n\tViewportEdgeScroll: False\n\tMouseScroll: Disabled\nSound:\n\tMusicVolume: 0\nGraphics:\n\tMode: Windowed\n\tVSync: False\n\tWindowedSize: 1280,1000\n\tViewportDistance: Native\nServer:\n\tAdvertiseOnline: False\n')
    env=dict(os.environ,DISPLAY=args.display,LIBGL_ALWAYS_SOFTWARE='1',ALSOFT_DRIVERS='null',
             SDL_VIDEODRIVER='x11',LP_NUM_THREADS='2')
    env.pop('PVPHIT_MATCH_ID',None)
    children=[];handles=[];seen=set();captures=[]
    def launch(command,name):
        handle=open(work/(name+'.log'),'w');handles.append(handle)
        child=subprocess.Popen(list(map(str,command)),cwd=ROOT,env=env,stdout=handle,stderr=subprocess.STDOUT)
        children.append(child);return child
    try:
        socket=Path('/tmp/.X11-unix/X'+args.display[1:])
        if socket.exists():raise RuntimeError('Display occupied')
        display=launch(['Xvfb',args.display,'-screen','0','1280x1000x24','-nolisten','tcp'],'display')
        for _ in range(50):
            if display.poll() is not None:raise RuntimeError('Xvfb failed')
            if socket.exists():break
            time.sleep(.1)
        game=launch([MOD/'.work/dotnet/dotnet',ROOT/'bin/OpenRA.dll','Engine.EngineDir='+str(ROOT),
                     'Engine.SupportDir='+str(support),'Game.Mod=pvphit','Launch.Map=foundry-station-lab',
                     'Graphics.ViewportDistance=Native','Graphics.CapFramerate=True','Graphics.MaxFramerate=30'],'game')
        launch(['ffmpeg','-y','-loglevel','error','-f','x11grab','-framerate','15','-video_size','1280x1000',
                '-i',args.display,'-t',str(args.seconds),'-c:v','libx264','-preset','ultrafast','-crf','20',work/'review.mkv'],'record')
        print(work,flush=True);start=time.monotonic()
        while time.monotonic()-start<args.seconds:
            log=(work/'game.log').read_text()
            if game.poll() is not None or any(s in log for s in ('FAILED:','Fatal Lua Error','Exception of type')):
                raise RuntimeError(log[-5000:])
            for line in log.splitlines():
                if 'STATION' not in line or line in seen:continue
                seen.add(line);print(line,flush=True)
                if 'STATION CAPTURE:' in line:
                    name=line.split('STATION CAPTURE:',1)[1].strip()
                    time.sleep(.1)
                    subprocess.run(['magick','import','-window','root',str(work/(name+'.png'))],env=env,check=True)
                    captures.append({'name':name,'wall_seconds':round(time.monotonic()-start,3)})
            if 'STATION PASSED: suite complete' in log:
                (work/'checks.json').write_text(json.dumps({'complete':True,'captures':captures,
                    'scope':'Private Linux Xvfb lab; scripted capture orders, no human acceptance'},indent=2)+'\n')
                return
            time.sleep(.2)
        raise RuntimeError('Station lab timed out')
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
                try:child.wait(timeout=10)
                except subprocess.TimeoutExpired:child.kill();child.wait()
        for handle in handles:handle.close()


if __name__=='__main__':main()
