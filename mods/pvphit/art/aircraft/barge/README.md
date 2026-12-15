# Lift Barge: static design v2, winged VTOL dropship (Stage A, ACCEPTED)

Offline artwork study for `FC.BARGE`, the troop transport (about 5 infantry; twin chin guns added 2026-12-04). The
owner added it back to the roster on 2026-12-03. It is not in gameplay.

On 2026-12-04 the owner asked for a winged heavy dropship instead of the v1 four-fan box. It
still hovers and lands like the Skimmer and Anvil (VTOL). The reference image was a genre cue
only; the design is original and copies no model or insignia. v1 (art and source) is kept in
`.work/aircraft-barge-v1-superseded-20261204/`.

- Tool: `tools/barge_visuals.py` (VERSION 2), a saved-source exporter. Source:
  `art/source/aircraft/barge.blend`.
- Reviewer: `tools/review_barge.py`.
- Same world scale as the Skimmer and Anvil:
  - 192 px frame at ortho 7.35, scale 0.5, offset 0,−7.
  - Model scale 1.15.
- Look:
  - Metal palette (dark iron, brushed steel, oxide; ceramic only as trim).
  - Slab-sided troop body, stepped cockpit with amber lancet windows.
  - Twin chin guns in a ribbed turret under the nose (`muzzle` anchor between the barrel tips).
  - Swept shoulder wings with four fan-in-wing lift fans over slung forward cruise engines.
  - Tall dorsal fin and high tailplane; wing-tip fences with pinnacles; pad landing struts.
  - Hinged rear ramp (closed).
- Anchors: `ground`, `fan_fl/fr` (inboard) and `fan_rl/rr` (outboard), which are flat discs
  sharing one planned 1×4 rotor overlay, `muzzle`, and `ramp` (hinge for the Stage B `unload` animation).

## Review (2026-12-04)
- `review_barge.py` passes:
  - 17 frames; 8 distinct facings per state; discs visible at every facing.
  - Full alpha margins and mask-only ownership.
  - The isolated verify render matches 3 views byte-identically.
  - A fresh preservation baseline (`.work/aircraft-barge-20261204-baseline-guns/`, taken before
    rendering) is unchanged for 8256 files.
- Palette mean brightness: Barge 74.4, against the accepted Skimmer 71.4 and Anvil 70.1 (limit 79.4).
- Boards: `design-review.png`, `native-roster-comparison.png`, `native-ownership.png`,
  `native-altitude.png`, `native-palette.png`.

## Owner acceptance (2026-12-04)
The owner accepted the winged look and asked for twin chin guns, then the animation stage. The
guns were added and the source re-rendered; the review above is for that version. The accepted
no-gun render is kept in `.work/aircraft-barge-v2-accepted-noguns-20261204/`.
Stage B: `art/aircraft-animation/barge/`.
