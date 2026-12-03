# Refined harvestable slag

This runtime sheet is a byte-for-byte copy of the reviewed candidate in
[`../slag-review/`](../slag-review/README.md). The original sheet in
`art/effects/slag.png`, the editable JSON, and the offline review artifacts are
preserved. The review folder records the historical, pre-integration state.

Twelve distinct **density states**, not animation frames, occupy one 288×24
RGBA sheet. Each state is 24×24 at scale 1 and offset `(0,0)`. Embedded PNG
metadata is `FrameSize: 24,24` and `FrameAmount: 12`. The original clast layout,
addition order and exact alpha coverage remain unchanged; opaque counts are
58, 115, 164, 184, 220, 255, 257, 270, 300, 320, 342, and 348.

`sequences/slag.yaml` loads after the existing sequences and changes only the
`fc-slag.idle` artwork. The existing renderer selects
`floor(11 * density / 12)` for densities 1–12 and no sprite at zero. This equals
frame indices 0–11 for the current maximum density. No variants, animation
timing, resource values or renderer rules are added.

The warm fractured faces, dark iron-rich sides and restrained highlights use
the reviewed palette without changes. There is no glow, cyan effect or green
ownership mask. Dense fields have stronger local contrast; human battlefield
and accessibility review remain separate acceptance work.

## Reproduction

From the repository root, with Python 3 and ImageMagick:

```sh
python3 mods/pvphit/tools/pack_slag.py --validate-only
python3 mods/pvphit/tools/pack_slag.py
python3 mods/pvphit/tools/slag_visuals.py --frames-only --output /tmp/slag-reproduction
```

The focused packer checks the reviewed source, renderer and helper hashes,
every frame's RGBA digest, sheet order, exact original alpha, cumulative
coverage and engine metadata before copying the sheet and sidecar. It writes
only this runtime directory and its sequence override. The manifest entry is
maintained separately. Do not run `pack_assets.py` for this family.

## In-game verification

See [retained validation](../../../docs/validation/slag/README.md) for actual
results, native screenshots, exact-replay comparison and limitations.

```sh
python3 mods/pvphit/tools/check_slag.py --kind display --tag unique-display --display :140 --seconds 60
python3 mods/pvphit/tools/check_slag.py --tag unique-functional --display :141
python3 mods/pvphit/tools/check_slag.py --tag unique-replay --display :142 \
  --replay /absolute/path/to/retained.orarep \
  --fixture /absolute/path/to/retained/foundry-slag-functional
```

Use unused displays and new tags. The runner creates its own profile/content
link, records the game, and closes it through the normal window-close event
to finalize replay metadata. The normal user profile is never used. Functional
actors and resource rules remain live definitions; the exact-density display
alone disables initial density recalculation and uses parked hauler clones.

For an original/candidate comparison, record the functional baseline with the
original sheet selected, restore the candidate sequence, then replay the exact
recording with its unchanged fixture. The evidence collector compares every
simulation tick through tick 2500, independently checks native rendered pixels,
and requires unchanged resolved rules and a completed systems regression.

## Rollback

Remove only `pvphit|sequences/slag.yaml` from the manifest. The preserved
`sequences/furnace.yaml` then selects the original sheet again. No rules or maps
need to be changed.
