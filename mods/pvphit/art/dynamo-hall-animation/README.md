# Dynamo Hall — animation review (GitHub #27, step A)

Offline review art for `FC.DYNAMO` / `fc-dynamo`; nothing here is packed or wired.

- Source: `art/source/dynamo-hall/dynamo-animated.blend`, made from the S-accepted `dynamo.blend` by
  `tools/dynamo_animation.py`, which wraps the accepted `tools/muster_animation.py` unchanged
- `idle`: 16 frames, 80 ms. The wheel turns 7.5 degrees per frame; three soft bands chase around the
  windings at the same speed with a constant total brightness.
- `damaged-idle`: 16 frames, 80 ms. Same average speed in uneven steps; windings and the right lamp
  flicker. Visual only: the building still supplies its full power.
- `make`: 12 frames, 160 ms. Ends on `idle` frame 0.
- Death: the shared `FCVehicleDeath` burst.
- Validation, boards and GIFs: `tools/review_dynamo_animation.py`

Reproduce:
```
ALSOFT_DRIVERS=null blender --background --factory-startup --python tools/dynamo_animation.py -- render --output .work/<new dir>
python3 tools/review_dynamo_animation.py --verification-dir .work/<dir> --baseline <baseline.json> [--intentional ...]
```
