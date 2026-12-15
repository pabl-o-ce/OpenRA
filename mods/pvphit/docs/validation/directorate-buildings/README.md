# Refit Gantry and Induction Laboratory in gameplay (2026-12-15)

Support Phase C: the owner-accepted **v2** (gothic detail) art goes into the game with the
owner-accepted values. This replaces the v1 attempt from 2026-12-03, which was handed back
(`.work/aircraft-directorate-buildings-handback-20261204/`); the files below are ported from it.

## What changed
- `tools/pack_directorate_buildings.py` packs `art/directorate-expansion-v2-animation/{refit,laboratory}/`
  into `art/directorate-buildings-runtime/` (idle, damaged-idle, make, active, damaged-active, icon)
  and writes `sequences/directorate-buildings.yaml`. It checks the v2 sidecars
  (`review_support_v2_animation.check_sidecar`), the accepted reviewers' receipts pointed at the v2
  art, and every frame against `export-manifest.json`. `--validate-only` re-checks every cell.
- `rules/directorate-buildings.yaml`, `fluent/directorate-buildings.ftl`, and 3 lines in `mod.yaml`:
  - **FC.REFIT:** 1000, 80000 HP, power −30, footprint `x+x +++ x+x`, Factory + HQ,
    RepairsUnits 1000 HP per 7 ticks, palette order 55. Repairs vehicles and aircraft.
  - **FC.LAB:** 1500, 100000 HP, power −60, Factory + Lift Deck + HQ (owner 2026-12-15),
    provides `fc.lab`, field pulse every 300 ticks, palette order 65.
  - `FC.TANK` (and its children) and `FC.HAULER` repair at `fix, fc.refit`.
- `rules/fc-aircraft.yaml`: Skimmer and Anvil repair at `fc.refit`; the Anvil requires `fc.lab`.

## Checks (`tools/check_aircraft_gameplay.py --tag refit-lab-v2-20261215`; 30 passed)
- `--check-yaml` and `--check-missing-sprites` are clean (`yaml.log`, `sprites.log`).
- With the Lift Deck but no Lab: `fc.aircraft` yes, `fc.lab` no. A Lab provides `fc.lab`.
- The Building queue builds the Refit Gantry and debits exactly 1000; rules cost 1000 / 1500.
- Repair at the Refit Gantry, all in steps of exactly 1000: Skimmer 5 steps / 32 ticks,
  Anvil 9 steps / 64 ticks, K-6 by a real UI order 10 steps / 72 ticks.
- All earlier aircraft checks still pass (production, damage, range, flak, husks).
- Captures: `refit-repairing.png`, `laboratory.png`.

## Limits
- Lua cannot place a paid building: the Lab is spawned, its cost is checked in the rules.
- `Player.Build` doesn't check prerequisites, so the Lab gate is checked on the tech tree.
