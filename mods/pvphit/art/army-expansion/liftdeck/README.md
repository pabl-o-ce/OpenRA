# Lift Deck

Original Kiln Directorate aircraft-pad artwork for the owner-approved army-expansion
roster ([`docs/army-expansion/buildings.md`](../../../docs/army-expansion/buildings.md)).
This is an **offline design review**, not a playable addition. Cost, power,
production, rearm and repair rates, prerequisites and balance are undefined; nothing
is wired into rules, sequences, fluent or maps.

Review the [design board](design-review.png),
[ownership on ash and concrete](native-ownership.png),
[intact and damaged at native size](native-damage.png) and the
[native comparison](native-roster-comparison.png) with the live Generator and Armor
Works and the Muster Hall and Flak Stack candidates.

## Design

Footprint target (owner decisions 2026-12-03): **2×2, one pad per building**, which
matches the stock `Reservable` trait's single reservation.

A raised open deck stands on four ceramic pylons over iron girders, with two rust
feed tanks visible underneath. The open under-deck separates it from the enclosed
production halls.

The deck carries one marked pad:
- a dark surface with a rust ring, a rotated centre mark and four approach chevrons
- eight edge landing lights, tagged `fc_light_index` 0–7 for the chase loop in the
  animation phase

Around the deck:
- ownership plates on the two front corners
- two front work lamps
- a stair up the right side

At the rear-left corner, a control mast carries a cab (window, ownership band,
Directorate mark) and a top beacon. It also carries the **rearm arm**, which sits on
its own pivot (`fc_root = rearm_arm`) with a separate drop hoist
(`fc_root = rearm_hoist`) and a coupling head. At rest the arm folds along the rear
edge. No aircraft is shown.

Damage is local: one landing light is out, the right corner ownership surround is
bent and scorched, the cab is scorched, and a deck panel lies by the front. Like the
other building candidates, the damage is deliberately subtle at native size.

## Source and contract

Editable source: `../../source/army-expansion/liftdeck.blend` (one owned scene,
ground anchor, editable parts, materials, camera and studio lights). Frames are
256×256 RGBA with scale 0.5, offset `(0,-14)`, ortho 9.8 and one facing. There is a
640 px hero with red presentation enamel. Rendered with Blender 5.3.0.

`tools/liftdeck_visuals.py` follows `tools/army_buildings_visuals.py` (the accepted
Muster Hall tool, left unchanged). It imports `directorate_expansion_visuals.py` and
`refine_visuals.py` unchanged. `build` refuses to replace a saved source; render
directories are single-use.

```sh
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/liftdeck_visuals.py -- render --verify --output /abs/new-dir
```

## Review and evidence

```sh
python3 mods/pvphit/tools/review_liftdeck.py \
  --verification-dir mods/pvphit/.work/liftdeck-static-20261203/reproduction \
  --baseline mods/pvphit/.work/liftdeck-static-20261203/baseline.json
```

The reviewer checks:
- the render receipt, and the source and renderer hashes (through `tools/provenance.py`)
- that the intact and damaged frames decode to the same RGBA as a fresh saved-source reproduction
- alpha margins, ownership masks and a distinct damaged state
- that none of the 5,963 baseline files changed

The baseline leaves out `.work/` evidence and other sessions' in-flight untracked
work (listed in `preservation.json`). No preexisting file was changed. No in-game
verification is claimed.

**Addendum 2026-12-03:** the static Lift Deck design was reviewed and accepted by the
project owner as an offline design candidate. This covers the look only, not gameplay
integration, balance or in-game behavior. The animation phase follows in
[`../../army-expansion-animation/liftdeck/`](../../army-expansion-animation/liftdeck/README.md).
