# Draft Skimmer — animation v3 (offline)

Re-render of the accepted Skimmer animation from the accepted v3 metal recolour, using the
unchanged `tools/aircraft_animation.py`. Offline review art only: not packed, not in game.

- Frames (96): `idle` 32×1, `rotor` 1×4 (blades + blur), `slow-rotor` 1×4, `muzzle` 8×3,
  `assembled` 32×1 (validation only). Overlay sprites are centred on the sprite origin; the
  projected offsets and proposed (unverified) offsets are in `render-status.json`.
- Review: `tools/review_aircraft_animation.py` passes: alignment worst 24 alpha px, the 2 px
  control fails by at least 17, sampled reproduction byte-identical. Baseline
  `.work/aircraft-anvil-20261203/baseline-v3-filtered.json`, which leaves out the soldiers
  session's own `tools/infantry_*` files that changed while this ran.
- The v2 animation (accepted 2026-12-03) is kept in `.work/aircraft-skimmer-20261203/v2/`.

## Owner acceptance

2026-12-03: the owner reviewed the native GIFs and boards and said "accept" — accepted as an
offline candidate (not gameplay, not packed). Animated source sha256 `349f7a226e60d7c9f4fcb222135dab0fb81919a1a58ca18a137105cf62e0c16b`.
