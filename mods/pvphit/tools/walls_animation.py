"""Kiln walls build-up (GitHub #23, step A): saved-source exporter. Offline frames only.

Blender CLI: --background --factory-startup --python this_file -- --wall baffle|fender
                 --mode review|verify [--output DIR]

tools/walls_visuals.py is loaded unchanged and the accepted art/source/walls/*.blend is rendered as it
is; this tool only hides the parts that are not built yet. Owner decisions 2026-12-28: every connection
shape rises in its own shape, course by course, 5 stages of 80 ms (0.4 s), intact only.

frames/make/SS-MM.png: stage SS (0-4), neighbour mask MM. Runtime frame index = stage * 16 + mask.
The ownership plates are the last thing added: they appear with the accepted `idle` frame.
"""
from pathlib import Path
import argparse
import importlib.util
import json
import sys
import traceback

import bpy

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
STAGES, TICK_MS = 5, 80

spec = importlib.util.spec_from_file_location('walls_visuals_animhost', HERE / 'walls_visuals.py')
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
f = w.f
RENDERERS = f.RENDERERS + (Path(__file__),)

# First stage (1-5) that shows a part; 6 = only in the finished frame. Tuples: (top height, stage) by part centre.
COURSE = ((.46, 2), (.82, 3), (9, 4))
PARTS = {
    'baffle': {'footing plate': 1, 'pillar footing': 1, 'firebrick': COURSE, 'mortar core': COURSE,
               'pillar brick': COURSE, 'pillar core': 2, 'pillar core top': 4, 'brass band': ((.8, 3), (9, 5)),
               'iron cap plate': 5, 'cap ridge': 5, 'pillar iron cap': 5, 'pillar cap crown': 5,
               'front plate keeper': 5, 'ownership plate': 6, 'front ownership plate': 6, 'light stand-in': 4},
    'fender': {'post foot': 1, 'outrigger foot': 1, 'post lower': 2, 'post upper': 3, 'outrigger brace': 2,
               'lower rail': 3, 'picket': 4, 'top rail': 4, 'rail bead': 4, 'post cap': 5, 'post brass collar': 4,
               'ownership plate': 6, 'front ownership plate': 6, 'light stand-in': 4},
}
CORE_TOP = {2: .46, 3: .82}         # the pillar core grows with its brick courses


def pose(mask, stage):
    w.pose(mask, 0)
    for o in f.SCENE.objects:
        if o.get('fc_comp') is None or o.hide_render:
            continue
        first = PARTS[w.WALL][o['fc_part']]
        if not isinstance(first, int):
            first = next(s for top, s in first if o.location.z < top)
        if stage < first:
            o.hide_render = True
        elif o['fc_part'] == 'mortar core' and stage < 5:
            o.location.z -= .05         # show the brick tops of an unfinished course, not the mortar
        elif o['fc_part'] == 'pillar core' and stage in CORE_TOP:
            bottom, height = o.location.z - .52, 1.04
            o.scale.z = (CORE_TOP[stage] - bottom) / height
            o.location.z = (CORE_TOP[stage] + bottom) / 2


def render(mode, output):
    s = f.SCENE
    output = w.e.isolated_output(mode, output, f.OUT)
    receipt = output / (mode + '-status.json')
    if receipt.exists():
        raise FileExistsError('Choose a fresh output directory; retained evidence is not overwritten')
    folder = output / 'frames/make'
    folder.mkdir(parents=True, exist_ok=True)
    state = dict(running=True, mode=mode, wall=w.WALL, done=0, total=STAGES * 16, error=None, outputs=[],
                 tick_ms=TICK_MS, source_sha256=f.sha(f.SOURCE), scripts={p.name: f.sha(p) for p in RENDERERS},
                 blender=bpy.app.version_string)
    bpy.context.window.scene = s
    s.render.resolution_x = s.render.resolution_y = w.CANVAS
    try:
        for stage in range(STAGES):
            for mask in range(16):
                pose(mask, stage + 1)
                path = folder / f'{stage:02d}-{mask:02d}.png'
                s.render.filepath = str(path)
                bpy.ops.render.render(write_still=True, scene=s.name)
                state['outputs'].append(str(path.relative_to(output)))
                state['done'] += 1
    except Exception:
        state['error'] = traceback.format_exc()
    state['running'] = False
    receipt.write_text(json.dumps(state, indent=2) + '\n')
    if state['error']:
        raise RuntimeError(state['error'])
    print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wall', choices=w.WALLS, required=True)
    parser.add_argument('--mode', choices=('review', 'verify'), required=True)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    w.WALL = args.wall
    f.SOURCE = (MOD / f'art/source/walls/{args.wall}.blend').resolve()
    f.OUT = MOD / 'art/walls-animation' / args.wall
    f.load_source()
    if f.SCENE.get('fc_wall') != args.wall:
        raise ValueError('Wrong wall source')
    render(args.mode, args.output)
