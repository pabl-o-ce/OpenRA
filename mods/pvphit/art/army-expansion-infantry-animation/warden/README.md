# Kiln Wardens: offline animation candidates (Phase C)

Created 2026-12-03. The accepted gunmetal + brass Wardens
([`../../army-expansion-infantry/warden-metal/`](../../army-expansion-infantry/warden-metal/README.md)),
animated on their armature. Offline review art only: not loaded by the mod; no sequences, rules,
sounds or gameplay values. Owner decisions used: 80 × 80 frame at scale 0.5, 8 facings, no prone,
single-facing idles, 3 deaths + crushed, muzzle flash drawn into `shoot`.

## Clips

| Clip | Frames | Facings | Line Trooper | Coil Breacher | Foundry Engineer | Proposed tick |
|---|---|---|---|---|---|---|
| `stand` | 1 | 8 | accepted rest, pixel-identical | same | same | – |
| `run` | 6 | 8 | stride, arms swing slightly | stride, launcher held steady | stride, free arms swing, crane rig sways | 100 ms |
| `shoot` | 6 | 8 | brace, two recoil kicks, amber flash on steps 1 and 3 | one heavy kick, cyan bolt flash and coil pulse on step 1 | — (none, as in Red Alert) | 80 ms |
| `idle1` | 14 | 1 | reads the wrist gauge | rolls the launcher shoulder | raises the torch to inspect it | 120 ms |
| `idle2` | 14 | 1 | shifts the carbine, twists the shoulders | leans to the sight, looks out | lifts and taps the wrench | 120 ms |
| `die1` | 10 | 1 | shot or blast: buckles, falls, helmet pops off | same; falls left, launcher tumbles loose | same; crane rig folds over | 80 ms |
| `die2` | 12 | 1 | burned: flames, armour chars to soot from the legs up, collapses | same | same | 80 ms |
| `die3` | 12 | 1 | electrocuted: cyan arcs, stiff jitter, collapses | same | same | 80 ms |
| `die-crushed` | 6 | 1 | knocked flat, then pressed into the ground | same | same | 80 ms |
| `icon` | 1 | – | 64 × 48 cameo | same | same | – |

There is no gore: deaths are falls, charring, sparks and a pressed body. Single-facing clips face the
camera (Red Alert convention). Ticks are proposals for the later `sequences` file.

## Review files (view at 100%)

- Shared: [all three running in 8 directions](roster-run.gif), and [in motion beside the roster](native-roster.png).
- Per unit (`trooper/`, `breacher/`, `engineer/`):
  - `native-run.gif`, `native-shoot.gif` (Trooper and Breacher), `native-idle.gif` and `native-deaths.gif`
  - `native-phases.png` (every frame), `native-ownership.png` (offline HSV recolour, **not**
    `PlayerColorShift`), and `icon-preview.png` (the cameo beside the Scout, Cinder and Lance icons)

## Checks (`*/export-manifest.json`, `tools/review_infantry_warden_animation.py`)

- All 471 frames (173 + 173 + 125) fit 80 × 80 with at least a 2 px margin.
- `stand` is byte-identical (RGBA) to the accepted metal rest frames, in all 8 directions, for all three units.
- `shoot` ends on rest; both idles start and end on rest; all run frames differ.
- The flash shows only on the firing steps, in all 8 directions (Trooper and Breacher).
- Every death ends collapsed (final height 0.59–0.73 of standing).
- The ownership mask is present in every non-death frame.
- 29 samples re-rendered from the saved animated sources matched exactly
  (`.work/infantry-warden-anim-20261203/verify5`).

`preservation.json` lists 4 tracked files changed since the baseline:
`art/directorate-expansion-runtime/{cinder,lance}/icon.png`, `fluent/furnace.ftl` and `mod.yaml`.
These come from the parallel Cinder/Lance runtime-packing session (written 4–35 minutes after the
baseline, alongside that session's new runtime sheets). These tools never write those paths; they only
read the two icons for the icon-preview boards, and those hashes are recorded.

## How it is built

- Animated sources: `../../source/army-expansion-infantry/warden-metal/<unit>-animated.blend`,
  appended from the accepted static sources (never modified).
- Poses are written as world-axis joint rotations and converted to bone-local rotations (M⁻¹·R·M).
  Bones without a pose entry stay exactly at zero, which is why `stand` is pixel-identical.
- A helmet bone (a copy of the head bone) carries the helmet shell for the die1 pop-off.
- Effects are hidden at rest: the flash star, the coil pulse, flames, arcs, and soot copies of every part.
- Every bone and effect is keyed on every clip frame (constant), so clips cannot bleed into each other.
- The Breacher falls on its left side so its launcher stays above the ground. The Engineer's crane
  folds over in every death, so it stays inside the frame.
- Tools:
  - `tools/infantry_warden_animation.py`: `prepare --unit U`, then `render --unit U --output NEW_DIR`
  - `tools/review_infantry_warden_animation.py`
  - Drafts 1–6 and render passes 1–4 are in `.work/infantry-warden-anim-20261203/`. They were
    iterated to fix the helmet parenting, crushed-pose clipping and exact rest.

## Owner decision requested

Accept the three Warden animations, or ask for changes: timing, bigger gestures (the Engineer's
idles are the most subtle), deaths, flash or icon framing. Packing, sequences and engine labs wait
for gameplay values.

## Owner acceptance (2026-12-03)

The owner accepted the three Warden animations ("looks good go ahead").
