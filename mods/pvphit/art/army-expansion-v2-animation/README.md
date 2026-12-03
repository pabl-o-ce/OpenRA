# Army-expansion buildings v2: animation candidates (Phase C)

Created 2026-12-03. These are offline animation candidates for the owner-accepted v2
gothic-detail static designs ([`../army-expansion-v2/`](../army-expansion-v2/README.md)).
The v1 animations in [`../army-expansion-animation/`](../army-expansion-animation/)
are unchanged. This is artwork only: nothing is wired into sequences, rules or maps,
and no gameplay values are defined.

Compare v1 and v2 at native size:
- [`native-v1-v2-muster.gif`](native-v1-v2-muster.gif): the active door cycle
- [`native-v1-v2-liftdeck.gif`](native-v1-v2-liftdeck.gif): the active rearm cycle
- [`native-v1-v2-flak.gif`](native-v1-v2-flak.gif): a 32-facing turret sweep

Each building folder also has its own native GIFs and boards, written by the accepted
v1 reviewers.

## What moves

Motion, timings and layers are **the accepted v1 ones**. The accepted animation tools
are loaded unchanged and pointed at the v2 static sources:

| Building | Wrapper | Accepted host | Layers |
| --- | --- | --- | --- |
| Muster Hall | `tools/muster_v2_animation.py` | `tools/muster_animation.py` | rest, idle 8, active 16 (door roll-up, interior flood, beacon strobe), make 12, damaged idle/active (77 frames) |
| Lift Deck | `tools/liftdeck_v2_animation.py` | `tools/liftdeck_animation.py` | rest, idle 8 (landing-light chase), active 16 (rearm arm, transfer glow), make 12, damaged idle/active (77 frames) |
| Flak Stack | `tools/flak_v2_animation.py` | `tools/flak_animation.py` | idle, turret 32, recoil 32×4, muzzle 32×2, make 5, damaged variants (397 frames) |

The new v2 parts only take part in **construction**:
- **Muster Hall:** the arch and tympanum go up with the roof, and the emblem, spires,
  cresting and banners with the crown.
- **Lift Deck:** the arcades go up with the base, the battlements, corner spires and
  banners with the deck, the pad emblem with the pad, and the spire and lancets with
  the mast.
- **Flak Stack:** the ribs, emblem, chains and pipes go up in stage 2, the crown
  spires, banner and lancets in stage 3, and the turret details with the turret.

The wrappers override only module globals: `STATIC`, `SOURCE` and `OUT`, plus
`MAKE_GROUPS` or `STAGES` extended with the v2 part names. For the Flak they also
override `m` (the v2-patched `flak_visuals`). Each host raises on a part with no
construction group, so nothing can be silently missed.

## Sources

- `../source/army-expansion-v2/muster-animated.blend`
- `../source/army-expansion-v2/liftdeck-animated.blend`
- `../source/army-expansion-v2/flak-animated.blend`

Each is prepared once from the accepted v2 static source. `prepare` refuses to
overwrite an existing source.

```sh
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/muster_v2_animation.py -- render --output /abs/new-dir
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/flak_v2_animation.py -- render --mode verify --output /abs/new-dir
```

## Review and evidence

```sh
W=mods/pvphit/.work/army-v2-c-20261203
python3 mods/pvphit/tools/review_army_v2_animation.py \
  --muster-verification-dir $W/reproduction-muster \
  --liftdeck-verification-dir $W/reproduction-liftdeck \
  --flak-verification-dir $W/reproduction-flak \
  --baseline $W/baseline-adjusted.json
```

1. **Sidecars.** The Muster and Lift Deck hosts hash only themselves, so their
   `v2-status.json` sidecars (review and reproduction) carry the v2 script and source
   hashes. The reviewer checks both. The Flak host hashes `RENDERERS`, which already
   lists the v2 scripts and the wrapper.
2. **Accepted reviewers.** It runs the accepted `review_muster_animation.py`,
   `review_liftdeck_animation.py` and `review_flak_animation.py`, with their globals
   pointed at v2. They check:
   - 77 + 77 frames byte-identical to a fresh reproduction, plus 61 Flak views
   - the effect, door and arm steps
   - the rest endpoints, damage and construction
   - 32 distinct turret directions, recoil endpoints and muzzle masks
   - the preservation baseline
3. **Comparison GIFs.** It writes the v1-vs-v2 GIFs and `phase-c-review.json`.

**Adjusted baseline.** The original `baseline.json` (6,208 files) flagged two
untracked files: `art/aircraft-animation/skimmer/README.md` and
`docs/infantry-art-direction.md`. The concurrent aircraft and infantry sessions edited
them after the baseline was taken, and no v2 tool reads or writes them.
`baseline-adjusted.json` removes only those two entries, recording the original's
hash and the reason. With that baseline, all 6,206 remaining files are unchanged,
including the v1 art and tools and the accepted v2 statics.

No in-game verification is claimed.

**Addendum 2026-12-03:** the owner reviewed and accepted the v2 animations for the Muster
Hall, Flak Stack and Lift Deck as offline candidates (look and motion only; no gameplay
integration, balance or in-game behavior). This completes the v2 gothic-detail plan.
