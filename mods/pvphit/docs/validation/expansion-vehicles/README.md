# Cinder and Lance gameplay evidence (2026-12-03)

FC.CINDER (Cinder Assault Carrier) and FC.LANCE (L-9 Lance Destroyer) in gameplay, using the
owner-accepted provisional value table scaled from the K-6. The values are starting numbers
for the human playtest, not balance claims.

## What ran

- Pack: `tools/pack_expansion_vehicles.py pack --reproduction .work/expansion-vehicles-20261203/repro`,
  then `--validate-only`. Every sheet cell matches the 32-facing render, the independent
  reproduction is decoded-RGBA identical, and the accepted 8-direction art is within the
  owner-accepted Blender 5.3.0 tolerance. Icons are pixel-identical to the reviewed ones.
- Lab: `tools/check_expansion_vehicles.py --tag review-20261203d --display :137`, then
  `tools/collect_expansion_vehicles_evidence.py`. The full log is in
  `expansion-vehicles-checks.log`, and `yaml.log` / `sprites.log` are clean.
- Preservation: `preservation.json`. The resolved FCInduction, FCScoutGun, FCMortar,
  FCGatewatchGun, FC.TANK, FC.TANK.HUSK and FC.GATEWATCH are byte-identical. There are no
  unexpected or missing files.
  - Intentional changes from this step: `mod.yaml` and `fluent/furnace.ftl`.
  - Intentional changes from earlier the same day: the notification sounds
    (`audio/notifications.yaml`, `audio/presentation/manifest.json`, `tools/build_presentation.py`,
    `tools/check_presentation.py`) and the `docs/army-expansion-asset-plan.md` planning edits.

## Lab checks

- Production from the Vehicle queue with `~fc.vehicles`; exact cost debit of 1100 and 1600.
- 32 hull facings for both units and both wrecks (`directions.png`).
- Move order (`moving.png` / `.gif`). The move animation is shown, not asserted frame by frame.
- Death spawns `fc.cinder.husk` / `fc.lance.husk` (`husks.png`).
- Hull aim:
  - Each unit starts 90° off its target.
  - The first hit lands only within `FacingTolerance`: 32 for Cinder, 8 for Lance. The measured
    facings were 784 and 772 against a bearing of 768.
- One hit each:
  - Cinder: 2880 on a Light target and 960 on a Heavy one.
  - Lance: 8400 on Light and 18200 on Heavy.
  - Both equal Damage × Versus.
- Out of range: no hit at 6 cells for Cinder (range 3c0) or at 10 cells for Lance (6c512).
- Lance timing: the hit lands 11 ticks after creation. That is 1 tick for the scripted order,
  plus FireDelay 8, plus 2 whole ticks of bullet travel from the muzzle offset (1200) to the
  target. The allowed window is 11–13. For comparison, Cinder with no delay hits at tick 2.

## Harness notes

Two failed runs (`review-20261203`, `-b`, `-c`) exposed harness bugs, not rule bugs:
- `Player.Build` inside a production callback is rejected while the queue is busy.
- Lua `Destroy()` is queued behind an active attack, so earlier duel units kept firing.
- The first timing bound ignored the muzzle offset.

All three were fixed in the harness before the recorded run.

## Limits

- Linux Xvfb/llvmpipe with null audio. No multiplayer, replay or human balance run.
- Placeholders until S3/S4:
  - weapon sounds (`scout.wav` and `induction.wav`)
  - Cinder's impact image (`fc-scout-impact`)
- The new units use the `FurnaceVehicle` voice set. They don't inherit the K-6-only
  `FurnaceK6Sample` voice.
