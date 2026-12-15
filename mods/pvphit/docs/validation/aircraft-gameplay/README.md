# Draft Skimmer and Anvil Gunship gameplay evidence (2026-12-03)

FC.SKIMMER and FC.ANVIL use the owner-accepted provisional values in
`docs/army-expansion/aircraft-values-proposal.md`. These are starting numbers for the human
playtest, not balance claims.

Wired in through `rules/fc-aircraft.yaml`, `weapons/fc-aircraft.yaml`,
`fluent/fc-aircraft.ftl` and `sequences/fc-aircraft.yaml`, plus 4 lines in `mod.yaml` (owner
approved).

## What ran
- `--check-yaml` and `--check-missing-sprites` on the live mod are clean (`yaml.log`, `sprites.log`).
- `tools/check_aircraft_gameplay.py --tag b` (script `tools/aircraft_gameplay_lab.lua`). Full log:
  `aircraft-gameplay-checks.log`. The first run (`--tag a`) exposed a harness bug: the borrowed
  map header makes Blue a neutral non-combatant, so the Flak never fired. The lab map now makes
  Blue and Tester enemies.

## Lab checks (all passed)
- **Production:** the Aircraft queue builds both from the Lift Deck alone (`~fc.aircraft`), and
  the cost debit is exactly 1000 and 1800.
- **One hit each** (airborne attacker, Damage × Versus):
  - Skimmer: 900 on a Light target, 225 on a Heavy one.
  - Anvil: 6000 on Light, 9200 on Heavy.
- **Range:** each target starts out of range (7168 and 8192). The aircraft closes in before its
  first hit: Skimmer at 4076 ≤ 4c0 (4096), Anvil at 5601 ≤ 5c512 (5632).
- **Flak:** one powered Flak Stack against a hovering aircraft on HoldFire. Every hit is 900.
  - Skimmer dies on hit 12, 78 ticks (3.1 s) after the first hit.
  - Anvil dies on hit 20, 138 ticks (5.5 s) after the first hit.
  - Both match the table's estimates.
- **Death:** spawns `fc.skimmer.husk` / `fc.anvil.husk`.

## Owner decisions in effect
- Unlimited ammo.
- Anvil needs only `~fc.aircraft` until the Induction Laboratory building exists; then add `fc.lab`.
- No repair until FC.REFIT exists. The lint rejects `RepairActors: fc.refit` while the actor is
  missing, so the rules use `-Repairable:` for now.

## Limits
- Linux Xvfb/llvmpipe with null audio. No multiplayer, replay or human balance run.
- Placeholders:
  - weapon sounds (`scout.wav` / `induction.wav`)
  - FurnaceVehicle voices
- Husks reuse the idle body with slow rotors and RA's helicopter fall/explosion.
- No AI build or usage rules.
- The Barge is still to come.

## Lift Barge (2026-12-15)
FC.BARGE uses the owner-accepted values (2026-12-15, `docs/army-expansion/aircraft-values-proposal.md`):
1200, 16000 HP Light, speed 112, carries 5 soldiers, `~fc.aircraft`, repairs at the Refit Gantry,
twin chin guns = `FCSkimmerGun`. Sheets: `tools/pack_aircraft.py pack --only barge`
(Skimmer/Anvil sheets validated unchanged). Fan and gun offsets are the receipt's proposals.

`tools/check_aircraft_gameplay.py --tag barge3-20261215`: all 43 checks pass (`barge-gameplay-checks.log`).
- Production 1200; one hit 900 Light / 225 Heavy; first hit at 4074 ≤ 4096.
- Flak: dies on hit 18, 123 ticks after the first; leaves `fc.barge.husk`.
- Cargo: landed, 6 Line Troopers try to board, 5 fit and 1 stays out. It flies to a drop point,
  lands and unloads all 5 there.
- Repair at the Refit Gantry: 5 steps of 1000, 32 ticks.
- Ramp (no engine code): the `ramp-open` body shows while landed with soldiers aboard or boarding
  (`barge-ramp-closed-vs-open.png`: empty vs loaded, both at altitude 0). Unloading is quick
  (all 5 out within about 1 s), so the open ramp shows mostly while waiting to load or loaded on
  the ground.
- Captures: `fc.barge-firing.png` (flash at the chin guns, fans on the wings),
  `barge-empty-landed.png`, `barge-loaded-landed.png`, `barge-unloading-3.png`.

## Weapon sounds wired (2026-12-15)
`weapons/fc-aircraft.yaml`: `FCSkimmerGun` reports `audio/aircraft/skimmer-fire.wav` (the Skimmer and the
Lift Barge), `FCAnvilDriver` reports `audio/aircraft/anvil-fire.wav`. `tools/build_aircraft_audio.py --check`
rebuilds both byte-identical. `check_aircraft_gameplay.py --tag sounds-20261215`: 43/43 pass, and the
engine's sound.log is empty (no missing or undecodable files) after all three aircraft fire. The Xvfb lab
cannot confirm audible output; listening happens in the playtest.
