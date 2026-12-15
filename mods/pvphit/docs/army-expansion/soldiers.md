# Planning context — Soldiers (infantry)

Part of [army-expansion-asset-plan.md](../army-expansion-asset-plan.md). This is a
self-contained brief for planning the infantry category on its own.
Status: **scope approved 2026-12-03** (see "Decided"). Gameplay values are still undefined.
Progress: the first block-model designs and Trooper animation were **rejected** by the owner
(2026-12-03) and kept only as evidence. The infantry is being rebuilt as **Kiln Wardens**
(`docs/infantry-art-direction.md`): Phase A Line Trooper look accepted (2026-12-03,
`art/army-expansion-infantry/warden-design/`); Phase B Coil Breacher and Foundry Engineer done
(`art/army-expansion-infantry/warden-roster/`); then the owner asked for metal instead of white:
all three in **gunmetal + brass**, accepted (`art/army-expansion-infantry/warden-metal/`). Phase C
animation of all three accepted 2026-12-03 (`art/army-expansion-infantry-animation/warden/`). Runtime sprite sheets packed
2026-12-03 (`art/army-expansion-infantry-runtime/`, `tools/pack_infantry.py`). Gameplay values and
voices accepted and **wired** 2026-12-03 ([`soldier-values-proposal.md`](soldier-values-proposal.md),
lab: [`../validation/infantry-lab/`](../validation/infantry-lab/README.md)). Next: human playtest and listening.

## Goal

Give the Kiln Directorate its first foot soldiers. Today there is **no infantry at all**.
The `Infantry` queue already exists (inherited from `ra|rules/player.yaml`) and the chrome
already has an Infantry tab, but nothing can be built from it: every Red Alert infantry
actor is disabled with `Prerequisites: ~disabled` in the map-scoped `rules/slice.yaml`,
which `tools/build_maps.py` generates. New soldiers only need `Buildable: Queue: Infantry`;
no queue has to be added, and `slice.yaml` must not be hand-edited.

## Proposed roster

| ID | Name | Role | Weapon | Silhouette |
|---|---|---|---|---|
| `FC.TROOPER` | Line Trooper | Basic anti-infantry | Carbine | Ceramic chest plate, short carbine, rebreather |
| `FC.BREACHER` | Coil Breacher | Anti-armor **and** anti-air | Shoulder induction launcher | Long tube, cyan coil glow, backpack cell |
| `FC.ENGINEER` | Foundry Engineer | Captures and repairs buildings | None | Tool rig, amber work lamp |
| `FC.TENDER` *(optional)* | Field Tender | Heals infantry | None | Kit pack, cyan scanner |

The silhouettes must stay readable at about 24–32 px tall on the ash and concrete ground.
Each soldier needs one distinct shape (tube, tool rig, pack) that still reads with
ownership colors applied.

## Visual rules (inherited)

- Materials: pale ceramic plates, structural iron, oxide heat shields
  (`docs/vehicle-art-direction.md`, `docs/core-building-art-direction.md`).
- Amber work lights and cyan induction glow are separate from the green ownership mask.
- Ownership color: green mask recolored by the `furnace-player` palette. Reviews use the
  HSV mask helper, which does **not** verify the engine's `PlayerColorShift`.
- Deaths: no gore. Plates and helmet fall away, and the body collapses.

## Technical shape (OpenRA)

Reference: `mods/ra/rules/defaults.yaml` `^Infantry` / `^Soldier`, and `mods/ra/sequences/infantry.yaml` (`e1`).

**Base template.** The existing Furnace vehicles inherit Red Alert templates and override
them (`FC.TANK` inherits `^TrackedVehicle`, sets `BodyOrientation: CameraPitch: 120`,
removes `MustBeDestroyed` and `Capturable`). Soldiers should do the same with `^Soldier`
(which inherits `^Infantry`). Things `^Infantry`/`^Soldier` bring that need a decision:

- `Voiced: VoiceSet: GenericVoice` and `DeathSounds@BURNED` / `@ZAPPED` (voices `Burned`,
  `Zapped`): replace with a Directorate voice set, or remove.
- `Parachutable` and `WithParachute` (a `corpse` sequence plus Red Alert `parach` art and
  sounds): remove both unless needed.
- `Cloneable`, hospital and experience overrides: keep or remove per design.
- `WithInfantryBody: StandSequences: stand,stand2` (from `^Soldier`): render a `stand2`
  or override `StandSequences` to just `stand`.

| Trait | Needs these sequences |
|---|---|
| `WithInfantryBody` | `stand` (+ `stand2` unless overridden), `run` (`MoveSequence`), `shoot` (`DefaultAttackSequence`), `idle1`/`idle2` (`IdleSequences`) |
| `TakeCover` *(if kept)* | The `prone-` prefix on body sequences: `prone-stand`, `prone-run`, `prone-shoot`. Any that are missing fall back to the standing sequence (`WithInfantryBody` checks for the prefixed sequence first), so `prone-stand2` is optional. `liedown` and `standup` are not used by the engine |
| `WithDeathAnimation` | Red Alert maps `DeathTypes` to numbers: `die1` Default, `die2` Bullet, `die3` SmallExplosion, `die4` Explosion, `die5` Fire, `die6` Electricity, plus `die-crushed` (`CrushedSequence`). Either render all seven or override the mapping to fewer |
| `QuantizeFacingsFromSequence` (`Sequence: stand`) | 8 facings (Red Alert convention) |
| Muzzle flash | Drawn into the `shoot` frames, as Red Alert infantry do. A separate `muzzle` sequence is needed only if `WithMuzzleOverlay` and `Armament: MuzzleSequence` are chosen on purpose |
| Build palette | `icon` |
| `Crushable`, `Passenger` | No art, but needed for the Barge and for vehicles crushing infantry |

Fire and electric deaths only appear if weapons use `FireDeath` / `ElectricityDeath`.
Today the only `DamageTypes` set in `weapons/` (pvphit) is `ExplosionDeath`, so the
Cinder, Lance and coil weapons must be given those damage types for those deaths to play.

Frame (owner, 2026-12-03, Kiln Warden redesign): **80 × 80** RGBA at scale 0.5, 8 facings, so
heavy pauldrons, oversized weapons and death poses fit. Vehicle pixel density is kept (128 px
over ortho 4.9, so ortho 3.0625 for 80 px); renders are supersampled 4× and downscaled. Target
soldier height about 2.3–2.4 Blender units (about 28 px on screen). The earlier 64 × 64 / 2.2 BU
choice from the Phase 0 size test (`art/army-expansion-infantry/size/`) is superseded.

## Deliverables per soldier

| Sequence | Frames |
|---|---|
| `stand` (+ `stand2` unless overridden) | 8 × 1 |
| `idle1`, `idle2` | 1 × 12–16 (single facing, as in Red Alert; 8 facings only if chosen) |
| `run` | 8 × 6 |
| `shoot` | 8 × 4–8 (none for the Engineer and Tender) |
| `prone-stand` / `prone-run` / `prone-shoot` | 8 × 1 / 6 / 4–8 *(only if TakeCover is kept)* |
| `die1`–`die6` + `die-crushed` | 1 × 8–12 each (fewer if the death mapping is overridden) |
| `muzzle` | Drawn into `shoot`; a separate sequence only if `WithMuzzleOverlay` is chosen |
| `icon` | 1 |
| Blender source | `art/source/infantry/<unit>.blend` |

**Shared, built once:** a Directorate infantry rig/skeleton (proportions, armor slots,
weapon socket, action library). Units 2–4 reuse it, which makes them much cheaper.

## Pipeline to follow (existing pattern)

Model these on the Cinder and Lance tools, which are the closest match (rigged actions → frames):

1. `tools/infantry_visuals.py`: build and render static design candidates (see `directorate_expansion_visuals.py`)
2. Design review board: soldiers beside the Scout, K-6 and buildings at native scale (`native-roster-comparison.png` pattern)
3. `tools/infantry_animation.py`: `prepare` / `render --output <fresh dir>` (see `cinder_animation.py`)
4. `tools/review_infantry_animation.py`: native GIFs, ownership board, manifest, preservation record, `--verification-dir` isolation guard
5. Owner acceptance of the native GIFs, recorded as a README addendum
6. `tools/pack_infantry.py`: sprite sheets plus `sequences/fc-infantry.yaml` (the `fc-` prefix avoids the same name as `ra|sequences/infantry.yaml`; sequences use `UseClassicFacings: false` like the vehicles)
7. Engine: `--check-missing-sprites`, then a Lua lab (see `gatewatch_lab.lua`) that checks walking, firing, prone (only if TakeCover is kept), deaths and crushing

Record tool revisions in `tools/tool-revisions.json` and check them with `tools/provenance.py`.

## Suggested order

1. Rig plus Line Trooper (proves the whole chain end to end)
2. Coil Breacher
3. Foundry Engineer
4. Field Tender (if approved)

## Depends on

- **Buildings:** the Muster Hall (production exit, rally point). It blocks only production:
  the engine lab can spawn soldiers directly, so the Trooper chain is not blocked.
- **Everything else:** voices, weapon sounds, muzzle and impact effects, a Directorate-styled
  replacement for the existing Infantry tab icon (optional), fluent strings, rules

## Decided (owner, 2026-12-03)

- Roster: Line Trooper, Coil Breacher, Foundry Engineer. Field Tender deferred.
- No TakeCover (prone) for now; it can be added later without redoing other sequences.
- Idles: 1 facing (Red Alert style).
- Deaths: 3 + crushed — shot/explosion collapse, burned (fire), electrocuted, plus
  `die-crushed`. The remaining `DeathTypes` are mapped onto these three.
- Palette: **gunmetal + brass** (owner, 2026-12-03): forged gunmetal plates, blackened steel, brass
  trims; team colour and amber/cyan glows unchanged.
- Style: **Kiln Wardens** — heavy armour plate, layered pauldrons, crested grille-faced
  helmets, heat-cloth tabards with the Directorate badge, chimney stacks (`docs/infantry-art-direction.md`).
- Size: 80 × 80 frame, about 2.3–2.4 BU soldier (replaces the earlier 64 × 64 / 2.2 BU).
- Muzzle flash: drawn into the `shoot` frames (no `WithMuzzleOverlay`, no `muzzle` sequence).
- Death types: Cinder weapons deal `FireDeath` (burned art); Lance and coil/induction weapons deal
  `ElectricityDeath` (electrocuted art). Sequences keep Red Alert numbering: `die1`–`die4` shot/explosion,
  `die5` burned, `die6` electrocuted.
- Foundry Engineer: consumed on capture (Red Alert style).
- Packing: sprites only for now; sheets and a draft sequence file sit next to the art, not loaded by the mod.

## Decisions needed

- Nothing blocking. Balance and voices are provisional until a human playtest and listen.

## Boundaries

No commits. Don't run live Blender work without inspecting the session first. No map
regeneration. Don't change the existing roster's values.
