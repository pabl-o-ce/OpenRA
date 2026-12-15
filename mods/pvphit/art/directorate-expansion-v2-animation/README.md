# Support buildings v2: animation candidates (Phase B)

Created 2026-12-03. These are offline animation candidates for the owner-accepted v2
gothic-detail statics of the **Refit Gantry** and **Induction Laboratory**
([`../directorate-expansion-v2/`](../directorate-expansion-v2/README.md)). The v1
animations in [`../directorate-expansion-animation/`](../directorate-expansion-animation/)
are unchanged. This is artwork only: nothing is wired into sequences, rules or maps.

Compare v1 and v2 at native size (128 px on ash and concrete):
- [`native-v1-v2-refit-active.gif`](native-v1-v2-refit-active.gif): the active repair cycle
  (bridge travel, hoist, weld at steps 7–10)
- [`native-v1-v2-refit-make.gif`](native-v1-v2-refit-make.gif): construction
- [`native-v1-v2-laboratory-active.gif`](native-v1-v2-laboratory-active.gif): the active
  field cycle (fin lean, field bands at steps 1–10)
- [`native-v1-v2-laboratory-make.gif`](native-v1-v2-laboratory-make.gif): construction

Each building folder also has its own native GIFs (idle, active, make, damaged) and
boards, written by the accepted v1 reviewers.

The **Laboratory motion** is reviewed here for the first time. The v1 Lab animation was
never reviewed, and the owner chose to judge the motion in these v2 GIFs.

## What moves

The motion, timings and layers are **the accepted v1 ones** (owner decision: v2 parts
join construction only). Each building has 77 frames:
- rest
- idle 8
- active-mechanics 16 and active 16
- make 12
- damaged-idle 8 and damaged-active 16

| Building | Wrapper | Host (unchanged) |
| --- | --- | --- |
| Refit Gantry | `tools/refit_v2_animation.py` | `tools/refit_animation.py` |
| Induction Laboratory | `tools/laboratory_v2_animation.py` | `tools/laboratory_animation.py` |

The wrappers override only module globals: `STATIC`, `SOURCE`, `OUT`, and
`MAKE_GROUPS` extended with the v2 part names.
- **Refit:**
  - The pod pipes, rear gable and its pinnacles rise with the pods.
  - The tower buttresses and arched rail trusses rise with the piers.
  - The rail merlons, tower pinnacles, banners and kiln emblem rise with the rails.
  - The bridge chains, seals and rivets are children of the bridge, so they span out
    and travel with it.
- **Laboratory:**
  - The buttresses, copings, rivets and banners rise with the block.
  - The chapel gable, emblem, spire, lancets and corner pinnacles rise with the vault.
  - The cable, coolant pipe and the tall rear towers come last with the services, so
    the skyline doesn't stand before the vault.
  - The fin caps and finials are children of their fins, so they grow and lean with
    the fin pivots.

**Coverage guard.** Unlike the Muster host, these hosts don't raise on a ground part
with no construction group; such a part would stand fully built through the make
animation. Each wrapper therefore checks right after the static scene is appended,
before anything is written, and raises on any missing part. A negative probe confirmed
that it fires.

## Sources

- `../source/directorate-expansion-v2/refit-animated.blend`
- `../source/directorate-expansion-v2/laboratory-animated.blend`

Each is prepared once from the accepted v2 static source. `prepare` refuses to
overwrite an existing source.

```sh
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/refit_v2_animation.py -- render --output /abs/new-dir
```

## Review and evidence

```sh
W=mods/pvphit/.work/support-v2-b-20261203
python3 mods/pvphit/tools/review_support_v2_animation.py \
  --refit-verification-dir $PWD/$W/reproduction-refit \
  --laboratory-verification-dir $PWD/$W/reproduction-laboratory \
  --baseline $W/baseline.json
```

1. **Sidecars.** The hosts hash only themselves, so `v2-status.json` (review and
   reproduction) carries the wrapper, host, `support_v2.py` and gothic-parts hashes,
   which are checked through `provenance.accepted`.
2. **Accepted reviewers.** It runs `review_refit_animation.py` and
   `review_laboratory_animation.py` with their globals pointed at v2. They check:
   - 77 + 77 frames byte-identical to a fresh saved-source reproduction
   - the rest pose at the cycle endpoints
   - the weld only at steps 7–10, and the Lab field only at steps 1–10
   - damage in every loop, and distinct construction steps
   - the preservation baseline: 6,330 files unchanged, including all v1 art and the
     accepted v2 statics

   The rest frames match the accepted v2 static renders **pixel for pixel** (0 changed
   pixels, intact and damaged).
3. **Comparison GIFs.** It writes the four v1-vs-v2 GIFs and `phase-b-review.json`.

No in-game verification is claimed.

## Owner gate (2026-12-15)

- **Refit Gantry v2 animation: ACCEPTED.**
- **Induction Laboratory v2 animation: NOT accepted as is.** At native size the motion
  was too weak:
  - idle changed under 1 px;
  - active changed 3–25 px outside the peak steps 7–10 (peak 138 px).

  The owner asked for stronger motion. Candidate wrapper:
  `tools/laboratory_v2_strong_animation.py`. It loads `laboratory_v2_animation.py`
  unchanged and raises only the motion globals:
  - field-band emission 3.2 → 7, and the bands swell with power;
  - travelling charge at full power;
  - fin lean ×2.2;
  - seam/slit glow ×2.2;
  - idle pulse ×2.5, plus a faint field-band hum in both idle loops;
  - band emitter kept out of light sampling, so it no longer reshuffles noise across
    the sprite.

  Draft evidence is in `.work/lab-strong-20261215/` (`draft3`, its reproduction
  `draft3-repro`, and `compare/native-old-vs-strong-*.gif`):
  - It passes the accepted `review_laboratory_animation.validate()`. That covers the
    77-frame reproduction, field only at steps 1–10, damage, construction, and rest = v2
    static (0 px intact and damaged).
  - Change from rest: idle 0–81 px, active 24–403 px.

  **Owner ACCEPTED the stronger motion on 2026-12-15, and it is now the Lab v2 art.**
  - Source: `art/source/directorate-expansion-v2/laboratory-animated.blend` (the
    draft3 source).
  - Art: `laboratory/`, rendered with `tools/laboratory_v2_strong_animation.py`.
  - The previous Lab v2 source and art are kept in
    `.work/lab-strong-20261215/superseded-v2-weak/`.
  - `review_support_v2_animation.py` now accepts the stronger wrapper in the Lab
    sidecar script set.
  - It passes for both buildings against
    `.work/lab-strong-20261215/baseline.json` with the Lab reproduction
    `.work/lab-strong-20261215/reproduction-laboratory`. That baseline is the
    2026-12-03 one, with only the intended v1 Lab README addendum re-hashed.
  - The Refit frames are unchanged, and its rewritten boards are pixel-identical.
  - Next: Phase C integration (Refit + Lab in game), then notify the aircraft session
    (aircraft repair at fc.refit, Anvil needs fc.lab).
