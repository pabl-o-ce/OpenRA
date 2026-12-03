# Gatewatch Twin Sentry

Original Kiln Directorate defensive-emplacement artwork, authored in Blender
5.2.2 LTS. This is an **offline design review**, not a playable roster addition.
Its perimeter-defense role is visual intent; costs, weapon statistics, production,
collision, power, and a gameplay footprint have not been defined.

> **Later integration:** this review batch is superseded for runtime use by the
> approved Gatewatch integration (32-facing sheets, actor rules, weapon and
> sequences); see [the runtime pipeline](../gatewatch-runtime/README.md). This
> document remains the record of the offline review.

Review the [intact/damaged model board](design-review.png),
[eight native-size aiming directions](native-directions.png),
[four ownership colors on ash and concrete](native-ownership.png), and
[native roster comparison](native-roster-comparison.png).

## Design and source ownership

The low octagonal footing supports an iron turntable, twin short ballistic guns,
covered ammunition feeds, four anchored ceramic buttresses, and a rear ammunition
vault. The paired barrels and low silhouette distinguish it from the K-6's single
induction gun and the mortar's upright pressure cradle. Pale refractory armor,
oxide heat shields, amber work lights, separate ownership enamel, and the
three-upright Directorate mark follow the existing refined models. No induction
glow or new effect language is introduced.

The [editable source](../../source/emplacements/gatewatch-sentry.blend) contains
one owned scene with 85 objects, including the camera and studio lights. Ground
and turret anchors are separate; the foundation remains fixed when aiming.
Meshes and materials retain descriptive names. Material roles use `fc_material`;
`fc_root` identifies anchors. Damage uses reversible `fc_damage_hide`,
`fc_damage_only`, `fc_damage_tilt`, and `fc_damage_scorch` properties relative to
the saved rest pose. The damaged form loses its right cheek plate, exposes the
feed/trunnion mechanism, retains a broken armor fragment, and bends one rear heat
shield. This is a damaged-form study, not a destroyed wreck or animation.

The source is saved intact, with the turret facing -Y. The original default live
scene is preserved. Existing building, vehicle, terrain, and effect sources are
not rebuilt or modified.

## Review contract

- Sixteen untrimmed 256x256 RGBA frames: intact and damaged at source facings
  `0,4,8,12,16,20,24,28`, corresponding to +Z angles `0,45,...,315` degrees.
- Orthographic scale 9.8; native preview scale 0.5; provisional building offset
  `(0,-14)`. The base is approximately two ground cells wide in the preview;
  this does not establish collision, passability, or a gameplay footprint.
- Two 768x768 presentation renders at source facing 28, orthographic scale 6.6.
  Presentation ownership enamel is red. Only the large model-board compositions
  crop the transparent presentation margins; native frame canvases are untrimmed.
- Cycles CPU, 24 samples, denoising, seed 91, established studio lighting and
  color management. Source and script hashes are in `export-manifest.json`.
- Color boards use an illustrative HSV replacement restricted to the established
  green mask range. Non-mask RGB and alpha remain unchanged. They are **not**
  engine `PlayerColorShift` validation. The source contains no cyan induction
  material surfaces; the amber lamps and other non-mask surfaces remain intact.
- Native boards use the existing ground atlas, K-6 body/turret and generator
  artwork as references. They are composited render boards, not game captures.

No OpenRA runtime sheets, embedded sequence metadata, actor rules, maps, sidebar
icons, audio, construction stages, firing loops, or operating loops are supplied
in this milestone. Frame filenames are source directions, not engine-order
indices. Full 32-direction exports and in-game acceptance were delivered later by
the [runtime integration](../gatewatch-runtime/README.md).

## Reproduction through Blender MCP

Inspect the connection, open scene, unsaved work, render jobs and timer batches
first. Never open a file over a user's live scene. Use a fresh module and retain
it in the driver namespace so the render-busy checks can find it:

```python
import bpy, importlib.util
p = '/absolute/path/to/OpenRA/mods/pvphit/tools/emplacement_visuals.py'  # your checkout
spec = importlib.util.spec_from_file_location('fc_gatewatch_export', p)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
bpy.app.driver_namespace['fc_gatewatch_export'] = m
result = m.load_source()
```

`build()` is first creation only and refuses to overwrite any existing source.
`load_source()` appends the saved scene without regenerating geometry or resaving
the file. Export through the loaded module; do not call earlier asset builders.
For intentional source edits, preserve the previous file and save only the owned
scene and its dependencies, not the entire live multi-scene session.

Run these separately, checking completion and inspecting the samples between them:

```python
result = m.start_render('samples')  # front, side, rear: 3 native-resolution frames
# Wait for samples-status.json: running false, error null, done == total == 3.
result = m.start_render('review')   # 16 directional/state frames and 2 heroes
# Wait for review-status.json: running false, error null, done == total == 18.
```

Never overlap batches or edit pass-owned scenes while rendering. The exporter
restores object poses/materials/visibility, render settings, camera scale, and
the previously active scene on completion or render failure. Invalid output
directories are rejected without leaving a phantom busy batch.

Load the source into another fresh module, then render reproduction samples:

```python
result = m.start_render(
    'verify',
    output='/absolute/path/to/OpenRA/mods/pvphit/.work/gatewatch-reproduction')
```

After the three verification renders finish, run from the repository root:

```sh
python3 mods/pvphit/tools/review_emplacement.py \
  --verification-dir mods/pvphit/.work/gatewatch-reproduction
```

The composer requires ImageMagick and the Python standard library; it does not
need Pillow or the engine utility. It validates exact frame inventory, full
RGBA canvases and alpha margins, eight distinct aims per state, differing damage
states, source/script receipts, mask-only recoloring, and decoded RGBA equality
for the three reproduction views. `--validate-only` checks without writing boards
or the manifest. Packing into the mod is deliberately not part of this tool.

## Acceptance boundary

The review establishes source editability, repeatable rendering, native-size
shape/color review, and preservation of the existing asset families. Consult
`export-manifest.json` and `validation.json` for this batch's measured results.
It does not establish in-game layering, engine ownership colors, combat behavior,
balance, hardware accessibility, or human art approval. Existing Step 7 NO-GO
status, failed environment evidence, and the unapplied fixture patch remain
unchanged. No publication or deployment is included.

## Addendum 2026-12-03 — tool hardening

verify renders now require an explicit output outside this directory, and `review_emplacement.py` rejects a `--verification-dir` at or inside it. `--validate-only --verification-dir .work/gatewatch-reproduction` still reproduces frames 00/08/16.

No artwork, frame, sheet, sequence, rule, map or recorded receipt/manifest changed. Hashes recorded here describe the tools as they were when the evidence was made; validators accept them only through the dated ledger. Revised tools ([ledger](../../../tools/tool-revisions.json)):

- `emplacement_visuals.py`: `601a5e45…` → `43519f9b…`
- `review_emplacement.py`: `2480fa2a…` → `8a1a545a…`
