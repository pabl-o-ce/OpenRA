# Sounding Tower animation (#29, step A)

Offline review art for `FC.SOUNDER` (`fc-sounder`). Nothing here is packed or wired.

Movement chosen by the owner on 2026-12-29 from rendered previews: **turn and listen**. The head makes a
quarter turn, then stops while the jaws twitch once. One full turn takes 8 seconds.

| Layer | Frames | Timing | Content |
|---|---|---|---|
| `idle` | 8 | 100 ms | tower without the head; the light runs up the slit |
| `damaged-idle` | 8 | 100 ms | the same with the broken wall; the lights flicker |
| `head` | 68 | 100 steps of 80 ms | jaws, needle and mount |
| `damaged-head` | 68 | 100 steps of 80 ms | the same with the broken jaw and an uneven turn |
| `waves` | 41 | 100 steps of 80 ms | sound rings around the head; picture 0 is empty |
| `damaged-waves` | 41 | 100 steps of 80 ms | one weak, flickering ring |
| `make` | 14 | 100 ms | construction, tower and head together; selling plays it backwards |

- The head plays its pictures in `head_order` (in `export-manifest.json`), because pauses repeat a picture.
  Step P copies this list and `waves_order` into the sequences' `Frames:`.
- The rings (owner choice: "rings around the tower") appear only while the head rests. `waves_order` is as long as
  `head_order`, and both layers must always be paused together. Without power the rings are hidden as well.
- The head stops when the tower has no power and is hidden during construction. All layers share one canvas
  (256 px, scale 0.5, offset 0,-14).
- Death is the shared vehicle and building explosion; there are no death frames.

Rebuild (command-line Blender only), from `mods/pvphit`:

    blender --background --factory-startup --python tools/sounder_animation.py -- render --mode sprites --part 0/3 --output PART0
    blender --background --factory-startup --python tools/sounder_animation.py -- merge --mode sprites --parts PART0 PART1 PART2 --output art/sounding-tower-animation
    python3 tools/review_sounder_animation.py --verification-dir VERIFY --baseline BASELINE/baseline.json

`merge` refuses parts that are incomplete, come from different sources, or do not cover every frame exactly once.
