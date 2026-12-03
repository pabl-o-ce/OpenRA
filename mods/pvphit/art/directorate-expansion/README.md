# Kiln Directorate expansion candidates

Created 2026-10-29 following the request for additional Directorate units and
buildings. These are four original editable Blender models with offline art
reviews. They are not loaded by the live mod. Names and roles are proposals;
costs, prerequisites, footprints, weapons and other gameplay values are undefined.

| Candidate | Proposed purpose | Visual distinction |
| --- | --- | --- |
| Cinder Assault Carrier | Close-range pressure-projector assault against light targets | Broad low wedge, paired short nozzles, protected pressure vessels and offset crew capsule |
| L-9 Lance Destroyer | Deliberate anti-armor fire | Fixed casemate, long axial weapon and guarded induction coils |
| Refit Gantry | Vehicle repair support | Open service deck, four piers, overhead lifting carriage and tool cabinets |
| Induction Laboratory | Advanced technology | Offset control vault, horizontal coil chamber and upright shield fins |

The Cinder's proposed role is assault, with no transport capability defined.
The Lance is visually distinct from the turreted K-6. The Gantry's repair role
would complement Armor Works production; the Laboratory would need an explicit
tech-tree purpose before gameplay implementation.

## Review boards

- [Design review](design-review.png): enlarged presentation views.
- [Current roster comparison](native-roster-comparison.png): existing Scout,
  K-6, Headquarters and Generator beside the candidates at the same export scale.
- [Ownership and ground](native-ownership.png): four illustrative player colors
  on existing ash and concrete tiles.
- [Eight vehicle directions](native-directions.png).
- [Building damage](native-damage.png).

View native boards at 100%. These are offline composites, not game captures.
The color samples use the established review helper's HSV mask recoloring,
not the engine's PlayerColorShift. Hero views use a red presentation material.
The candidate sprites retain a separate green ownership mask.

The pale armor and ownership panels remain legible on both ground samples.
Side views make the Lance's long weapon particularly distinct. The Gantry's
open center differentiates it from the enclosed existing production buildings.
Localized building damage is visible but subtle at native size; operating and
damage effects should be reviewed together during subsequent production.

## Source and export contract

Editable sources are in `../source/directorate-expansion/`:
`cinder.blend`, `lance.blend`, `refit.blend`, and `laboratory.blend`.
Each contains a separate owned scene, editable parts, a ground anchor,
materials, camera and studio lights. Machinery parts and pivots are prepared
for later animation; no movement or operating animation is delivered here.
Cinder and Lance animation candidates followed separately; see
[../directorate-expansion-animation/](../directorate-expansion-animation/README.md).

| Family | RGBA frame | Intended scale | Intended offset | Camera ortho scale |
| --- | --- | --- | --- | --- |
| Vehicles | 128 x 128 | 0.5 | 0,-7 | 4.9 |
| Buildings | 256 x 256 | 0.5 | 0,-14 | 9.8 |

Vehicle samples cover eight directions at 45-degree intervals. Building samples
cover intact and damaged states in the default orientation. Each asset also
has one 640 x 640 hero render. These are individual PNGs, not packed runtime
sheets. The existing refined studio, lighting and material family are reused.

## Verification and reproduction

`export-manifest.json` records source, renderer, helper, reference and product
hashes, decoded pixel hashes, alpha bounds and ownership-mask counts.
All 24 review renders passed dimension, alpha-margin and mask checks. The eight
vehicle directions are distinct. Each building's damage state differs from its
intact state. Eight fresh renders loaded from the saved sources match the
original decoded RGBA pixels exactly: two directions per vehicle and both states
per building.

Reproduction is retained at
`../../.work/directorate-expansion-20261029/reproduction/`.
The comparison composer initially referenced a nonexistent motion-family Scout
turret. It was corrected to the active `art/vehicles/scout/turret.png` layer;
no source art or runtime sequence was changed for that correction.

For a new reproduction, inspect the live Blender connection and other render
batches first. Import `tools/directorate_expansion_visuals.py` into a fresh Python
module in Blender, retain it in `bpy.app.driver_namespace`, call `load_sources()`,
then `start_render('/absolute/path/to/a/new/output', verify=True)`. Omit `verify`
to render the full review batch. Wait for `render-status.json` to report
`running: false` and `error: null`. Do not call `build()` to reproduce saved
sources; it creates geometry and refuses to overwrite existing sources.
The loader appends owned scenes without replacing the active file. The renderer
restores scene transforms, materials, render settings and the active scene.

The `.work/` inputs below are git-ignored local evidence, so these commands
reproduce only on the recording machine or after regenerating those inputs.

From the repository root, regenerate and validate the review boards with:

```sh
python3 mods/pvphit/tools/review_directorate_expansion.py \
  --verification-dir mods/pvphit/.work/directorate-expansion-20261029/reproduction
```

`preservation.json` records the comparison against all 4,531 preexisting mod
files, excluding `.work` and Python caches. Existing uncommitted work is retained.
No runtime YAML, map, existing asset or gameplay value was changed. No in-game
verification is claimed for these new candidates.

## Remaining production

Design review comes before full facing sets, movement, firing and operating
loops, construction, wrecks, icons and audio. Gameplay integration needs defined
roles and provisional balance values, focused packing, engine sprite checks and
isolated in-game tests. Native ownership and combined battlefield readability
must then be checked in the engine. Step 7 remains incomplete; this offline
batch does not change release readiness.

## Addendum 2026-12-03 — tool hardening

`review_emplacement.py`, recorded under `review_scripts` here and in the Cinder/Lance animation manifests, gained an isolated-verification guard for the Gatewatch review; the shared board helpers used here are unchanged. Those recorded hashes are not enforced. The directorate/Cinder/Lance reviewers were not changed.

No artwork, frame, sheet, sequence, rule, map or recorded receipt/manifest changed. Hashes recorded here describe the tools as they were when the evidence was made; validators accept them only through the dated ledger. Revised tools ([ledger](../../tools/tool-revisions.json)):

- `review_emplacement.py`: `2480fa2a…` → `8a1a545a…`

## Addendum 2026-12-03 — verification isolation

This supersedes the earlier addendum's statement that the directorate reviewer was not changed. The reviewer now rejects a reproduction directory that is, or is inside, the reviewed art directory (`review_emplacement.isolated_verification`). The guard runs before any receipt is read or any file is written. Validation and board composition are unchanged. No artwork, frame, receipt, manifest or gameplay value changed. The `review_scripts` hash recorded in `export-manifest.json` describes the reviewer as it was when the evidence was made. It is linked to the current file through the dated [ledger](../../tools/tool-revisions.json).

- `review_directorate_expansion.py`: `6bc22c56…` → `968e1c7b…`

This reviewer is also listed in the git-ignored `.work/cinder-animation-20261030/baseline.json`. That baseline already differed from the tree in 35 files before this change.
