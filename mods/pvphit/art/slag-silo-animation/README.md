# Slag Silo — animation review (GitHub #28, step A)

`FC.SILO` / `fc-silo`. Offline review art only: nothing here is packed or wired.

| Layer | Frames | Tick | Look |
|---|---|---|---|
| `stages`, `damaged-stages` | 9 each | follows storage | fill levels 0-8, pixel-identical to step S |
| `make` | 12 | 100 ms | pad, buttresses, the drum rises, gauge window, the dome comes down, pipe and lamps, ember |

`make` ends on fill level 0; the engine then shows the current level. Selling plays `make` backwards.

- Source: `art/source/slag-silo/silo-animated.blend`, made from the accepted `silo.blend` by
  `tools/silo_animation.py`, which wraps the accepted `tools/flak_animation.py` unchanged
- Validation, boards and GIFs: `tools/review_silo_animation.py`

Reproduce:
```
ALSOFT_DRIVERS=null blender --background --factory-startup --python tools/silo_animation.py -- render --mode verify --output .work/<new dir>
python3 tools/review_silo_animation.py --verification-dir .work/<dir> --baseline <baseline.json> [--intentional ...]
```
