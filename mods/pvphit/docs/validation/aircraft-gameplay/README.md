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
