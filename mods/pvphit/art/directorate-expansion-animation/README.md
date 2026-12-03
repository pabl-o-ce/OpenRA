# Cinder Assault Carrier animation candidate

This is an offline animation quality target for the first Kiln Directorate
expansion candidate. It is artwork only. Cinder remains outside gameplay;
transport behavior, weapon rules, costs, prerequisites, footprint, and balance
are undefined.

The follow-up offline batch for the existing L-9 Lance Destroyer candidate is
documented in [`lance/README.md`](lance/README.md). It also remains outside
gameplay; no roster or weapon contract is defined there.

## Source and reproduction

The reviewed static model remains `../source/directorate-expansion/cinder.blend`.
The separate editable animated source is
`../source/directorate-expansion/cinder-animated.blend`. It retains the original
scene and materials, with editable actions and controls for belt travel, wheels,
restrained suspension, the pressure valve, paired nozzle recoil, and hot vapor.
Blender stores the movement and firing poses in the scene timeline. No particle
simulation or external cache is needed.

The saved-source renderer uses Blender 5.2.2 and the established 128×128 RGBA
vehicle camera, scale 0.5, offset `(0,-7)`, and orthographic scale 4.9. It renders
source directions 00, 04, 08, 12, 16, 20, 24, and 28, with −Y as forward. Each
frame lasts 40 ms. The movement loop has eight frames; valve and firing
presentation have twelve. Separate mechanics-only frames let reviewers see the
nozzle recoil and valve without vapor over them. The combined effect is brief,
pale hot vapor with a restrained amber core.

To create a new animated source, the renderer's `prepare` command appends the
static source and refuses to replace an existing animation source. To render
from the saved animation source into a fresh directory:

```sh
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/cinder_animation.py -- render \
  --output /absolute/path/to/new-render-directory
```

`start_render()` in Blender MCP provides the same saved-source workflow. Inspect
the active session and any registered render jobs first; never open over the
user's live file or start concurrent batches in one Blender instance. A render
directory is single-use and must not already exist.

## Review and evidence

`native-move.gif`, `native-fire-mechanics.gif`, and `native-fire.gif` show all
eight directions at 64×64 display size. `native-peak-discharge.png` and
`native-firing-phases.png` show the peak and timing. `native-ownership.png`
places every direction on ash and concrete with four illustrative ownership
colors. `native-rest-comparison.png` compares the original static and animated
rest renders. Boards are offline composites, not engine captures; recoloring
does not verify `PlayerColorShift`.

The `.work/` inputs below are git-ignored local evidence, so these commands
reproduce only on the recording machine or after regenerating those inputs.

Reproduce to a fresh directory, then compare saved-source pixels and validate
the render inventory. The recorded run also compares 104 representative frames
rendered in the connected Blender MCP session:

```sh
python3 mods/pvphit/tools/review_cinder_animation.py \
  --verification-dir mods/pvphit/.work/cinder-animation-20261030/reproduction \
  --mcp-verification-dir mods/pvphit/.work/cinder-animation-20261030/mcp-samples \
  --baseline mods/pvphit/.work/cinder-animation-20261030/baseline.json
```

The export manifest records frame hashes, decoded-pixel hashes, alpha bounds,
ownership-mask coverage, source and helper hashes, and the reproduction result.
The preservation record compares preexisting mod files with the captured
baseline. No runtime sequence, rule, weapon, map, or gameplay value is changed.
No in-game verification is claimed.

**Addendum 2026-11-10:** the native-size Cinder GIFs were reviewed and accepted by
the project owner as an offline animation candidate. This covers the look of the
animation only, not gameplay integration, balance or in-game behavior.

## Addendum 2026-12-03 — verification isolation

The reviewer now rejects a reproduction directory that is, or is inside, the reviewed art directory (`review_emplacement.isolated_verification`). The guard runs before any receipt is read or any file is written. Validation and board composition are unchanged. No artwork, frame, receipt, manifest or gameplay value changed. The `review_scripts` hash recorded in `export-manifest.json` describes the reviewer as it was when the evidence was made. It is linked to the current file through the dated [ledger](../../tools/tool-revisions.json). Both `--verification-dir` and `--mcp-verification-dir` are checked against `--art`.

- `review_cinder_animation.py`: `edf75b2f…` → `aad317cd…`

Known, not fixed here: the recorded `.work/cinder-animation-20261030/baseline.json` no longer matches the current tree (35 files changed by later, documented work, plus this reviewer revision). So a full re-run of this reviewer against that baseline stops with "Preexisting files changed". The guard was verified with `--validate-only`, the recorded reproduction, and an empty temporary baseline.

The offline Refit Gantry building animation (2026-12-03) is documented in
[`refit/README.md`](refit/README.md). It also remains outside gameplay.

The offline Induction Laboratory building animation (2026-12-03) is documented
in [`laboratory/README.md`](laboratory/README.md). It also remains outside gameplay.
