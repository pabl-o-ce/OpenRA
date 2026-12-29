# Dynamo Hall — static design review (GitHub #27, step S)

Kiln Directorate advanced generator: `FC.DYNAMO` / `fc-dynamo`, +200 power (step R accepted 2026-12-29).
Offline review art only: nothing here is wired into gameplay.

- Source: `art/source/dynamo-hall/dynamo.blend`, built by `tools/dynamo_visuals.py`, which wraps the
  accepted `tools/army_buildings_visuals.py` and `tools/army_gothic_parts.py` unchanged
- Frames: 256x256 RGBA, scale 0.5, offset (0,-14), ortho 9.8, one view; 640x640 hero
- Footprint: `xxx xxx ===`; the front row is a low, open apron
- Validation and boards: `tools/review_dynamo.py`

Look: an upright brass rotor in a cyan winding ring between two buttressed piers on the left, and a
pointed-vault machine hall with amber lancets and the kiln emblem on the right. Ownership comes from
the roof plates, the plinth band and the pier banner.

For step A: the wheel hangs from the `fc_root='rotor'` empty, spins about local Y and repeats every
60 degrees. Damage never touches it. The fixed winding segments carry `fc_glow` and `fc_coil` 0-11.

Reproduce:
```
ALSOFT_DRIVERS=null blender --background --factory-startup --python tools/dynamo_visuals.py -- render --output <new dir>
ALSOFT_DRIVERS=null blender --background --factory-startup --python tools/dynamo_visuals.py -- render --verify --output .work/<new dir>
python3 tools/review_dynamo.py --verification-dir .work/<dir> --baseline <baseline.json> [--intentional ...]
```
