# Flak Stack

Original Kiln Directorate anti-air emplacement artwork for the owner-approved
army-expansion roster ([`docs/army-expansion/buildings.md`](../../../docs/army-expansion/buildings.md)).
This is an **offline design review**, not a playable addition. Cost, power, weapon,
air-only targeting, prerequisites and balance are undefined; nothing is wired into
rules, sequences, fluent or maps.

Review the [intact/damaged model board](design-review.png),
[eight native-size aiming directions](native-directions.png),
[four ownership colors on ash and concrete](native-ownership.png) and the
[native comparison](native-roster-comparison.png) with the live Gatewatch and
Generator and the Muster Hall concept.

## Design

Footprint target (owner decision 2026-12-03): **1×1, tall**. A square one-cell iron
footing with four ceramic corner fins carries a tall, narrow, chimney-like ceramic
stack:
- an iron skirt, a mid band and a crown ring
- a strapped oxide shield on the front
- a ladder on the left face and a rear ammunition hoist
- two amber crown lamps
- ownership bands on the front and right faces

The rotating head sits on a bearing ring at the crown: an iron yoke, a ceramic shroud
with a roof ownership panel, an optical sensor and a rear counterweight. It carries
four elevated guns (two receivers with twin barrels, raised 55°).

The height and the upward guns separate it from the low, two-cell Gatewatch, whose
paired guns point level, at native size.

Damage is local: the right shroud cheek is gone and its shard lies on the pad, the
stack shield is bent and scorched, and the shroud is scorched.

## Source and contract

Editable source: `../../source/army-expansion/flak.blend`. It contains one owned scene
with separate `ground`, `turret` and `guns` anchors. The turret faces -Y at rest. The
foundation stays fixed when aiming. The guns have their own elevation pivot, and recoil
parts are tagged `fc_recoil` for the animation phase. `fc_layer_part` separates base
from turret for later layer splitting.

- Sixteen untrimmed 256×256 RGBA frames: intact and damaged at source facings
  `0,4,…,28` (+Z angles 0–315° in 45° steps). Orthographic scale 9.8, scale 0.5,
  building offset `(0,-14)`.
- Two 768×768 heroes at facing 28, ortho 6.6, with red presentation enamel.
- Cycles CPU, 24 samples, denoising, seed 91, the established studio. Blender 5.3.0.

`tools/flak_visuals.py` builds and renders it. It follows `tools/emplacement_visuals.py`
and imports, unchanged, the geometry helpers from `tools/directorate_expansion_visuals.py`
and `isolated_output()` from `tools/emplacement_visuals.py`. `build` refuses to replace
a saved source. Samples and verify renders must go outside this directory.

```sh
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/flak_visuals.py -- render --mode verify --output /abs/new-dir
```

## Review and evidence

The `.work/` inputs are git-ignored local evidence.

```sh
python3 mods/pvphit/tools/review_flak.py \
  --verification-dir mods/pvphit/.work/flak-static-20261203/reproduction \
  --baseline mods/pvphit/.work/flak-static-20261203/baseline.json
```

The reviewer checks:
- the 18-frame receipt, and the source and renderer hashes (through `tools/provenance.py`)
- untrimmed alpha margins
- eight distinct aims per state, and a damage change at every aim
- mask-only ownership recoloring
- a byte-identical reproduction of facings 0, 8 and 16 from the saved source
- that none of the 5,493 baseline files changed

The baseline leaves out `.work/` evidence and other sessions' in-flight untracked
files (listed in `preservation.json`). No preexisting file was changed. No in-game
verification is claimed. Ownership boards are illustrative HSV previews, not
`PlayerColorShift`.

**Addendum 2026-12-03:** the static Flak Stack design was reviewed and accepted by
the project owner as an offline design candidate. This covers the look only, not
gameplay integration, balance or in-game behavior. The animation phase follows in
[`../../army-expansion-animation/flak/`](../../army-expansion-animation/flak/README.md).
