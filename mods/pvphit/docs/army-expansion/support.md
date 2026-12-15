# Planning context — Everything else (FX, audio, UI, data, engine checks)

Part of [army-expansion-asset-plan.md](../army-expansion-asset-plan.md). This is a
self-contained brief for the shared work that the soldier, aircraft and building
categories all need. Status: **proposal, not approved.**

## Goal

Everything that isn't a unit or building model but is needed to play them: weapon
effects, audio, UI, text, rules and sequences, packing, and in-engine verification.
It also covers what Cinder and Lance still need before they can enter gameplay.

## 1. Weapon and effect visuals

Existing pattern: `tools/weapon_visuals.py`, `pack_weapon_visuals.py`,
`preview_weapon_visuals.py`; images `fc-*-shot`, `fc-*-impact`, `fc-*-death`
(`sequences/motion-effects.yaml`).

| Effect | For | Notes |
|---|---|---|
| Carbine tracer + spark puff | Trooper | May reuse the Scout impact; check at infantry scale |
| Coil bolt + ground hit + air burst | Breacher | Must read as anti-air when it hits an aircraft |
| Chin-gun tracer | Skimmer | |
| Induction slug + medium blast | Anvil | Cyan, distinct from the Lance's |
| Flak shell + air burst | Flak Stack | |
| Pressure jet + impact | Cinder | Still missing |
| Aircraft crash explosion + smoke trail | All aircraft | Smoke trail used by `LeavesTrails` |
| Infantry hit/death FX | Soldiers | Electric and fire death overlays, if not baked into `die*` |
| Repair sparks | Refit Gantry | Only if the repair role is kept |

## 2. Audio

Existing: `audio/voices.yaml` (`FurnaceVehicle`, which uses only `acknowledge` and
`mechanism`), `audio/notifications.yaml`, wavs in `audio/` (`acknowledge`, `impact`,
`induction`, `mechanism`, `mortar`, `scout`). The current wavs are original synthesized
sounds.

`audio/notifications.yaml` is **generated** by `tools/build_presentation.py` ("PvPHit-wide
speech arbitration"). Notification changes go through that tool, not hand edits.

| Item | Count |
|---|---|
| Infantry voice set: select / move / attack / die | 4–6 lines each, one shared set or one per unit |
| Aircraft voice set (or reuse `FurnaceVehicle`) | 4–6 lines |
| Weapon fire sounds | Carbine, coil launcher, chin gun, induction cannon, flak, Cinder, Lance |
| Aircraft fan loop, takeoff, landing | 3 |
| Building sounds: Muster door, Lift Deck rearm, Flak fire | 3 |
| Notifications | See the table below |

Notification status today:

| Notification | Status | Work |
|---|---|---|
| `UnitReady` | Has a custom wav (`presentation/unit-ready.wav`) | Reuse for infantry and aircraft, or add an "aircraft ready" variant |
| `BaseAttack` | Has a custom wav (`presentation/base-attack.wav`) | None |
| `UnitLost`, `AirUnitLost` | Exist but silent (priority 0, no sound) | Add sounds |
| `Training` | Exists but silent. It is the Infantry queue's `QueuedAudio`, so queuing a soldier makes no sound | Add a sound |
| "Base under air attack" | Not a Red Alert notification | Needs a custom notification and trigger, or drop it |

Audio still needs human listening acceptance (Step 7 gate). Sources must be original or
cleared for use.

## 3. UI and text

- Production tabs: the chrome **already has** Infantry and Aircraft tabs
  (`chrome/ingame-player.yaml`, `ImageCollection: production-icons`). Checked 2026-12-03:
  - **Every tab uses stock Red Alert icons**, including the Building and Vehicle tabs in
    use today. `pvphit` loads `ra|uibits` and does not override `production-icons`, so
    the icons come from `ra/uibits/glyphs.png` (plus `-2x`, `-3x`): house, shield,
    soldier, tank, fixed-wing jet.
  - Only the button frames are Kiln-styled: `AddFactionSuffixLogic` turns
    `sidebar-button` into the `sidebar-button-kiln*` images in `chrome-presentation.yaml`.
  - **No work is required**: Infantry and Aircraft will match the existing tabs.
  - Optional: the Aircraft icon is a fixed-wing jet, which doesn't fit a ducted-fan VTOL
    air force. Swapping only that icon would clash with the other stock icons, so the
    real choice is keep Red Alert's icons, or restyle the whole set (five tabs × normal,
    disabled and alert × 1×, 2× and 3×) in the Foundry style
    (`docs/presentation-art-direction.md`).
- Build palette icons: delivered per unit and building, but checked here together for consistency
- Fluent strings (`fluent/`): `actor-fc-*.name` / `.description` for every new actor
- Encyclopedia or tooltip text, if used

## 4. Data, rules and sequences

The `Infantry` and `Aircraft` queues **already exist**: `ra|rules/player.yaml` defines
`ClassicProductionQueue@Infantry` and `@Aircraft` with no faction restriction. Nothing
needs to add them. New actors only need `Buildable: Queue: Infantry` or `Queue: Aircraft`.

`rules/slice.yaml` is **generated** by `tools/build_maps.py` and copied into each map
(map-scoped rules). Changing it means regenerating the maps, which the boundaries below
forbid. Put new overrides in a mod-wide rules file instead.

| File | Change |
|---|---|
| Mod-wide rules file (not `slice.yaml`) | `SpeedUp: false` on `ClassicProductionQueue@Infantry` and `@Aircraft`, to match the slice's Building and Vehicle queues. The Red Alert infantry and aircraft are already disabled in the slice |
| New `rules/fc-infantry.yaml`, `rules/fc-aircraft.yaml`, and building entries | Actors from the category briefs; `^FC*` base templates for infantry and aircraft. The `fc-` prefix avoids the same names as `ra\|rules/infantry.yaml` and `aircraft.yaml`, which `mod.yaml` already loads |
| `weapons/` | New weapon definitions (values from the owner) |
| New `sequences/fc-infantry.yaml`, `sequences/fc-aircraft.yaml` | Generated by the packers; same naming reason as above |
| `mod.yaml` | Register the new rules, sequences and weapons files |
| Bot / AI | **Deferred.** Every generated map sets `AllowBots: false`, so the bot can't play these maps yet |
| `tools/tool-revisions.json` | One entry per new or changed tool |

## 5. Verification

- Engine: `dotnet bin/OpenRA.Utility.dll pvphit --check-missing-sprites`
- Lua labs (pattern: `gatewatch_lab.lua`, `station_lab.lua`): infantry lab, air lab, production lab
- Battlefield readability board (`review_battlefield.py`) with the infantry and aircraft mixed in
- Two-client and replay checks (`run_multiplayer_checks.py`)
- Packaging: the real script is `packaging/build_furnace_candidate.py` **at the repo
  root** (committed in `fed2c328ec`); the copy in `.work/step7-candidates/` is a
  byte-identical snapshot the build saves into each candidate. How it selects files:
  - It builds from `git archive <commit>`, so only committed files can ship; the
    gitignored render frames never do.
  - There is **no per-file allowlist**. `packaging/pvphit_runtime.py` copies every file
    under `art/`, `audio/`, `chrome/`, `fluent/`, `rules/`, `sequences/`, `tilesets/` and
    `weapons/` whose extension matches (`.png`, `.yaml`, `.wav`, …), skipping only
    `source/` folders and dot-folders.
  - So committed review images ship too: about 870 committed PNGs under `art/` (~32 MB)
    are not referenced by any sequence, chrome, rules or tileset file (approximate count),
    mostly offline animation frames, review boards and previews. GIFs are excluded by
    extension.
  - Every infantry and aircraft review board committed under `art/` will ship the same
    way, unless `pvphit_runtime.py` is changed to skip review folders (owner decision).
- Provisional balance plus a human playtest (`docs/first-human-playtest.md`)

## 6. Cinder and Lance completion (art already accepted)

Done (committed locally in `6fc12b73e3`, 2026-12-03; the render frames themselves are gitignored):

- 32-facing renders plus a soot wreck layer, from `tools/expansion_runtime_render.py`
  (it wraps the unchanged `cinder_animation.py` / `lance_animation.py`), in
  `art/directorate-expansion-runtime/<unit>/render/`: 704 Cinder and 968 Lance frames.
- They pass `tools/pack_expansion_vehicles.py` validation against the accepted
  8-direction export, within the owner-accepted Blender 5.2.2 → 5.3.0 tolerance (alpha
  ≤ 1 pixel per layer, RGB ≤ 9 levels). Cinder's move layer is exactly at 9.
- Review boards and icons for both units in `art/directorate-expansion-runtime/<unit>/`.
- Preservation baseline `.work/expansion-vehicles-20261203/baseline`
  (`tools/expansion_preservation.py`). The old Cinder reviewer baseline
  (`.work/cinder-animation-20261030/baseline.json`) does not need replacing; it only
  matters for re-running the 8-direction reviewers.

Remaining:

- Owner review of the 32-direction, wreck, icon and animation boards
- Gameplay values from the owner
- A fresh reproduction render into `.work/` (the earlier reproduction frames were
  cleaned up), then `pack_expansion_vehicles.py pack --reproduction <dir>` and
  `--validate-only`, which writes `sequences/expansion-vehicles.yaml`
- Rules, weapons, `mod.yaml` registration, engine lab, then a preservation compare
- Not covered yet: Cinder shot and impact effects, death effects, audio

## Order

Run this alongside the other categories. Each item starts as soon as the unit or building
it serves has accepted art.

| Phase | Work | Blocked on |
|---|---|---|
| S0 — now, no art needed | Choose the mod-wide rules file for queue overrides. Packaging script and tab icons were checked 2026-12-03 (sections 3 and 5) | Packaging and tab-icon decisions below |
| S1 — engine test (optional) | Temporary Trooper and Skimmer with placeholder sprites, in a lab plus `--check-missing-sprites`. Proves the queue, the production exit and pad rearming before any art | Owner OK on placeholders |
| S2 — Cinder/Lance | Renders, wrecks, icons and baseline are done (section 6). Left: reproduction render, pack, rules, lab, Cinder shot and impact | Owner review of the boards; gameplay values |
| S3 — effects | Per unit as its art is accepted; aircraft crash and smoke trail once the Skimmer exists | Accepted unit art |
| S4 — audio | Voices, weapon sounds, fan loop, building sounds, silent or missing notifications | Audio source, language and tone; listening sign-off |
| S5 — text and data | Fluent strings, weapon files, `mod.yaml` registration, `tool-revisions.json` | Weapon values |
| S6 — verification | Labs, readability board, two-client and replay checks, packaging, playtest | Everything above |

## Decisions needed

- Queue overrides: a mod-wide rules file (recommended), or allow map regeneration?
- May the S1 engine test use temporary placeholder sprites?
- One shared infantry voice set or one per unit? Which language and tone?
- Source of the audio (recorded, synthesized, licensed)?
- Keep or drop the "base under air attack" notification?
- Every weapon value (damage, range, reload, versus-armor modifiers).
- Packaging: keep shipping committed review images, or change `packaging/pvphit_runtime.py` to skip review folders?
- Tab icons: keep Red Alert's stock icons, or restyle the whole set in the Foundry style?

## Boundaries

No commits. No pushes or deployments. No version or result-contract changes. No map
regeneration. Keep the large existing uncommitted state.
