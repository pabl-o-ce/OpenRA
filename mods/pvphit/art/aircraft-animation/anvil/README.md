# Anvil Gunship — animation candidate (offline)

Stage B of aircraft step 2. Offline review art only: not packed, no sequences or rules, not in game.
Built from the accepted static design (`art/aircraft/anvil/`).

- Source: `art/source/aircraft/anvil-animated.blend` (`tools/anvil_animation.py prepare`)
- Frames (96, 192×192): `idle` 32×1 body only; `rotor` 1×4 blades + blur, shared by all four
  fans; `slow-rotor` 1×4; `muzzle` 8×3 cyan-white induction discharge whose core fades while a
  shock ring expands; `assembled` 32×1 validation only. Overlay sprites are centred on the
  sprite origin; per-facing projected offsets and proposed (unverified)
  `WithIdleOverlay@ROTOR_FL/FR/RL/RR` / `Armament LocalOffset` values are in `render-status.json`.
- Review: `tools/review_anvil_animation.py --verification-dir <isolated> --baseline <baseline.json>`.
  It passes: four-disc alignment worst 52 alpha px (budget 60, measured), the projected placement
  is the best whole-pixel position at every facing, the 2 px control fails by at least 107, the
  induction core fades (96 → 72 → 28 hot px at 0°), and the sampled reproduction is byte-identical.
- Boards: `native-flying.gif`, `native-turn.gif`, `native-grounded.gif`, `native-firing.gif`,
  `native-peak-muzzle.png`, `native-overlay-alignment.png`, `native-ownership.png`,
  `native-rest-comparison.png`.

Known for packing: the muzzle overlay is drawn on top of the body. When the gunship faces away
(135–225°), the flash shows over the hull; muzzle ZOffset/facing rules are packing-stage work.

## Owner acceptance

2026-12-03: the owner reviewed the native GIFs and boards and said "accept" — accepted as an
offline candidate (not gameplay, not packed). Animated source sha256 `44fc3e6c347009558e6af7851fbb78228c652d63c89a871422560dae7389f34b`.
