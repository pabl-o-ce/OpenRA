# Army-expansion buildings v2: gothic detail pass

Created 2026-12-03 at the owner's request: "increase the details for each building,
like Warhammer". This folder holds **v2 offline design candidates** that sit *beside*
the accepted v1 art in [`../army-expansion/`](../army-expansion/). No v1 file is
changed. The look borrows dense machinery, gothic architecture, grim heraldry and heavy
weathering. Every motif is an original Kiln Directorate design, with **no third-party
insignia or iconography**: the Directorate three-bar mark and a new kiln/flame emblem
are used instead. Nothing is wired into rules, sequences, fluent or maps.

Phase A (this pilot) covers the **Muster Hall** static design only. Flak Stack and Lift
Deck v2 follow after the owner reviews this pilot.

Review boards:
- [v1 vs v2 comparison](v1-v2-comparison.png): native 128 px on ash and concrete, plus heroes
- [design board](design-review.png)
- [ownership](native-ownership.png)
- [damage](native-damage.png)
- [roster comparison](native-roster-comparison.png)

## Muster Hall v2: "fortified drill chapel"

The v1 hall is built first, unchanged. v2 adds:
- **Portal:** a pointed ceramic arch with an iron rib on the door pillars. Its
  tympanum carries tracery, two lancets and a large cast **kiln emblem** (a pointed
  kiln mouth on a hearth bar with three amber flames), with an apex pinnacle on top.
  The roll-up door, recess and slats keep their v1 names and coordinates, so the
  accepted door animation still fits.
- **Heraldry:** two hanging **ownership banners** (team cloth with swallowtails) in
  front of the door pillars. Chains and wax-seal tags hang on the right buttress shield.
- **Silhouette:**
  - pinnacles on the front and rear corners
  - flying buttresses with pinnacled piers along both long sides
  - spired vent towers
  - crenellated side and rear copings
  - iron cresting and riveted ribs on the clerestory roof
  - a crenellated exhaust crown
- **Machinery:** plinth pipe runs with valve wheels, a cable bundle to the right
  lamp, and rivet rows on the lintel and the lower wall. The barrack slits get lancet
  heads.
- **Weathering:** the ceramic, iron, edge and rust materials are swapped for darker
  grimed copies (roles `grime-<role>`). Soot rises from the ground line, and rust
  streaks come from a fixed world-space noise, so there is no render-time randomness.
  The team mask, glass and lamps are left alone.
- **Damage**, in addition to the v1 damage:
  - the left banner's tail is torn off
  - the left corner pinnacle is broken, with its spike on the ground and the shaft scorched
  - the front vent spire is gone with its cap
  - the left front flying buttress is scorched

Footprint unchanged: `xxx xxx ===`. The ownership mask grows from 302 to 676 pixels
at 256 px, mostly from the banners.

## Source and tools

- Source: `../source/army-expansion-v2/muster.blend`.
- `tools/muster_v2.py` loads the accepted `tools/army_buildings_visuals.py`
  **unchanged**. It points that tool's module globals (`SOURCE`, `OUT`,
  `CREATE['muster']`) at v2, runs v1 `muster()`, then adds the v2 detail.
- `tools/army_gothic_parts.py` is the shared v2 parts and weathering library. It is
  frozen once this pilot is accepted.
- The accepted renderer's receipt (`render-status.json`) lists only its own
  dependencies. So `v2-status.json` records the v2 script hashes, the source hash
  and the receipt hash.

Frames are 256×256 RGBA: scale 0.5, offset `(0,-14)`, ortho 9.8. The hero is 640 px.
Rendered with Blender 5.3.0.

```sh
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/muster_v2.py -- render --verify --output /abs/new-dir
```

## Review and evidence

```sh
python3 mods/pvphit/tools/review_army_v2.py \
  --verification-dir mods/pvphit/.work/army-v2-a-20261203/reproduction \
  --baseline mods/pvphit/.work/army-v2-a-20261203/baseline.json
```

The reviewer:
1. checks both `v2-status.json` sidecars
2. runs the accepted `tools/review_army_buildings.py`, with its globals pointed at v2,
   which checks:
   - the receipt, source and renderer hashes
   - a byte-identical fresh saved-source reproduction
   - alpha margins, ownership masks and a distinct damaged state
   - that none of the 6,041 baseline files changed (v1 art and tools included)
3. requires the v2 ownership mask to be larger than v1's
4. writes the v1-vs-v2 board

The baseline leaves out `.work/` and other sessions' in-flight work (listed in
`preservation.json`). No in-game verification is claimed.

**Addendum 2026-12-03:** the owner reviewed and accepted the Muster Hall v2 look as an
offline design candidate (look only; no gameplay integration). From here
`tools/army_gothic_parts.py` is frozen; Phase B (Flak Stack and Lift Deck v2) adds new
parts in a separate module.

## Phase B: Flak Stack v2 and Lift Deck v2 (static)

Built 2026-12-03 in the same style. The accepted [three-building v1-vs-v2 board](v1-v2-buildings.png)
shows all three. Each building has its own boards in [`flak/`](flak/) and
[`liftdeck/`](liftdeck/), produced by the accepted v1 reviewers.

**Flak Stack v2: bell-tower gun mount** (`tools/flak_v2.py` on the unchanged
`tools/flak_visuals.py`):
- **Stack:** ribbed diagonal buttresses up the stack, with spikes on the corner fins.
  Four crown pinnacles stand on brackets just outside the turret's sweep.
- **Front:** a hanging ownership banner from the crown, two lancet windows, and the
  kiln emblem on the shield. Chains and wax seals hang from the shield straps.
- **Right face:** twin riser pipes with a valve wheel, and riveted bands.
- **Turret:** a crenellated armour shroud, riveted cheeks and a wax seal. New turret
  parts follow the same layer and recoil tagging rule as v1. The gun pivot and recoil
  parts are unchanged.
- **Damage:** the front-right crown pinnacle breaks (its spike falls onto the pad) and
  the banner tail tears.
- **Ownership mask:** 119 → 209 pixels.

**Lift Deck v2: cathedral landing platform** (`tools/liftdeck_v2.py` on the
unchanged `tools/liftdeck_visuals.py`):
- **Under the deck:** pointed-arch arcades at the front and on the left side.
- **Deck:** battlements around the rim, with a gap at the stair head. Corner
  pinnacles, a riveted fascia, and two ownership banners on the deck front.
- **Pad:** the kiln emblem lies flat at the pad centre.
- **Mast:** becomes a spired tower, with pinnacles on the cab roof, lancet cab windows
  and a banner.
- **Machinery:** feed-tank pipes with valve wheels, and a cable bundle and chain on
  the rearm boom. The arm, hoist, coupling, drop line and the `fc_light_index` landing
  lights are unchanged.
- **Damage:** the front-right deck pinnacle breaks and the right banner tail tears.
- **Ownership mask:** 157 → 348 pixels.

New Phase B parts live in `tools/army_gothic_parts_b.py`: `rotate_about` and `arcade`.
`tools/army_gothic_parts.py` is unchanged since the Muster pilot. The v1 receipts list
`RENDERERS`, which the wrappers extend, so the v2 scripts are hashed in each receipt
and need no sidecar.

```sh
python3 mods/pvphit/tools/review_army_v2_b.py \
  --flak-verification-dir mods/pvphit/.work/army-v2-b-20261203/reproduction-flak \
  --liftdeck-verification-dir mods/pvphit/.work/army-v2-b-20261203/reproduction-liftdeck \
  --baseline mods/pvphit/.work/army-v2-b-20261203/baseline.json
```

The reviewer runs the accepted `review_flak.py` and `review_liftdeck.py`, with their
globals pointed at v2. They check:
- the receipts and the source and script hashes
- that 3 Flak views and 2 Lift Deck frames re-render byte-identical
- margins, masks, the 8 distinct aims and the damage states
- that none of the 6,057 baseline files changed (v1 and the Muster v2 included)

Then it checks that each v2 ownership mask is larger than v1's, and writes
`v1-v2-buildings.png` and `phase-b-review.json`. No in-game verification is claimed.

**Addendum 2026-12-03:** the owner reviewed and accepted the Flak Stack and Lift Deck v2
looks as offline design candidates (look only; no gameplay integration). Phase C (v2
animations for all three) follows in [`../army-expansion-v2-animation/`](../army-expansion-v2-animation/).
