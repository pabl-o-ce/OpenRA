# Kiln Directorate army expansion — full asset list (proposal)

Status: **proposal, 2026-12-03.** Unit names and roles here are suggestions to approve or
change. Cost, build time, health, armor, speed, weapon values and prerequisites are
**not defined**. They are listed under "Decisions needed" and are left to the project owner.

Today the faction only builds from the `Building` and `Vehicle` queues. The `Infantry`
and `Aircraft` queues are inherited from Red Alert (`ra|rules/player.yaml`) but have
nothing to build, because the Red Alert infantry and aircraft are disabled in the
map-scoped `rules/slice.yaml`. Adding soldiers and an air force therefore needs new
actors on those queues, new production buildings and counter-units, not just new unit
sprites.

All art follows the existing Kiln Directorate look: pale ceramic plates, structural iron,
oxide heat shields, amber work lights, cyan induction glow, and a separate green
ownership mask that is recolored through `furnace-player`.

**Per-category planning briefs:** [soldiers](army-expansion/soldiers.md) ·
[aircraft](army-expansion/aircraft.md) · [buildings](army-expansion/buildings.md) ·
[everything else](army-expansion/support.md)

---

## 1. Proposed roster

### Infantry (existing `Infantry` queue, currently empty)

| ID | Proposed name | Role | Silhouette idea |
|---|---|---|---|
| `FC.TROOPER` | Line Trooper | Basic rifle, anti-infantry | Ceramic chest plate, short carbine, rebreather mask |
| `FC.BREACHER` | Coil Breacher | Launcher, anti-armor **and anti-air** | Shoulder induction tube, cyan coil glow, backpack cell |
| `FC.ENGINEER` | Foundry Engineer | Capture and repair buildings | No weapon, tool rig, amber work lamp |
| `FC.TENDER` *(optional)* | Field Tender | Heals infantry | Kit pack, cyan scanner |

One unit, the Breacher, covers both anti-armor and anti-air, like the Red Alert rocket
soldier. This keeps the first infantry pass small while still giving players an answer
to aircraft.

### Air force (existing `Aircraft` queue, currently empty)

| ID | Proposed name | Role | Silhouette idea |
|---|---|---|---|
| `FC.SKIMMER` | Draft Skimmer | Fast light gunship, anti-infantry | Two ducted fans, narrow hull, chin gun |
| `FC.ANVIL` | Anvil Gunship | Heavy gunship, anti-armor | Four ducted fans, armored belly, induction cannon |
| `FC.BARGE` *(optional)* | Lift Barge | Transport for 5 infantry | Wide hull, rear ramp, slung fans |

Ducted-fan VTOL aircraft fit the industrial setting and use OpenRA's helicopter
behavior (hover, land and rearm on a pad). Fixed-wing aircraft (airfield, bombing
runs) are left out of this first pass because they need a different building and
different flight paths.

### Buildings

| ID | Proposed name | Purpose |
|---|---|---|
| `FC.MUSTER` | Muster Hall | Trains infantry; rally exit door |
| `FC.LIFTDECK` | Lift Deck | Builds, lands and rearms aircraft; one pad per aircraft |
| `FC.FLAK` | Flak Stack | Anti-air defense emplacement |
| `FC.LAB` (existing candidate) | Induction Laboratory | **Suggested purpose:** unlocks the Anvil Gunship and Coil Breacher. This would also settle the Laboratory's open tech-tree question. |

Anti-air is required: right now nothing in the faction can shoot aircraft. Gatewatch
inherits `^AutoTargetGround`, and every current Furnace weapon has
`ValidTargets: Ground, GroundActor` (`weapons/furnace.yaml`), so the Flak Stack and the
Coil Breacher are the only planned counters.

---

## 2. Deliverables per asset

Size conventions follow the existing families (`docs/movement-art-direction.md`,
`art/directorate-expansion/README.md`):

| Family | RGBA frame | Scale | Facings |
|---|---|---|---|
| Infantry (new) | 64 × 64 *(proposed)* | 0.5 | 8 |
| Vehicles / aircraft | 128 × 128 | 0.5, offset 0,−7 | 32 |
| Buildings | 256 × 256 | 0.5, offset 0,−14 | 1 |

### 2.1 Each infantry unit

| Sequence | Frames (proposed) | Notes |
|---|---|---|
| `stand` | 8 facings × 1 | Rest pose |
| `idle1`, `idle2` | 8 × 6–10 | Fidgets: check gauge, shift weapon |
| `run` | 8 × 6 | Walk/run loop |
| `shoot` | 8 × 4–8 | Engineer: none |
| `prone-stand`, `prone-run`, `prone-shoot`, `liedown` | 8 × 1 / 6 / 4–8 / 2 | Needed if we keep RA-style taking cover under fire; drop if not |
| `standup` | 8 × 2 | Prone → standing |
| `die1`–`die6`, `die-crushed` | 1 facing × 8–12 each | Red Alert mapping: default, bullet, small explosion, explosion, fire (Cinder), electricity (Lance/coil), crushed by vehicle. Can be overridden to fewer |
| `muzzle` | per weapon | Rifle flash, coil discharge |
| `icon` | 1 | Build palette cameo |

Plus a remains frame (helmet and plate debris), kept non-gory to match the industrial tone.

Source per unit: one rigged Blender model with a shared Directorate infantry skeleton
and actions per sequence. The skeleton is built once and reused, which makes the 2nd–4th
soldiers much cheaper than the first.

### 2.2 Each aircraft

| Sequence | Frames | Notes |
|---|---|---|
| `idle` | 32 facings × 1 | Body, with the fan housings drawn on it |
| `rotor` (spinning) / `slow-rotor` (stopped) | 1 × 4 and 1 × 1–4 for a flat blade disc (recommended); 32 × 4 and 32 × 1–4 only for tilted fans or asymmetric housings | Overlay, as RA helicopters do with `WithIdleOverlay@ROTORAIR` / `@ROTORGROUND`. The overlay's offset already rotates with the body, so a flat disc needs one direction (RA `lrotor.shp` is 1 × 4) |
| `landed` *(optional)* | 32 × 1 | Gear down. Needs a second body that turns on with a condition (`WithFacingSpriteBody@LANDED`, `RequiresCondition: !airborne`); otherwise cut from the first pass |
| `muzzle` | 8 × 2–4 | Per weapon (RA `hind` uses 8 directions) |
| `icon` | 1 | |
| Husk | Reuses `idle` + `rotor`; wreck sprite optional (32 × 1) | RA `^HelicopterHusk` pattern: `FallsToEarth` handles the spin and the `UnitExplodeHeli` explosion |
| `Barge` unload | 32 × 4 | Ramp opening, only if the Barge is approved |

The ground shadow is drawn by the engine (`WithShadow`), so no shadow art is needed.

Rules notes (details in the [aircraft brief](army-expansion/aircraft.md)): aircraft
inherit `^Helicopter` but must drop `ClassicFacingBodyOrientation` (and the husk its
`^ClassicFacingSpriteActor`) like `FC.TANK`. They also set
`BuildAtProductionType: Helicopter` to match the Lift Deck. Inherited Red Alert
behaviour to remove or override: `EjectOnDeath` (pilot `E1`), crushing infantry,
`Capturable`, `Repairable: fix`, and `GenericVoice`.

### 2.3 Each new building

Same set as the current buildings (`fc-generator`, `fc-facility`):
`idle`, `damaged`, `damaged-idle`, `make`, `icon`, plus:

- Muster Hall: `active` door open/close when a soldier exits
- Lift Deck: landing-light loop, `active` rearm arm, pad markings (one per pad if multi-pad)
- Flak Stack: `turret` 32 facings, `recoil`, `muzzle`, damaged variants (Gatewatch pattern)

Each building also needs a footprint and bib or ground anchor, and must be checked
against ash and concrete tiles.

### 2.4 Weapon visuals

| Weapon | Projectile | Impact |
|---|---|---|
| Trooper carbine | Tracer or instant hit | Small spark puff |
| Breacher coil launcher | Cyan bolt or small rocket | Ground hit and air burst |
| Skimmer chin gun | Tracer | Spark puff (reuse Scout impact if close enough) |
| Anvil induction cannon | Cyan slug | Medium blast |
| Flak Stack | Flak shell | Air burst |

### 2.5 Audio

- Infantry voice set: select, move, attack, die screams (4–6 lines each)
- Aircraft voice set, or reuse `FurnaceVehicle`
- Weapon fire sounds ×5 (above)
- Aircraft fan loop, landing and takeoff
- Muster Hall door, Lift Deck rearm, Flak Stack fire
- Notifications: unit ready, aircraft ready, "unit lost", "base under air attack"

### 2.6 UI and data

- Production tab icons: the chrome already has `Infantry` and `Aircraft` tabs. All tabs use Red Alert's stock icons (`ra/uibits/glyphs.png`), so no work is required; restyling the whole set in the Foundry style is optional (the stock Aircraft icon is a fixed-wing jet)
- Fluent strings: names and descriptions for every unit and building
- Rules: the `ClassicProductionQueue@Infantry` / `@Aircraft` queues already exist in `ra|rules/player.yaml`.
  New actors use `Buildable: Queue: Infantry/Aircraft`. Put any queue overrides (such as `SpeedUp: false`)
  in a mod-wide rules file, not in `rules/slice.yaml`, which `tools/build_maps.py` generates per map
  (changing it would require map regeneration). New rules files: `fc-infantry.yaml`, `fc-aircraft.yaml`
- Sequences files: `fc-infantry.yaml`, `fc-aircraft.yaml` (the `fc-` prefix avoids the same names as the Red Alert files)
- Packers and reviewers that follow the existing pattern (`pack_*.py`, `review_*.py`)
- Lab coverage: an infantry/air lab like `gatewatch_lab.lua`, and `--check-missing-sprites`
- Map: test placement in Pressure Station Nine (no map regeneration without approval)

---

## 3. Full backlog

Includes the four existing expansion candidates.

| # | Asset | Model | Animation | Icon | Wreck/death | FX | Audio | Rules |
|---|---|---|---|---|---|---|---|---|
| 1 | Cinder Assault Carrier | done | 32 facings rendered, **awaiting review** | rendered | wreck rendered | shot/impact | – | – |
| 2 | L-9 Lance Destroyer | done | 32 facings rendered, **awaiting review** | rendered | wreck rendered | done | – | – |
| 3 | Refit Gantry | done | done | – | n/a | repair FX | – | – |
| 4 | Induction Laboratory | done | rendered, **awaiting review** | – | n/a | – | – | – |
| 5 | Infantry skeleton/rig (shared) | – | – | n/a | n/a | n/a | n/a | n/a |
| 6 | Line Trooper | – | – | – | – | – | – | – |
| 7 | Coil Breacher | – | – | – | – | – | – | – |
| 8 | Foundry Engineer | – | – | – | – | n/a | – | – |
| 9 | Field Tender *(opt)* | – | – | – | – | – | – | – |
| 10 | Muster Hall | – | – | – | n/a | – | – | – |
| 11 | Draft Skimmer | – | – | – | – | – | – | – |
| 12 | Anvil Gunship | – | – | – | – | – | – | – |
| 13 | Lift Barge *(opt)* | – | – | – | – | n/a | – | – |
| 14 | Lift Deck | – | – | – | n/a | – | – | – |
| 15 | Flak Stack | – | – | – | n/a | – | – | – |
| 16 | Queue tab icons, notifications | – | – | – | n/a | n/a | – | – |

Core set: 3 infantry + 2 aircraft + 3 buildings = **8 new assets**. With the optional
units: **11**. With the existing candidates: **12–15 assets total**.

---

## 4. Suggested build order

1. **Approve the roster** (this document) and the infantry frame size.
2. **Muster Hall + Line Trooper.** This proves the infantry rig, the 8-facing pipeline and the Infantry queue end to end.
3. Breacher, then Engineer (reusing the rig).
4. **Flak Stack** (reuses the Gatewatch turret pipeline). This must land before aircraft enter gameplay.
5. **Lift Deck + Draft Skimmer.** This proves the rotor overlay, landing and rearming.
6. Anvil Gunship, then the optional Barge and Tender.
7. In parallel: owner review of the Cinder and Lance 32-facing boards (already rendered), and the Laboratory review.
8. Audio pass, then the in-engine lab, then a playtest.

Each step keeps the existing gates: offline renders → native GIF review → owner
acceptance → packing → engine checks.

## 5. Decisions needed from the owner

- Roster: keep, rename, add or cut any unit above? Include the optional Tender and Barge?
- Infantry: keep prone/taking-cover behavior (more frames) or not?
- Laboratory: use it as the advanced-unit prerequisite?
- For every unit and building: cost, build time, health, armor, speed, weapon damage/range, prerequisites.
- Fixed-wing aircraft: confirm they are deferred.
- Aircraft: fan overlay as a flat disc (1 direction, recommended) or tilted fans (32)?
  Keep a landed pose? Repair at the Refit Gantry, the Lift Deck, or none? Should landing
  aircraft crush infantry?
- Queue overrides: a mod-wide rules file (recommended), or allow map regeneration so `rules/slice.yaml` can change?
- May an early engine test use temporary placeholder sprites?

## 6. Where to start

Already done (Cinder/Lance gameplay step 2, committed locally in `6fc12b73e3`, 2026-12-03; render frames are gitignored):

- Preservation baseline: `.work/expansion-vehicles-20261203/baseline`
  (`tools/expansion_preservation.py`). It replaces the old Cinder reviewer baseline for
  this work; that one only matters for re-running the 8-direction reviewers.
- 32-facing renders plus a wreck layer (`tools/expansion_runtime_render.py`), 704 Cinder
  and 968 Lance frames in `art/directorate-expansion-runtime/<unit>/render/`. They pass
  `tools/pack_expansion_vehicles.py` validation within the owner-accepted Blender
  5.2.2 → 5.3.0 tolerance.
- Review boards and icons for both units in `art/directorate-expansion-runtime/<unit>/`.

Waiting on the **owner**:

1. Review the Cinder and Lance 32-direction, wreck, icon and animation boards. Note that
   Cinder's move animation sits exactly at the colour tolerance, and Lance's fire ends in
   the rest pose with the coils still glowing.
2. Fill in the Cinder/Lance gameplay values.

3. Packaging: the real script is `packaging/build_furnace_candidate.py` at the repo root.
   It ships every committed file under `art/` with an allowed extension, so about 870
   unreferenced review PNGs (~32 MB) already ship. Keep that, or change
   `packaging/pvphit_runtime.py` to skip review folders? (Details: `support.md` section 5.)
4. Tab icons: every tab, including Building and Vehicle, uses Red Alert's stock icons, so
   Infantry and Aircraft need no work. Keep them, or restyle the whole set? (Details:
   `support.md` section 3.)

Work that starts **after the roster is approved**:

5. Infantry frame-size board (64 × 64 at scale 0.5) beside the Scout, K-6 and buildings.
6. Optional engine test with placeholder sprites: Muster Hall producing a Trooper, Lift
   Deck producing and rearming a Skimmer. Proves the queues, exits and `Rearmable` wiring
   before any art.
7. Muster Hall + infantry rig + Line Trooper (build order step 2 above).

Work that waits on **gameplay values**: packing and engine labs for every unit, and
Cinder or Lance entering gameplay.
