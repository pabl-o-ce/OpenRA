# Infantry Phase 0: soldier size test

Created 2026-12-03 for `docs/army-expansion/soldiers.md` (the open question "64 × 64 frame
size and soldier height?"). This is a **block-out** Directorate soldier, not the Line Trooper
design. It exists only to pick a height and confirm the frame size before the shared rig is
built. Offline review art: not loaded by the mod, no rules, sequences or gameplay values.

## Boards (view at 100%)

- [Size comparison](native-size-comparison.png): the three heights beside the Relay Scout,
  K-6, Cinder and Headquarters at native scale (0.5), aligned on the ground anchor, on ash
  and concrete.
- [Ownership](native-ownership.png): four player colours on both grounds (offline HSV mask
  recolour, **not** the engine's `PlayerColorShift`).
- [Eight directions](native-directions.png): standing pose, 45-degree steps.
- Run loops at native size, all eight directions: [1.8 BU](native-run-h18.gif),
  [2.2 BU](native-run-h22.gif), [2.6 BU](native-run-h26.gif). Placeholder code-driven
  stride, no rig.
- [Widest death pose](lying-fit.png): collapsed sideways, with a 64 × 64 box for scale.

## Measurements (`export-manifest.json`)

All three use the vehicle camera direction and pixel density (128 px over ortho 4.9), rendered
on a roomy 96 px canvas so nothing clips; the reviewer then measures what frame each needs
with the usual 2 px margin.

| Model height | Standing height on screen | Frame needed (stand/run) | Frame needed (lying) | Fits 64 × 64 |
|---|---|---|---|---|
| 1.8 BU | 21 px | 56 | 56 | yes (room to spare) |
| **2.2 BU** | **25.5 px** (about one 24 px cell) | **64** | **64** | **yes (tight)** |
| 2.6 BU | 29.5 px | 72 | 80 | no, needs 80 × 80 |

**Suggested:** 2.2 BU at 64 × 64. It sits inside the brief's 24–32 px target, stands
roughly two thirds of the K-6's height, and fills the 64 px frame without wasting it. If
the owner prefers 2.6 BU, the frame becomes 80 × 80 (about 1.6× the pixels per frame).

For 2.2 BU, centring the stand/run poses in a 64 frame puts the ground anchor at about
pixel (32.5, 52); the runtime `Offset` is derived from that in a later engine test.

## Source and tools

- Source: `../../source/army-expansion-infantry/infantry-blockout.blend` (one scene, pivots
  for hips, knees, torso, head, shoulders, elbows and carbine; the figure is modelled at
  2.2 BU and scaled per variant).
- Render: `tools/infantry_sizing.py` (Blender CLI; imports `directorate_expansion_visuals.py`
  and `refine_visuals.py` unchanged). Frames are kept in
  `.work/infantry-size-20261203/render` (171 frames) and are not part of the art tree.
- Review: `tools/review_infantry_sizing.py`. Nine frames re-rendered from the saved source
  matched exactly; no git-tracked file under `mods/pvphit` changed against the pre-run baseline.

## Owner decision requested

Pick a height (1.8 / 2.2 / 2.6 BU, or an adjustment) and confirm the frame size. Phase 1
(shared rig plus the Line Trooper design) starts only after that.
