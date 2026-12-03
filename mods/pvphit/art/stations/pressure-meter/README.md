# Pressure Meter — income station art review

This page records the offline artwork review for the two existing capturable
income stations. It refines the saved facility model into the current Kiln
Directorate material language. That review did not replace the live sprites.
The approved art is now integrated through the separate
[runtime pipeline](../pressure-meter-runtime/README.md); the source and review
renders below remain preserved.

Review the [intact/damaged design](design-review.png),
[native before/after comparison](native-comparison.png),
[neutral and four ownership colors](native-ownership.png), and
[native cooling loop](native-operation.gif). Color boards are illustrative mask
previews, not engine captures or player-palette acceptance.

## Design and preserved role

The existing square plinth, relay housing, meter head, and mast remain the basis
of the silhouette. Additions include protected pressure risers, ceramic corner
buttresses and deck, oxide heat shields, paired mechanical gauges, hooded amber
lamps, service hardware, and three upright Directorate bars. Broad front/roof
enamel panels carry ownership independently of the work lights. The cooling
rotor is cosmetic; its movement does not signal income or capture progress.

Damage removes the right buttress and riser cap, exposes the pressure hardware,
bends its shield, displaces a ceramic fragment, and tilts the mast with its
fittings attached. Soot stays local to damaged hardware.

No actor, rule, sequence, map, economy, or capture setting is changed. The existing
`FC.FACILITY` contract remains a 2x2 `xx xx` footprint, 150,000 HP, Concrete armor,
four-cell vision, and 25 credits per 125 ticks after the initial 125-tick delay.
Both Pressure Station Nine locations remain `(48,18)` and `(48,78)`.

## Source ownership and reproduction

The original `art/source/roster/facility.blend` is unchanged. That legacy file
contains several scenes; only `Directorate - facility` is selected by the new
refinement script. It does not run `render_roster.py` or rebuild other assets.
The new editable source is `art/source/stations/pressure-meter.blend`, containing
one owned scene, separate materials, a ground anchor, a cooling rotor, and a
mast damage pivot. Original hidden badge meshes are retained in the new source.

Before using Blender MCP, inspect live render jobs, timer batches, unsaved work,
and the active scene. Import `tools/station_visuals.py` into a fresh module and
retain it in `bpy.app.driver_namespace`. Use `load_source()` to preserve edits.
`prepare_source()` is for first creation only and refuses an existing source.
It copies the current saved facility scene and adds the refinement; it never
saves over the original.

Run `start_render('samples')`, inspect intact/damaged frames at native size, then
run `start_render('review')`. Wait for each status file to report no running job,
no error, and `done == total` before starting another batch. Review produces eight
256x256 RGBA operation frames and two 768x768 hero images. Source frames retain
the building camera scale 9.8 and are previewed at scale 0.5, offset `(0,-14)`.
The four-frame cooling study uses 80 ms per frame. Hero views use camera scale
6.6 and rotate the ground anchor for inspection only.

For a saved-source check, load the source into a fresh module and call
`start_render('verify', output='/absolute/new/reproduction/directory')`. This
rerenders intact and damaged frame zero without saving over the source.

```sh
python3 mods/pvphit/tools/review_station.py --verification-dir /absolute/new/reproduction/directory
```

The reviewer checks RGBA canvas/margins, distinct operating frames, damage
differences, mask presence, source/script receipts, and pixel-identical saved-source
reproduction. It writes the boards and [export manifest](export-manifest.json).
Exports restore the prior scene, transforms, visibility, materials, and camera.
The [preservation record](preservation.json) checks all preexisting repository
files against the start-of-batch baseline.

## Review-stage limits

The review batch had no runtime pack or integration. The subsequent approved
integration verifies neutral and player ownership colors in-game, damage
selection, capture by the surviving scout, income timing, and unchanged resolved
gameplay rules; see the runtime pipeline above. No new unit, map, mechanic,
capture animation, or construction behavior was introduced.
Step 7 acceptance and its retained environment failure remain unchanged.

## Addendum 2026-12-03 — tool hardening

`station_visuals.py` verify renders now require an explicit output outside this directory, and `review_station.py` rejects a `--verification-dir` at or inside it and raises explicit errors instead of `assert`. The recorded reproduction was already isolated (`.work/station-source-final-reproduction`).

No artwork, frame, sheet, sequence, rule, map or recorded receipt/manifest changed. Hashes recorded here describe the tools as they were when the evidence was made; validators accept them only through the dated ledger. Revised tools ([ledger](../../../tools/tool-revisions.json)):

- `station_visuals.py`: `81fd7f45…` → `71470592…`
- `review_station.py`: `e985ad34…` → `01e6eaf1…`
- `emplacement_visuals.py`: `601a5e45…` → `43519f9b…`
- `review_emplacement.py`: `2480fa2a…` → `8a1a545a…`
