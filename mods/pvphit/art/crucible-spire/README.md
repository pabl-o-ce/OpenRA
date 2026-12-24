# Crucible Spire — static design review (GitHub #22, step S)

Kiln Directorate heavy ground defense: `FC.SPIRE` / `fc-spire`. A turretless anti-armor induction
tower at Tesla-coil tier (owner decision 2026-12-24, step R). Offline review art only: nothing here
is wired into gameplay.

- Source: `art/source/crucible-spire/spire.blend` (built by `tools/spire_visuals.py`, which wraps the
  accepted `tools/flak_visuals.py` plus `tools/army_gothic_parts.py` / `army_gothic_parts_b.py`)
- Frames: 256x256 RGBA, scale 0.5, offset (0,-14), ortho 9.8; one view (no turret)
- Heroes: 768x768, ortho 6.6
- Validation and boards: `tools/review_spire.py` (receipt, hashes, alpha margins, damage change,
  induction glow, mask-only recolour, byte-identical saved-source reproduction, preservation)

Look: Flak Stack family footing with corner fins, tapered two-stage ceramic tower, buttresses,
three cyan induction lancets, iron crown cage around a cyan induction core with coil rings,
four arc prongs and an emitter spire. Ownership comes from the front banner and the bands under
the crown. Amber work lamps, oxide heat shields, a coolant riser, a ladder, and a rear power
feeder cabinet with the kiln emblem.

The glowing parts (core, lancet glass, emitter bead) carry `fc_glow`, so step A can drive the
charge animation from emission strength.

Reproduce:
```
ALSOFT_DRIVERS=null blender --background --factory-startup --python tools/spire_visuals.py -- render --mode review
ALSOFT_DRIVERS=null blender --background --factory-startup --python tools/spire_visuals.py -- render --mode verify --output .work/<dir>
python3 tools/review_spire.py --verification-dir .work/<dir> --baseline <baseline.json> [--intentional ...]
```
