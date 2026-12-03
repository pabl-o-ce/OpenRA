"""Isolated native slag display/harvesting labs; use --replay for identical-seed comparison.

--kind display only stages captures: its "SLAG PASSED: suite complete" is printed on a
timer and makes no in-game assertions. Its density pixels are asserted afterwards by
collect_slag_evidence.verify_strip(); a display run alone is not a pass.
"""
import argparse
import ctypes
import datetime
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import time

MOD = Path(__file__).resolve().parents[1]
ROOT = MOD.parents[1]


def close_window(display_name):
    """Send SDL's normal close request so the engine finalizes its replay footer."""
    x = ctypes.CDLL('libX11.so.6')
    ptr, ul = ctypes.c_void_p, ctypes.c_ulong
    class Message(ctypes.Structure):
        _fields_ = [('type', ctypes.c_int), ('serial', ul), ('send_event', ctypes.c_int),
                    ('display', ptr), ('window', ul), ('message_type', ul),
                    ('format', ctypes.c_int), ('data', ctypes.c_long * 5)]
    class Event(ctypes.Union):
        _fields_ = [('message', Message), ('pad', ctypes.c_long * 24)]
    x.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x.XOpenDisplay.restype = ptr
    x.XDefaultRootWindow.argtypes = [ptr]
    x.XDefaultRootWindow.restype = ul
    x.XQueryTree.argtypes = [ptr, ul, ctypes.POINTER(ul), ctypes.POINTER(ul),
                            ctypes.POINTER(ctypes.POINTER(ul)), ctypes.POINTER(ctypes.c_uint)]
    x.XFetchName.argtypes = [ptr, ul, ctypes.POINTER(ctypes.c_char_p)]
    x.XInternAtom.argtypes = [ptr, ctypes.c_char_p, ctypes.c_int]
    x.XInternAtom.restype = ul
    x.XSendEvent.argtypes = [ptr, ul, ctypes.c_int, ctypes.c_long, ctypes.POINTER(Event)]
    x.XFlush.argtypes = [ptr]
    x.XCloseDisplay.argtypes = [ptr]
    x.XFree.argtypes = [ptr]
    display = x.XOpenDisplay(display_name.encode())
    if not display:
        raise RuntimeError('Cannot open owned display for clean shutdown')
    root, parent, count = ul(), ul(), ctypes.c_uint()
    children = ctypes.POINTER(ul)()
    found = False
    try:
        x.XQueryTree(display, x.XDefaultRootWindow(display), ctypes.byref(root), ctypes.byref(parent),
                     ctypes.byref(children), ctypes.byref(count))
        for i in range(count.value):
            name = ctypes.c_char_p()
            x.XFetchName(display, children[i], ctypes.byref(name))
            is_game = name.value and b'Furnace' in name.value
            if name.value:
                x.XFree(name)
            if is_game:
                event = Event()
                event.message = Message(33, 0, 1, display, children[i],
                    x.XInternAtom(display, b'WM_PROTOCOLS', 0), 32,
                    (ctypes.c_long * 5)(x.XInternAtom(display, b'WM_DELETE_WINDOW', 0), 0, 0, 0, 0))
                x.XSendEvent(display, children[i], 0, 0, ctypes.byref(event))
                found = True
        x.XFlush(display)
    finally:
        if children:
            x.XFree(children)
        x.XCloseDisplay(display)
    if not found:
        raise RuntimeError('Owned game window not found for clean shutdown')


def fixture(path, kind):
    path.mkdir(parents=True, exist_ok=False)
    size = 72 if kind == 'display' else 48
    tiles, resources, actors = [], [], []
    for x in range(size):
        for y in range(size):
            concrete = (y >= 36 or y == 10) if kind == 'display' else y < 21
            tiles.append(struct.pack('<HB', 60004 if concrete else 60000, 0))
            density = 0
            if kind == 'display':
                if y in (8, 10) and x in range(12, 37, 2):
                    density = (x - 12) // 2  # includes an empty sample at x=12
                for offset in (0, 28):
                    for cy in (16, 20, 24, 28):
                        for cx in (12, 20, 28, 36):
                            if abs(x-cx) <= 2 and abs(y-cy-offset) <= 1:
                                density = 12
            elif 24 <= x <= 26 and 22 <= y <= 24:
                density = 12  # live neighbor recalculation gives 50 units total
            resources.append(bytes((1, density)) if density else bytes(2))
    count = size * size
    (path / 'map.bin').write_bytes(struct.pack('<BHHIII', 2, size, size, 17, 0, 17+count*3)
                                  + b''.join(tiles) + b''.join(resources))
    header = (MOD / 'maps/foundry-visual-yard/map.yaml').read_text().split('Actors:')[0]
    header = header.replace('Industrial Visual Yard', 'Slag ' + kind.title() + ' Laboratory')
    header = header.replace('MapSize: 48,48', f'MapSize: {size},{size}')
    header = header.replace('Bounds: 1,1,46,46', f'Bounds: 1,1,{size-2},{size-2}')
    if kind == 'display':
        for offset in (0, 28):
            for row, asset in enumerate(('hauler.display', 'scout', 'tank', 'siege')):
                for col, owner in enumerate(('Tester', 'Blue', 'Yellow', 'Purple')):
                    actors.append(f'\tSample{offset}_{row}_{col}: fc.{asset}\n\t\tOwner: {owner}\n'
                                  f'\t\tLocation: {12+col*8},{16+row*4+offset}\n\t\tFacing: 384\n')
        # Capture staging only: no assertions; pixels are verified by collect_slag_evidence.py.
        script = '''WorldLoaded = function()
    local function view(y) Camera.Position = Map.CenterOfCell(CPos.New(24,y)) end
    view(21)
    Trigger.AfterDelay(100, function() print('SLAG CAPTURE: density-and-ash') end)
    Trigger.AfterDelay(225, function() view(50) end)
    Trigger.AfterDelay(275, function() print('SLAG CAPTURE: concrete-ownership') end)
    Trigger.AfterDelay(400, function() print('SLAG PASSED: suite complete') end)
end
'''
    else:
        actors.append('\tProcessor: fc.processor\n\t\tOwner: Tester\n\t\tLocation: 19,16\n')
        script = (MOD / 'tools/slag_lab.lua').read_text()
    rules = '''
Rules: pvphit|rules/slice.yaml
	World:
		-SpawnStartingUnits:
		-MapStartingLocations:
		LuaScript:
			Scripts: slag.lua
		MissionData:
			Briefing: Private slag art laboratory. Do not issue orders while checks run.
	Player:
		-ConquestVictoryConditions:
		Shroud:
			FogCheckboxEnabled: false
			ExploredMapCheckboxEnabled: true
			FogCheckboxLocked: true
			ExploredMapCheckboxLocked: true
'''
    if kind == 'display':
        rules = rules.replace('\t\tLuaScript:', '\t\tResourceLayer:\n\t\t\tRecalculateResourceDensity: false\n\t\tLuaScript:')
        rules += '''	FC.HAULER.DISPLAY:
		Inherits: FC.HAULER
		-Buildable:
		-Harvester:
		-WithHarvestAnimation:
		-DockClientManager:
		-WithDockingAnimation:
'''
    (path / 'map.yaml').write_text(header + 'Actors:\n' + ''.join(actors) + rules
                                  + 'FluentMessages: pvphit|fluent/slice.ftl\n')
    (path / 'slag.lua').write_text(script)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', default=datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--display', default=':140')
    parser.add_argument('--kind', choices=('display', 'functional'), default='functional',
                        help='display: captures only, no in-game assertions (see collect_slag_evidence.py)')
    parser.add_argument('--seconds', type=int, default=150)
    parser.add_argument('--replay', type=Path)
    parser.add_argument('--fixture', type=Path, help='Exact retained fixture required with --replay')
    args = parser.parse_args()
    if args.replay and not args.fixture:
        parser.error('--replay requires --fixture')
    work = MOD / '.work' / ('slag-' + args.tag)
    work.mkdir(parents=True, exist_ok=False)
    support = work / 'support'
    map_name = 'foundry-slag-' + args.kind
    destination = support / 'maps/pvphit/{DEV_VERSION}' / map_name
    if args.fixture:
        shutil.copytree(args.fixture, destination)
    else:
        fixture(destination, args.kind)
    (support / 'Content').symlink_to(MOD / '.work/support/Content')
    (support / 'settings.yaml').write_text('Player:\n\tName: Slag-Review\nGame:\n\tViewportEdgeScroll: False\n\tMouseScroll: Disabled\nSound:\n\tMusicVolume: 0\nGraphics:\n\tMode: Windowed\n\tVSync: False\n\tWindowedSize: 1280,1000\n\tViewportDistance: Native\nServer:\n\tAdvertiseOnline: False\n')
    env = dict(os.environ, DISPLAY=args.display, LIBGL_ALWAYS_SOFTWARE='1', ALSOFT_DRIVERS='null',
               SDL_VIDEODRIVER='x11', LP_NUM_THREADS='2')
    env.pop('PVPHIT_MATCH_ID', None)
    children, handles, captures, seen = [], [], [], set()
    def launch(command, name):
        handle = open(work / (name + '.log'), 'w')
        handles.append(handle)
        child = subprocess.Popen(list(map(str, command)), cwd=ROOT, env=env, stdout=handle, stderr=subprocess.STDOUT)
        children.append(child)
        return child
    try:
        socket = Path('/tmp/.X11-unix/X' + args.display[1:])
        if socket.exists() or Path('/tmp/.X' + args.display[1:] + '-lock').exists():
            raise RuntimeError('Display occupied')
        display = launch(['Xvfb', args.display, '-screen', '0', '1280x1000x24', '-nolisten', 'tcp'], 'display')
        for _ in range(50):
            if display.poll() is not None:
                raise RuntimeError('Xvfb failed')
            if socket.exists():
                break
            time.sleep(.1)
        target = 'Launch.Replay=' + str(args.replay.resolve()) if args.replay else 'Launch.Map=' + map_name
        game = launch([MOD / '.work/dotnet/dotnet', ROOT / 'bin/OpenRA.dll', 'Engine.EngineDir=' + str(ROOT),
                       'Engine.SupportDir=' + str(support), 'Game.Mod=pvphit', target,
                       'Graphics.ViewportDistance=Native', 'Graphics.CapFramerate=True', 'Graphics.MaxFramerate=30'], 'game')
        launch(['ffmpeg', '-n', '-loglevel', 'error', '-f', 'x11grab', '-framerate', '15', '-video_size', '1280x1000',
                '-i', args.display, '-t', str(args.seconds), '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '20', work / 'review.mkv'], 'record')
        print(work, flush=True)
        start = time.monotonic()
        while time.monotonic() - start < args.seconds:
            log = (work / 'game.log').read_text()
            if game.poll() is not None or any(s in log for s in ('FAILED:', 'Fatal Lua Error', 'Exception of type', 'Out of sync')):
                raise RuntimeError(log[-4000:])
            for line in log.splitlines():
                if 'SLAG' not in line or 'SLAG TRACE:' in line or line in seen:
                    continue
                seen.add(line)
                print(line, flush=True)
                if 'SLAG CAPTURE:' in line:
                    name = line.split('SLAG CAPTURE:', 1)[1].strip()
                    time.sleep(.15)
                    subprocess.run(['magick', 'import', '-window', 'root', str(work / (name + '.png'))], env=env, check=True)
                    captures.append({'name': name, 'wall_seconds': round(time.monotonic() - start, 3)})
            if 'SLAG PASSED: suite complete' in log:
                traces = [line.split('SLAG TRACE:', 1)[1].strip() for line in log.splitlines() if 'SLAG TRACE:' in line]
                (work / 'trace.txt').write_text('\n'.join(traces) + '\n')
                # Let recording/network buffers advance beyond the final assertion.
                time.sleep(2)
                close_window(args.display)
                if game.wait(timeout=15) != 0:
                    raise RuntimeError('Game did not exit cleanly')
                if not args.replay:
                    replay = next((support / 'Replays').rglob('*.orarep'))
                    metadata = subprocess.check_output([str(MOD / '.work/dotnet/dotnet'),
                        str(ROOT / 'bin/OpenRA.Utility.dll'), 'pvphit', '--replay-metadata', str(replay)],
                        cwd=ROOT, env=dict(env, ENGINE_DIR=str(ROOT), XDG_CONFIG_HOME=str(MOD / '.work/config')))
                    (work / 'replay-metadata.txt').write_bytes(metadata)
                (work / 'checks.json').write_text(json.dumps({'complete': True, 'kind': args.kind,
                    'replay': str(args.replay) if args.replay else None, 'captures': captures,
                    'clean_game_exit': True, 'trace_ticks': len(traces),
                    'scope': 'Isolated Linux Xvfb/software rendering, null audio; no human acceptance'}, indent=2) + '\n')
                return
            time.sleep(.2)
        raise RuntimeError('Slag lab timed out')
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
