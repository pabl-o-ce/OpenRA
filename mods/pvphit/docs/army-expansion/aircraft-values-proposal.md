# Aircraft provisional values (owner ACCEPTED 2026-12-03)

These are starting numbers for a human playtest, not balance claims. They follow the Cinder/Lance
pattern: scale from existing units and keep per-tick damage in the pvphit range.

## References (from the rules as they are now)
| unit / weapon | cost | HP / armor | speed | damage per tick (40 ms) |
|---|---|---|---|---|
| FC.SCOUT / FCScoutGun | 450 | 15333 Light | 125 | 60 (Light) |
| FC.TANK K-6 / FCInduction | 1000 | 46000 Heavy | 72 | 105 (Heavy) |
| FC.CINDER | 1100 | 38000 | 80 | 96 (Light) |
| FC.LANCE / FCLanceDriver | 1600 | 40000 Heavy | 56 | 146 (Heavy) |
| RA HIND / HELI | 1500 / 2000 | 10000 / 12000 Light | 112 / 149 | |
| FC.FLAK / FCFlakGun (anti-air) | 700 | 35000 | | 120 vs any aircraft, range 8c0 |
| FC.LIFTDECK | 800 | produces Aircraft/Helicopter, provides `fc.aircraft`; no rearm or repair trait | | |

## Proposal
| | FC.SKIMMER (Draft Skimmer) | FC.ANVIL (Anvil Gunship) |
|---|---|---|
| role | light gunship, anti-infantry / light | heavy anti-armor gunship |
| cost | 1000 | 1800 |
| HP / armor | 10000 Light | 18000 Light |
| speed / turn | 128 / 20 | 96 / 12 |
| weapon | FCSkimmerGun: 900 x burst 2, reload 12, range 4c0; Versus None 120, Light 100, Heavy 25, Concrete 10 | FCAnvilDriver: 8000, reload 75, range 5c512; Versus None 30, Light 75, Heavy 115, Concrete 50 |
| damage per tick | 120 Light / 30 Heavy | 123 Heavy / 80 Light |
| attack | Hover, FacingTolerance 32 | Hover, FacingTolerance 8 (frontal cannon) |
| prerequisites | `~fc.aircraft` | `~fc.aircraft`, `fc.lab` (see below) |
| ammo | none (unlimited; the Lift Deck can't rearm) | none |
| repair | `RepairActors: fc.refit` (none until the Refit Gantry exists) | same |
| crush | crate, mine, infantry (RA default) | same |
| death | `fc.skimmer.husk` (idle + slow-rotor) | `fc.anvil.husk` |
| art | `fc-skimmer`, lab-verified offsets | `fc-anvil`, lab-verified offsets |
| sounds | placeholder `scout.wav` | placeholder `induction.wav` |
| voice | FurnaceVehicle | FurnaceVehicle |

Time to kill:
- One Flak Stack kills a Skimmer in about 3.3 s and an Anvil in about 6 s. An RA HELI takes about 4 s.
- One Skimmer kills an FC.SCOUT in about 5 s.
- One Anvil kills a K-6 in about 15 s, at six shots.

## Wiring (after acceptance)
- New files: `rules/fc-aircraft.yaml`, `weapons/fc-aircraft.yaml`, `fluent/fc-aircraft.ftl`.
- Add to `mod.yaml`: those three files plus `sequences/fc-aircraft.yaml` (4 lines). This is the only edit to a shared file.
- Lab: an extended `check_aircraft_lab.py` covering Lift Deck production, cost debit, per-hit damage, range limits, flak kills and husks.

## Owner decisions (2026-12-03)
- Values accepted as proposed.
- Anvil prerequisite is `~fc.aircraft` only for now. Add `fc.lab` once the Induction
  Laboratory building is in game.
- Unlimited ammo (no AmmoPool).
- Wire in now: add the four fc-aircraft lines to `mod.yaml`.

## Update (2026-12-04)
A v1-art Refit/Lab integration from the aircraft session was handed back to the buildings
session, which owns it (support v2 plan, Phase C). It is kept as evidence in
`.work/aircraft-directorate-buildings-handback-20261204/`. Until Phase C lands, the aircraft keep
`-Repairable` and the Anvil needs `~fc.aircraft` only. Afterwards, add `RepairActors: fc.refit`
and `fc.lab`.

## Update (2026-12-15)
Phase C landed (`rules/directorate-buildings.yaml`, v2 art). The Skimmer and Anvil now repair at
`fc.refit`, and the Anvil requires `~fc.aircraft, fc.lab`. The Lab itself needs Factory + Lift
Deck + HQ (owner 2026-12-15). Evidence: `docs/validation/directorate-buildings/`.

## Lift Barge (owner ACCEPTED 2026-12-15)
| | FC.BARGE |
|---|---|
| cost | 1200 |
| HP / armor | 16000, Light |
| speed / turn | 112 / 16 |
| cargo | Infantry, MaxWeight 5 (5 soldiers) |
| weapon | twin chin guns = `FCSkimmerGun` (900, range 4c0) |
| prerequisites | `~fc.aircraft` |
| repair | `fc.refit` |

Ramp: no engine code. The `ramp-open` body (last unload step) shows while the Barge is landed with
soldiers aboard or boarding; otherwise the closed body. Evidence: `docs/validation/aircraft-gameplay/`.

