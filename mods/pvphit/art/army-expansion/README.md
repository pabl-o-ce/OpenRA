# Kiln Directorate army-expansion buildings

Created 2026-12-03 from the owner-approved building roster in
[`docs/army-expansion/buildings.md`](../../docs/army-expansion/buildings.md).
These are original editable Blender models with offline art reviews. They are not
loaded by the live mod. Cost, power, HP, armor, prerequisites and build order are
undefined; nothing is wired into rules, sequences, fluent or maps.

| Candidate | Proposed purpose | Footprint (owner decision) | Visual distinction |
| --- | --- | --- | --- |
| Muster Hall | Trains infantry; exit door and rally point | 3×3 with a front apron row (`xxx xxx ===`), like Armor Works | Pale barracks hall with a raised clerestory row of amber windows, one wide roll-up door, stepped sill onto an open apron, corner buttresses and an apron rally beacon |

Flak Stack and Lift Deck follow in later phases with their own tools.

## Review boards

- [Design review](design-review.png): enlarged presentation view (red presentation material).
- [Ownership and ground](native-ownership.png): four illustrative colors on ash and concrete.
- [Building damage](native-damage.png): intact and damaged at native size.
- [Current buildings comparison](native-roster-comparison.png): Headquarters, Armor Works,
  Refit Gantry and Induction Laboratory beside the candidate at the same export scale.

View native boards at 100%. These are offline composites, not game captures. Color
samples use the established HSV mask recolor helper, not the engine's
`PlayerColorShift`. The sprites keep a separate green ownership mask.

Damage is local: the front ventilator cap is gone, the left buttress shield is bent
and scorched, the roof ownership surround is scorched and a roof plate lies on the
apron. The roll-up door is a separate pivot (`fc_root = door`, nine shutter slats and
a bottom rail) prepared for the animation phase; no animation is delivered here.

## Source and export contract

Editable source: `../source/army-expansion/muster.blend` (one owned scene, ground
anchor, editable parts, materials, camera and studio lights).

| Family | RGBA frame | Scale | Offset | Camera ortho scale | Facings |
| --- | --- | --- | --- | --- | --- |
| Buildings | 256 × 256 | 0.5 | 0,-14 | 9.8 | 1 |

`tools/army_buildings_visuals.py` builds and renders these. It imports
`tools/directorate_expansion_visuals.py` and `tools/refine_visuals.py` unchanged for
geometry helpers, studio, material family and the `fc_damage_*` rules. `build` refuses
to replace a saved source; render directories are single-use. Rendered with Blender 5.3.0.

From the repository root:

```sh
# review set (fresh directory only)
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/army_buildings_visuals.py -- render --output /abs/new-dir
# saved-source reproduction, outside this art directory
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/army_buildings_visuals.py -- render --verify --output /abs/new-dir
```

## Review and evidence

The `.work/` inputs are git-ignored local evidence, so this reproduces only on the
recording machine or after regenerating them.

```sh
python3 mods/pvphit/tools/review_army_buildings.py \
  --verification-dir mods/pvphit/.work/army-buildings-muster-static-20261203/reproduction \
  --baseline mods/pvphit/.work/army-buildings-muster-static-20261203/baseline.json
```

The reviewer rejects a verification directory inside this art directory, then checks:
- the render inventory, and the source and renderer hashes
- that the intact and damaged frames decode to the same RGBA as a fresh saved-source reproduction
- alpha margins, ownership masks and a distinct damaged state
- that none of the 5,388 baseline files changed

The baseline leaves out git-ignored `.work/` evidence and another session's in-flight
untracked Cinder/Lance runtime files (listed in `preservation.json`). No preexisting
file was changed. No runtime sequence, rule, weapon, map or gameplay value changed.
No in-game verification is claimed.

**Addendum 2026-12-03:** the static Muster Hall design was reviewed and accepted by
the project owner as an offline design candidate. This covers the look only, not
gameplay integration, balance or in-game behavior. The animation phase follows in
[`../army-expansion-animation/muster/`](../army-expansion-animation/muster/README.md).
