# Support buildings v2: gothic detail candidates (Phase A, static)

Created 2026-12-03. These are offline v2 designs for the **Refit Gantry** and the
**Induction Laboratory**, added beside the accepted v1 models in
[`../directorate-expansion/`](../directorate-expansion/README.md), which are unchanged.
They follow the accepted army-expansion v2 style:
- dense machinery, gothic architecture, grim heraldry and heavy weathering
- bold silhouettes and unchanged footprints
- **original Kiln Directorate motifs only**

Nothing is wired into sequences, rules or maps.

Review at native size first:
- [`v1-v2-support.png`](v1-v2-support.png): v1 and v2 at 128 px on ash and concrete,
  with heroes
- [`native-ownership.png`](native-ownership.png): four player colours
- [`native-damage.png`](native-damage.png): intact and damaged
- [`design-review.png`](design-review.png): the hero views

## Design

**Refit Gantry: forge cloister.**
- The four piers become towers: stepped buttresses on their outer faces and tall
  pinnacles at both ends of each overhead rail.
- A pointed-arch truss spans each rail between the piers, and the rail caps are
  crenellated.
- Team banners hang from the front rail ends.
- The rear cabinet carries a pointed gable with the kiln emblem and two pinnacles.
- Pipes with valve wheels cross the pod fronts, and rivets run across the pier faces.
- The moving bridge carries end chains, seal tags and a rivet row. They're parented to
  the bridge, so they travel with it.
- The deck centre stays open.
- **Damage:** the front-right tower pinnacle breaks and its spike lies on the ground;
  the left banner tail is torn.

**Induction Laboratory: coil sanctum.**
- The control vault gets a chapel front: a pointed gable with the kiln emblem, a spire,
  two lancets and corner pinnacles. The vault's roof enamel stays visible.
- Two tall rear tower pinnacles give a gothic skyline at native size.
- The lower block gets front buttresses, crenellated copings on three sides, a rivet
  row and two team banners.
- Each shield fin gets a pointed iron gable cap and finial, **parented to its fin**. The
  accepted animation's fin pivots carry them when the fins lean.
- A cable bundle and a valved coolant pipe run at the rear.
- **Damage:** the front fin's finial breaks off and the left banner is scorched.

The v1 animation-rig parts keep their names, pivots and coordinates:
- **Refit:** bridge, carriage, hoist, gripper and lamps.
- **Laboratory:** shield fins, seams, rings, slit and field-band positions.

So the accepted v1 motion can be reused in Phase B.

Ownership mask at 256 px (red recolour):

| | v1 | v2 intact |
|---|---|---|
| Refit Gantry | 345 | 776 |
| Induction Laboratory | 491 | 750 |

## Tools

- [`tools/support_v2.py`](../../tools/support_v2.py) loads the accepted
  `directorate_expansion_visuals.py` unchanged and overrides its module globals: the
  paths, `NAMES` and the builders.
  - The accepted `build()` pairs `NAMES` with `(cinder, lance, refit, laboratory)` by
    position, so the v2 builders also fill the first two slots.
  - Each v2 builder runs the v1 builder, then the detail pass from the frozen
    `army_gothic_parts.py` and `army_gothic_parts_b.py`, then `weather()`.
  - The accepted renderer drives its batch with `bpy.app.timers`, so the wrapper runs
    the same callbacks synchronously for `--background`.
  - It writes a `v2-status.json` sidecar, because the accepted receipt hashes only the
    renderer.
- [`tools/review_support_v2.py`](../../tools/review_support_v2.py): the accepted
  `review_directorate_expansion.py` is hard-wired to all four v1 models, so this
  reviewer runs the same checks for the two v2 buildings, using the unchanged
  `review_emplacement` helpers.

```sh
ALSOFT_DRIVERS=null blender --background --factory-startup --python mods/pvphit/tools/support_v2.py -- build
ALSOFT_DRIVERS=null blender --background --factory-startup --python mods/pvphit/tools/support_v2.py -- render --output /abs/new-dir [--verify]
W=mods/pvphit/.work/support-v2-a-20261203
python3 mods/pvphit/tools/review_support_v2.py --verification-dir $PWD/$W/reproduction --baseline $W/baseline-adjusted.json
```

## Evidence

The reviewer checks:
- the receipt: a complete batch, the expected 6 frames, and the source and renderer
  hashes
- both sidecars, through `provenance.accepted`
- 4 fresh saved-source reproductions outside the art, byte-identical on decoded RGBA
- distinct damaged states
- a v2 ownership mask at least as large as v1's
- the preservation baseline: 6,309 files unchanged, including all v1 art and the
  committed army-building work

**Adjusted baseline.** `baseline-adjusted.json` removes one entry,
`tools/check_aircraft_lab.py`. The concurrent aircraft session edited it after the
baseline was taken, and no support-v2 tool touches it. The file records the
original's hash and the reason.

No in-game verification is claimed.

**Addendum 2026-12-03:** the owner accepted the v2 static designs of the Refit Gantry and Induction Laboratory ("v2 looks great"). Phase B (animation) is next.
