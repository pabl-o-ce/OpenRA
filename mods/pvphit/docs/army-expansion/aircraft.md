# Planning context — Aircraft (air force)

Part of [army-expansion-asset-plan.md](../army-expansion-asset-plan.md). This is a
self-contained brief for planning the aircraft category on its own.
Status: **proposal, not approved.** No renders until the owner approves the roster.

## Goal

Give the Kiln Directorate a small air force. The `Aircraft` queue already exists
(inherited from `ra|rules/player.yaml`) and the chrome has an Aircraft tab, but nothing
can be built from it: the Red Alert aircraft and the `HPAD`/`AFLD` are disabled in the
map-scoped `rules/slice.yaml`, which `tools/build_maps.py` generates. The queue needs no
new definition. Each aircraft sets `Buildable: Queue: Aircraft` plus
`BuildAtProductionType: Helicopter`, which matches the Lift Deck's
`Production: Produces: Aircraft, Helicopter`. The Deck's own traits (`Exit`,
`RallyPoint`, `Reservable`, `ProductionBar`, `WithResupplyAnimation`) are listed in
[buildings.md](buildings.md) and follow the Red Alert `HPAD`.

There is no anti-air of any kind. Gatewatch inherits `^AutoTargetGround`, and every
current Furnace weapon has `ValidTargets: Ground, GroundActor` (`weapons/furnace.yaml`),
so no existing unit can hit an aircraft. The Flak Stack and the Coil Breacher are the
only planned counters. **Both must be playable before aircraft enter gameplay.**

**Queue speed:** `rules/slice.yaml` sets `SpeedUp: false` only on the `@Building` and
`@Vehicle` queues. The Aircraft queue would keep Red Alert's `SpeedUp: True` and build
faster than everything else. `slice.yaml` doesn't touch `@Aircraft`, so the fix is a
mod-wide override (`Player: ClassicProductionQueue@Aircraft: SpeedUp: false`) in the new
`fc-aircraft.yaml` rules file. No change to `tools/build_maps.py` and no map
regeneration are needed (main plan §2.6).

## Proposed roster

| ID | Name | Role | Weapon | Silhouette |
|---|---|---|---|---|
| `FC.SKIMMER` | Draft Skimmer | Fast light gunship, anti-infantry | Chin gun | Two ducted fans, narrow hull |
| `FC.ANVIL` | Anvil Gunship | Heavy gunship, anti-armor | Induction cannon | Four ducted fans, armored belly |
| `FC.BARGE` | Lift Barge | Transport, 5 infantry (in game 2026-12-15) | Twin chin guns | Winged VTOL, four wing fans, rear ramp |

These are ducted-fan VTOL aircraft that behave like OpenRA helicopters: they hover, land
on a pad and rearm there. **Fixed-wing aircraft are deferred**, because they need an
airfield, attack-run flight paths and different art.

## Visual rules (inherited)

- Same material family as the vehicles (`docs/vehicle-art-direction.md`): ceramic,
  iron, oxide; amber lights and cyan induction separate from the green ownership mask.
- The aircraft must read differently from ground vehicles at a glance: an open fan ring
  and a lifted body.
- Altitude: the engine offsets the sprite and draws the shadow (`WithShadow`). No shadow art is needed.
- Wrecks lose the lit and ownership surfaces, as the existing vehicle husks do.

## Technical shape (OpenRA)

Reference: `mods/ra/rules/aircraft.yaml` `HELI` / `TRAN`, and the `^Helicopter` defaults
(`^Helicopter` inherits `^Plane`; `CanHover: True`). Like the Furnace vehicles, which
inherit Red Alert templates and override them, aircraft should inherit `^Helicopter`.

**Facings.** `^Helicopter` swaps in `ClassicFacingBodyOrientation`. The aircraft must
remove it with `-ClassicFacingBodyOrientation:` and then set
`BodyOrientation: CameraPitch: 120`, the same pattern as `FC.TANK`
(`rules/furnace.yaml:26`). The husk needs the same fix, because `^HelicopterHusk`
inherits `^ClassicFacingSpriteActor`. Without both, the non-classic 32-facing art is
quantized in the wrong directions.

`LandableTerrainTypes` (Clear, Rough, Road, Ore, Beach, Gems) matches the terrain types
in `tilesets/temperat-industrial.yaml`, so no tileset change is needed.

**Inherited behaviour to remove or override** (from `^NeutralPlane` / `^Plane` /
`^Helicopter` in `ra|rules/defaults.yaml`):

| Inherited | Problem | Action |
|---|---|---|
| `EjectOnDeath` (`PilotActor: E1`) | `E1` is Red Alert infantry, disabled in this mod | Remove, or point at a Furnace soldier once infantry exists |
| `Aircraft: Crushes: crate, mine, infantry` | Landing aircraft crush infantry | Owner decision (see Decisions needed) |
| `Capturable` / `CaptureManager` (when landed) | Landed aircraft can be captured | Remove, as the Furnace vehicles do (`-Capturable:`) |
| `Repairable: RepairActors: fix` | Points at the Red Alert repair pad | Point at the Refit Gantry (`FC.REFIT`) or remove |
| `Voiced: VoiceSet: GenericVoice` | Red Alert voice | Replace with a Furnace voice set |

| Trait | Needs this art |
|---|---|
| `Aircraft` (VTOL, `CanHover`) | Body `idle`, 32 facings |
| `WithIdleOverlay@ROTORAIR` / `@ROTORGROUND` | `rotor` spinning and `slow-rotor` or stopped. `WithIdleOverlay` already rotates the overlay's offset with the body, so a **flat blade disc needs only 1 direction** (Red Alert `lrotor.shp` is 1 × 4). 32 directions are needed only if the fans are tilted or the housings are asymmetric. Recommended: draw the fan housings on the body and overlay only the flat blade disc. |
| Landed state | No trait drives a landed pose by default. A gear-down pose needs a second body that turns on with a condition (`WithFacingSpriteBody@LANDED` with `RequiresCondition: !airborne`, and the main body turned off when landed). Otherwise cut it from the first pass. |
| `AttackAircraft`, `Armament`, `WithMuzzleOverlay` | `muzzle` per weapon, 8 directions is enough (Red Alert `hind` uses 8) |
| `AmmoPool` + `Rearmable` (`RearmActors: fc.liftdeck`, as `HELI` uses `RearmActors: hpad`) | No unit art; rearm animation sits on the Lift Deck (`WithResupplyAnimation`) |
| `SpawnActorOnDeath` | Husk actor (Red Alert pattern: `^HelicopterHusk`). The Red Alert husk reuses the unit's own `idle` and `rotor`; `FallsToEarth` handles the spin and the `UnitExplodeHeli` explosion. A separate wreck sprite is optional. |
| `LeavesTrails` (damaged) | Smoke trail (shared FX) |
| `Cargo` (Barge) | `unload` ramp 32 × 4 |
| Build palette | `icon` |

Frame: 128 × 128 RGBA, scale 0.5, offset 0,−7, ortho 4.9. The body uses 32 facings with
`UseClassicFacings: false`, which matches the current vehicles
(`sequences/motion-*.yaml`). Fans are a **separate overlay layer**, not baked into
the body; their direction count follows the fan overlay decision above (1 or 32).

## Deliverables per aircraft

| Item | Frames |
|---|---|
| Body `idle` | 32 × 1 |
| `rotor` (fast) | 1 × 4 (flat disc) or 32 × 4 (tilted fans) |
| `slow-rotor` / stopped | 1 × 1–4 (flat disc) or 32 × 1–4 (tilted fans) |
| `landed` *(optional, needs a conditional body)* | 32 × 1 |
| `muzzle` | 8 × 2–4 per weapon |
| Husk | Reuses `idle` + `rotor`; wreck sprite optional (32 × 1) |
| `unload` (Barge only) | 32 × 4 |
| `icon` | 1 |
| Blender sources | `art/source/aircraft/<unit>.blend` + `<unit>-animated.blend` |

## Pipeline to follow (existing pattern)

The closest models are the Lance (direction renders, weapon FX) and the vehicle 32-facing packers:

1. `tools/aircraft_visuals.py`: static design candidates plus a review board beside the vehicles and buildings
2. `tools/aircraft_animation.py`: fan loop, muzzle, landing gear; 32 facings
3. `tools/review_aircraft_animation.py`: native GIFs of flying, firing and landing; ownership board; manifest; isolation guard
4. Owner acceptance (README addendum)
5. `tools/pack_aircraft.py`: sheets plus `sequences/fc-aircraft.yaml` (the `fc-` prefix keeps it clearly apart from `ra|sequences/aircraft.yaml`)
6. Engine: `--check-missing-sprites`, then an air lab (Lua): take off, attack, rearm on the Lift Deck, get shot down by the Flak Stack and the Breacher, crash

## Suggested order

1. Draft Skimmer (proves the fan overlay, 32 facings, landing and rearming)
2. Anvil Gunship
3. Lift Barge (if approved; needs infantry in game first)

## Depends on

- **Buildings:** the Lift Deck (production, landing, rearming) and the Flak Stack (counter)
- **Soldiers:** the Coil Breacher (anti-air infantry), and the Barge's cargo
- **Everything else:** fan and engine loop audio, weapon sounds, tracer and induction-slug FX, crash FX, notifications, rules. The `Aircraft` tab already exists with Red Alert's stock fixed-wing jet icon; replacing it is optional and part of a whole-set restyle (see `support.md` section 3)

## Decisions needed

- Keep, rename or cut each aircraft? Include the Barge?
- Confirm fixed-wing aircraft are deferred.
- Should the Anvil require the Induction Laboratory?
- Fan overlay: flat blade disc (1 direction, recommended) or tilted fans (32 directions)?
- Landed / gear-down pose: keep (needs a conditional body) or cut?
- Aircraft repair: at the Refit Gantry, on the Lift Deck, or none?
- Should landing aircraft crush infantry?
- Aircraft queue speed: confirm `SpeedUp: false` (matching Building and Vehicle) as a mod-wide override.
- Gameplay values: cost, HP, armor, speed, cruise altitude, ammo, weapon, prerequisites.

## Boundaries

No commits. Don't run live Blender work without inspecting the session first. No map
regeneration. Don't change the existing roster's values.
