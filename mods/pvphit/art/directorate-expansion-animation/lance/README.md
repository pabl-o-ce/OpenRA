# L-9 Lance Destroyer animation candidate

This is an offline presentation study for the existing Kiln Directorate L-9
candidate. It does not integrate the vehicle into gameplay or define weapon
range, damage, reload, target classes, costs, prerequisites, footprint, or
balance.

## Editable source and export

The reviewed static design remains
`../../source/directorate-expansion/lance.blend`. The separate editable
animated scene is `../../source/directorate-expansion/lance-animated.blend`.
The animation adds circulating tracks, road wheel motion, restrained chassis
movement, guarded cyan coil charge, axial assembly recoil, a brief bore flash,
and an isolated ground-plane impact study. The impact is a visual sample only;
its placement does not define weapon range or damage.

The focused exporter is `../../../tools/lance_animation.py`. It renders
individual 128×128 RGBA frames at the established vehicle scale of 0.5, offset
`(0,-7)`, orthographic scale 4.9, and 40 ms per frame. Directions are source
facings 00, 04, 08, 12, 16, 20, 24, and 28, with −Y as forward. The batch has
336 frames: one rest pose, eight movement frames, eight charge frames, twelve
mechanics-only recoil frames, twelve discharge frames, and eight isolated
impact frames.

`prepare` builds the complete animated source from the static design in one
step. It refuses to overwrite an existing file, so rebuild into a new path:

```sh
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/lance_animation.py -- prepare \
  --source /absolute/path/to/new-lance-animated.blend
```

A source rebuilt this way renders all 336 frames identically to the saved
source. The earlier in-place `refine`, `repair-impact`, and `polish-fire` steps
are now part of `prepare` and were removed. The rearmost induction seam glows on
the brighter charge-ring curve. That began as shared material animation in the
old multi-step build, and `prepare` keeps it because the reviewed sequences show
it. `render` accepts the same `--source` option.

To reproduce the export from the saved animated source, choose a fresh output
directory:

```sh
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/lance_animation.py -- render \
  --output /absolute/path/to/new-render-directory
```

The same focused renderer can append the saved source and run a sample batch in
the connected Blender session. Check the active scene, dirty state, mode, and
render jobs first. The renderer restores its previous active scene and refuses
to use an existing output directory.

## Native-size reviews

`native-move.gif`, `native-charge.gif`, `native-fire-mechanics.gif`, and
`native-fire.gif` show all eight directions at 64×64 review size.
`native-peak-discharge.png` shows all facings at the discharge peak.
`native-fire-phases.png` compares discharge and recoil presentation over the
short visual sequence. The brief flash and recoil are sized to read at 64px
while staying inside the 128px sprite bounds. `native-impact.gif` and
`native-impact-peak.png` show the separate ground-level effect against muted
ash and concrete. The impact study does not establish a gameplay footprint or
effect radius.

`native-ownership.png` uses illustrative HSV recoloring on both ash and
concrete. It does not verify engine `PlayerColorShift`. The boards are offline
composites, not in-game captures.

The final saved-source run reproduced all 336 exported frames with identical
decoded RGBA pixels. A 140-frame sample rendered in connected Blender also
matched the export exactly. The current receipt was rendered with Blender 5.2.3,
after the one-step `prepare` change. Its frames are pixel-identical to the
original 5.2.2 export, which is kept under
`mods/pvphit/.work/lance-prepare-fold-20261109/export-old`.
The reviewer checks the render inventory, alpha
bounds, ownership-mask coverage, source and helper hashes, and the captured
4,570-file mod baseline:

The `.work/` inputs below are git-ignored local evidence, so these commands
reproduce only on the recording machine or after regenerating those inputs.

```sh
python3 mods/pvphit/tools/review_lance_animation.py \
  --verification-dir mods/pvphit/.work/lance-prepare-fold-20261109/reproduction \
  --mcp-verification-dir mods/pvphit/.work/lance-prepare-fold-20261109/mcp-samples \
  --baseline mods/pvphit/.work/cinder-animation-20261030/baseline.json
```

The Lance candidate remains offline. No runtime sequences, rules, weapons,
maps, or gameplay values were changed. No in-game verification is claimed.

**Addendum 2026-11-10:** the native-size Lance GIFs (with the folded `prepare`
step) were reviewed and accepted by the project owner as an offline animation
candidate. This covers the look of the animation only, not gameplay integration,
balance or in-game behavior.

## Addendum 2026-12-03 — verification isolation

The reviewer now rejects a reproduction directory that is, or is inside, the reviewed art directory (`review_emplacement.isolated_verification`). The guard runs before any receipt is read or any file is written. Validation and board composition are unchanged. No artwork, frame, receipt, manifest or gameplay value changed. The `review_scripts` hash recorded in `export-manifest.json` describes the reviewer as it was when the evidence was made. It is linked to the current file through the dated [ledger](../../../tools/tool-revisions.json). Both `--verification-dir` and `--mcp-verification-dir` are checked.

- `review_lance_animation.py`: `2323fef9…` → `2abc7afd…`

Known, not fixed here: the recorded `.work/cinder-animation-20261030/baseline.json` no longer matches the current tree (35 files changed by later, documented work, plus this reviewer revision). So a full re-run of this reviewer against that baseline stops with "Preexisting files changed". The guard was verified with `--validate-only`, the recorded reproduction, and an empty temporary baseline.
