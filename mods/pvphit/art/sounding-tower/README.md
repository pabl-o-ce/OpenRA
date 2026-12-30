# Sounding Tower — static design review (GitHub #29, step S)

Kiln Directorate radar building: `FC.SOUNDER` / `fc-sounder`, minimap and mid-tier (step R accepted 2026-12-29).
Offline review art only: nothing here is wired into gameplay.

- Source: `art/source/sounding-tower/sounder.blend`, built by `tools/sounder_visuals.py`, which wraps the accepted
  `tools/flak_visuals.py` and `tools/army_gothic_parts.py` unchanged
- Frames: `frames/<intact|damaged>/NN.png` is head facing NN of 32 (11.25 degrees each); 256x256 RGBA, scale 0.5,
  offset (0,-14), ortho 9.8. Heroes: 768x768, ortho 6.6
- Footprint: `xx xx`
- Validation and boards: `tools/review_sounder.py`

Look (second design; the first, a bell tower with two horns, was rejected): a steep stone monolith with layered
flanks, iron fins and one long glowing slit. Three bronze jaws open around a glowing needle on the turning mount.
Monumental desert-epic mood, original shapes only. The stone is slightly warmer than the family's grey ceramic. No
cyan. Ownership comes from the two long banners, the crown band and the plates on the backs of the jaws.

Rig: every head part hangs from the `fc_root='turret'` anchor and turns about its vertical axis; `fc_layer_part`
names the layer (`turret` or `base`). Damage never touches the bearing, mount or needle, so the head still turns.

Reproduce:
```
ALSOFT_DRIVERS=null blender --background --factory-startup --python tools/sounder_visuals.py -- render --mode review
ALSOFT_DRIVERS=null blender --background --factory-startup --python tools/sounder_visuals.py -- render --mode verify --output .work/<new dir>
python3 tools/review_sounder.py --verification-dir .work/<dir> --baseline <baseline.json> [--intentional ...]
```
