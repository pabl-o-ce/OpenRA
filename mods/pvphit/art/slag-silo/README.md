# Slag Silo — static design review (GitHub #28, step S)

Kiln Directorate storage building: `FC.SILO` / `fc-silo`, +3,000 slag storage (step R accepted 2026-12-29).
Offline review art only: nothing here is wired into gameplay.

- Source: `art/source/slag-silo/silo.blend`, built by `tools/silo_visuals.py`, which wraps the accepted
  `tools/flak_visuals.py` and `tools/army_gothic_parts.py` unchanged
- Frames: `frames/<intact|damaged>/NN.png` is fill level NN of 0-8; 256x256 RGBA, scale 0.5, offset (0,-14),
  ortho 9.8. Heroes: 768x768, ortho 6.6
- Footprint: `x` (1x1, tall sprite)
- Validation and boards: `tools/review_silo.py`

Look: a round riveted gunmetal drum with brass bands and a ceramic dome, four stepped corner buttresses, and
one tall pointed window as the fill gauge. Level 0 is a dark window with a faint ember line. Ownership comes
from the dome plate and the two enamel panels beside the gauge.

Rig: slag slices carry `fc_level` 1-8, the bright top lines `fc_surface` 1-8 and the ember `fc_ember`. Damage
never touches them, so the gauge reads the same when the building is damaged.

Reproduce:
```
ALSOFT_DRIVERS=null blender --background --factory-startup --python tools/silo_visuals.py -- render --mode review
ALSOFT_DRIVERS=null blender --background --factory-startup --python tools/silo_visuals.py -- render --mode verify --output .work/<new dir>
python3 tools/review_silo.py --verification-dir .work/<dir> --baseline <baseline.json> [--intentional ...]
```
