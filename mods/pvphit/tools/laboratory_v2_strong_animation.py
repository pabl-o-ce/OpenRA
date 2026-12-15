"""Induction Laboratory v2, stronger motion (owner request 2026-12-15): the accepted
tools/laboratory_v2_animation.py (and through it tools/laboratory_animation.py), loaded
unchanged, with only the motion globals raised.

The owner found the v2 Lab motion too weak at native size (idle < 1 px change, active
3-25 px outside the peak steps 7-10). This wrapper keeps the layers, timings, step
windows and construction, and raises:
- field bands: brighter (emission 3.2 -> FIELD_EMISSION), the travelling charge at
  full power and its neighbours at half, a higher peak, and bands that swell past the
  rings as their power rises (FIELD_BULGE);
- shield fin lean: LEAN_GAIN x the accepted angles;
- seam and slit glow: GLOW_GAIN x the accepted excursion above 1;
- idle breathing: IDLE_GAIN x the accepted pulse, and the field bands hum faintly
  through both idle loops (IDLE_HUM peak power; sputtering when damaged).
The review rules still hold: field only at active steps 1-10, rest at the cycle
endpoints, at least 4 distinct idle frames.

Blender CLI: --background --factory-startup --python this_file -- prepare --source NEW.blend
             --background --factory-startup --python this_file -- render --source SRC --output NEW_DIR [--samples]
Both need an explicit --source: the draft never touches the accepted v2 source or art.
"""
from pathlib import Path
import argparse
import importlib.util
import json
import sys

import bpy

HERE = Path(__file__).resolve().parent

FIELD_EMISSION = 7.0
FIELD_BULGE = .05  # band radius grows by this much per unit of power
LEAN_GAIN = 2.2
GLOW_GAIN = 2.2
IDLE_GAIN = 2.5
IDLE_HUM = .4  # peak field-band power in the idle loops

spec = importlib.util.spec_from_file_location('laboratory_v2_animation_strong', HERE / 'laboratory_v2_animation.py')
v2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v2)
a = v2.a


def gain(values, k):
    return tuple(round(1 + (v - 1) * k, 4) for v in values)


a.SEAMS = tuple(gain(row, GLOW_GAIN) for row in a.SEAMS)
a.SLIT = gain(a.SLIT, GLOW_GAIN)
a.LEAN = tuple(round(v * LEAN_GAIN, 4) for v in a.LEAN)
BREATH = a.IDLE_PULSE  # accepted 0..1 pulse, 0 at idle step 0
a.IDLE_PULSE = tuple(v * IDLE_GAIN for v in a.IDLE_PULSE)
# The bands also hum faintly in idle; the host renders effects only in EFFECT_LAYERS.
a.EFFECT_LAYERS = a.EFFECT_LAYERS + ('idle', 'damaged-idle')
# Travelling charge (steps 1-6): head at full power, neighbours at half; then a stronger
# all-band peak (steps 7-10). Zero at 0 and 11-15, as the reviewer requires.
PEAK = (0, 0, 0, 0, 0, 0, 0, 1.6, 1.2, 1.4, .7, 0, 0, 0, 0, 0)
a.FIELD = PEAK
a.FIELD_BANDS = tuple(tuple(PEAK[k] if k >= 7 else
                            (1.0 if k == 2 + i else .5 if abs(k - 2 - i) == 1 else 0) for k in range(16))
                      for i in range(4))
a.FIELD_DAMAGED_FRONT = tuple(v * 1.6 for v in a.FIELD_DAMAGED_FRONT)

_studio = a.studio


def studio():
    b = _studio()
    material = b.material

    def stronger(name, color, metal=0, rough=.65, wear=False, emission=0):
        m = material(name, color, metal, rough, wear, FIELD_EMISSION if name == 'Laboratory field band' else emission)
        if name == 'Laboratory field band':
            # Like the host's seams: keep the animated emitter out of light sampling so the
            # bands switching on do not reshuffle render noise across the whole sprite.
            m.cycles.emission_sampling = 'NONE'
        return m
    b.material = stronger
    return b


a.studio = studio
_keys = a.keys


def keys(o, frame, location=None, rotation=None, scale=None):
    # Idle hum: the host keys the bands off through both idle loops (frames 1-8, 61-68);
    # give them a faint breathing glow instead, steady when intact, sputtering when damaged.
    if scale is not None and o.get('fc_control') == 'Field bands':
        for start, damaged in ((1, False), (61, True)):
            if start <= frame < start + 8:
                k = frame - start
                power = IDLE_HUM * BREATH[k] * (a.FLICKER[k] if damaged else 1)
                scale = (.47 * bool(power), .47 * bool(power), .10 * power)
    # Field bands are keyed as (.47, .47, .10 * power) by the host; swell the radius with power.
    if scale is not None and o.get('fc_control') == 'Field bands' and scale[0]:
        power = scale[2] / .10
        radius = .47 + FIELD_BULGE * power
        scale = (radius, radius, scale[2])
    return _keys(o, frame, location, rotation, scale)


a.keys = keys
SCRIPTS = v2.SCRIPTS + (Path(__file__),)


def sidecar(output):
    output = Path(output).resolve()
    doc = {'v2_scripts': {p.name: v2.sha(p) for p in SCRIPTS},
           'render_status_sha256': v2.sha(output / 'render-status.json'),
           'animated_source_sha256': v2.sha(a.SOURCE), 'static_source_sha256': v2.sha(a.STATIC),
           'make_groups_added': {g: sorted(n) for g, n in v2.V2_GROUPS.items()},
           'motion_gains': {'field_emission': FIELD_EMISSION, 'field_bulge': FIELD_BULGE,
                            'lean': LEAN_GAIN, 'glow': GLOW_GAIN, 'idle': IDLE_GAIN,
                            'idle_hum': IDLE_HUM}}
    (output / 'v2-status.json').write_text(json.dumps(doc, indent=2) + '\n')
    return doc


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'render'))
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--samples', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    a.SOURCE = args.source.resolve()
    bpy.app.driver_namespace['fc_laboratory_v2_strong_animation_cli'] = sys.modules[__name__]
    if args.command == 'prepare':
        print(json.dumps(a.prepare_source()))
    else:
        if args.output is None:
            raise SystemExit('render needs --output')
        a.load_source()
        state = a.start_render(args.output.resolve(), args.samples, asynchronous=False)
        if not args.samples:
            sidecar(args.output)
        print(json.dumps({k: state[k] for k in ('done', 'total', 'error')}))
