"""Render the 32-facing Sagger Troop Carrier runtime frames from the A-accepted animated source (#25, step P).

Blender CLI only (never against a live session):
  ALSOFT_DRIVERS=null blender --background --factory-startup \
    --python mods/pvphit/tools/sagger_runtime_render.py -- --output NEW_DIR

Animation accepted by the owner 2026-12-24 (GitHub #25, gate A). tools/flue_runtime_render.py is loaded
unchanged and driven through its module globals: load() returns the Sagger-patched animation host from
tools/sagger_animation.py, and PASSES lists the Sagger layers:
  body/  turret hidden: move (frames 1-8), body (frame 0), ramp (frames 11-14; steps 1-4 of A's body layer)
  full/  turret visible: rest (icon and accepted-art check), turret, wreck (frame 14, ramp hanging open)
"""
from pathlib import Path
import importlib.util

HERE = Path(__file__).resolve().parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


host = _load('flue_runtime_render_saggerhost', HERE / 'flue_runtime_render.py')
sagger = _load('sagger_runtime_animation', HERE / 'sagger_animation.py')
sagger.a.RENDERERS = sagger.a.RENDERERS + (Path(__file__),)
host.load = lambda name, path: sagger.a
host.PASSES = {'body': {'move': tuple(range(1, 9)), 'body': (0,), 'ramp': sagger.RAMP_FRAMES},
               'full': {'rest': (0,), 'turret': (0,), 'wreck': (14,)}}


if __name__ == '__main__':
    host.main()
