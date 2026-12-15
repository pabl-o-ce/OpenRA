# Planning context — Buildings

Part of [army-expansion-asset-plan.md](../army-expansion-asset-plan.md). This is a
self-contained brief for planning the building category on its own.
Status: **proposal, not approved.** No renders until the owner approves the roster.

## Goal

Add the structures that soldiers and aircraft need, and finish the two buildings that
are already expansion candidates.

## Scope

| ID | Name | Purpose | Status |
|---|---|---|---|
| `FC.MUSTER` | Muster Hall | Trains infantry (`Produces: Infantry`), exit door, rally point | **New** |
| `FC.LIFTDECK` | Lift Deck | Builds aircraft, aircraft land on it, rearms (`Reservable`, rearm) | **New** |
| `FC.FLAK` | Flak Stack | Anti-air defense emplacement (turret, air-only targeting) | **New** |
| `FC.REFIT` | Refit Gantry | Vehicle and aircraft repair | **In game** 2026-12-15 (v2 art) |
| `FC.LAB` | Induction Laboratory | Advanced tech, provides `fc.lab` (required by the Anvil and the Coil Breacher) | **In game** 2026-12-15 (v2 art) |

## Visual rules (inherited)

- `docs/core-building-art-direction.md`: same ceramic, iron and oxide family; amber and
  cyan lights; green ownership mask.
- Each building needs one silhouette that no other building shares:
  - Muster Hall: low barracks block with a large front door and stair or ramp
  - Lift Deck: open raised platform with pad markings and a side control mast
  - Flak Stack: tall narrow chimney-like turret mount, clearly different from Gatewatch
- Damage is local (plates missing, lights flickering), applied through `fc_damage_*` tags
  as `directorate_expansion_visuals.py` does.

## Technical shape (OpenRA)

Template: existing `FC.FACTORY` (`rules/furnace.yaml`) and `FC.GATEWATCH` (`rules/emplacement.yaml`).

| Building | Key traits | Extra art |
|---|---|---|
| Muster Hall | `Production` (`Produces: Infantry`), `Exit` with `ProductionTypes: Infantry` (Red Alert `BARR` has two exits), `RallyPoint`, `ProductionBar`, `ProvidesPrerequisite` | `active` door open/close (like the Factory `build-top` door in `sequences/refined.yaml`) |
| Lift Deck | `Production` (`Produces: Aircraft, Helicopter`), `Exit` with `SpawnOffset`, `RallyPoint` (`ForceSetType: Helicopter`), `Reservable`, `WithResupplyAnimation`, `ProductionBar` (Red Alert `HPAD`) | Landing-light loop, `active` rearm arm |
| Flak Stack | `Turreted`, `WithSpriteTurret`, `AttackTurreted`, `Armament` (air targets), `WithMuzzleOverlay`, `Inherits@AUTOTARGET: ^AutoTargetAir` (Gatewatch uses `^AutoTargetGround`) | `turret` 32 facings, `recoil`, `muzzle`, damaged versions |

There is no `RearmsUnits` trait. Rearming is set on the aircraft (`Rearmable:
RearmActors: fc.liftdeck`); the pad only needs `Reservable` and `WithResupplyAnimation`.

Queue: Gatewatch is built from the `Building` queue (`Queue: Building`), not Red Alert's
`Defense` queue. The Flak Stack should do the same unless the owner wants a separate
Defense tab.

`FC.REFIT` and `FC.LAB` are in `rules/directorate-buildings.yaml` (2026-12-15); evidence in
`docs/validation/directorate-buildings/`.

Frame: 256 × 256 RGBA, scale 0.5, offset 0,−14, ortho 9.8, 1 facing (turret overlay
32 facings). Footprint and dimensions are needed for each building. Ground contact must
be checked on ash and concrete.

## Deliverables per building

| Sequence | Notes |
|---|---|
| `idle` | Intact |
| `damaged` / `damaged-idle` | Same set as the current buildings |
| `make` | About 12 frames of construction, played once; the last frame is the rest pose |
| `active` / special loops | Door, landing lights, rearm arm; or turret/recoil/muzzle for Flak |
| `icon` | Build palette |
| Bib / footprint art | If not covered by the existing concrete |
| Blender sources | `art/source/directorate-expansion/<building>.blend` + `<building>-animated.blend` (where the Refit and Laboratory sources live) |

## Pipeline to follow (existing pattern)

- Muster Hall and Lift Deck: copy the **Refit Gantry / Laboratory** pipeline
  (`refit_animation.py`, `review_refit_animation.py`, `laboratory_animation.py`).
  Its layers are rest / idle / active-mechanics / active / make / damaged-idle / damaged-active.
- Flak Stack: copy the **Gatewatch** pipeline (`emplacement_visuals.py`,
  `emplacement_animation.py`, `pack_emplacement.py`, `check_gatewatch.py`, `gatewatch_lab.lua`).
- Then the shared steps: native GIF review → owner acceptance → pack (`pack_core_buildings.py` pattern) → `sequences/*.yaml` → `--check-missing-sprites` → Lua lab.

## Suggested order

1. Owner review of the Laboratory GIFs (`art/directorate-expansion-animation/laboratory/`)
2. Muster Hall (soldiers are blocked on it)
3. Flak Stack (aircraft must not ship without it)
4. Lift Deck
5. Packing and engine work for the Refit Gantry and Laboratory, once their gameplay roles are defined

## Depends on

- **Soldiers / aircraft:** exit cells and the door timing must match infantry walk-out and aircraft landing
- **Everything else:** door, rearm and flak sounds; flak shell and air-burst FX; fluent strings; rules; tech-tree wiring

## Decisions needed

- Footprint size for each new building.
- Should the Lift Deck have one pad per building (as in Red Alert) or several?
- Laboratory purpose: confirm it unlocks the advanced units.
- Refit Gantry: repair rate and footprint.
- Gameplay values: cost, power, HP, armor, prerequisites, build palette order.

## Boundaries

No commits. Don't run live Blender work without inspecting the session first. No map
regeneration. Don't change the existing buildings' values.
