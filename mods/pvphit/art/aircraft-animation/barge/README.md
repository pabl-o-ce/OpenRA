# Lift Barge animation (Stage B, awaiting owner review)

Offline animation for the accepted v2 winged VTOL dropship with twin chin guns
(`art/aircraft/barge/`). It is not packed and not in gameplay.

- Tool: `tools/barge_animation.py`, generated from `tools/anvil_animation.py` (not edited).
  It has the Skimmer's orange gun flash, doubled for the twin barrels, and an `unload` ramp clip.
- Source: `art/source/aircraft/barge-animated.blend`, prepared from `art/source/aircraft/barge.blend`.
- Reviewer: `tools/review_barge_animation.py`, generated from `tools/review_anvil_animation.py`
  (not edited).
- Frames: 192 px, scale 0.5, offset 0,−7, ortho 7.35.

| layer | frames | content |
|---|---|---|
| idle | 32 × 1 | body only, ramp closed |
| rotor | 1 × 4 | blade disc + blur, shared by the four wing fans |
| slow-rotor | 1 × 4 | sharp blades (grounded) |
| muzzle | 8 × 3 | twin orange chin-gun flash |
| unload | 32 × 4 | rear ramp closed → resting on the ground (0, −46, −92, −138°); step 0 = idle |
| assembled | 32 × 1 | validation only (body + discs in 3D) |

## Review (2026-12-04)
`review_barge_animation.py` passes for 224 frames:
- 32 distinct facings, 4 distinct rotor phases, and a fast rotor that differs from the slow one.
- 8 muzzle directions, with flash coverage shrinking 154 → 84 → 41 px.
- At every facing, unload step 0 is byte-identical to idle and the 4 ramp steps are distinct.
- Overlay alignment at all 32 facings with all four discs: worst 62 px mismatch (alpha +
  colour), always the best placement within ±1 px; the 2 px control gives at least 130 px.
  - The wing fans sit over opaque wing, so this reviewer counts colour mismatch as well as alpha;
    the Anvil's alpha-only metric could not see a shift there (control 0).
- The sampled saved-source reproduction (22 frames) is byte-identical.
- Preservation baseline `.work/aircraft-barge-20261204-baseline-guns/`: 8256 files unchanged.

Boards: `native-flying.gif`, `native-turn.gif`, `native-firing.gif`, `native-peak-muzzle.png`,
`native-unload.gif`, `native-grounded.gif`, `native-overlay-alignment.png`,
`native-ownership.png`, `native-rest-comparison.png`.

**Gate:** the owner accepts the animation. Then come packing, rules and Cargo values (owner
values), plus an in-engine check of the unload trait and the fan and muzzle offsets.
