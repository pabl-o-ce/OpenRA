# Line Trooper: offline animation candidate (infantry Phase 2)

> **Superseded (2026-12-03):** the owner rejected this look; it is replaced by the Kiln Warden redesign
> (`docs/infantry-art-direction.md`, `art/army-expansion-infantry/warden-design/`). Kept as evidence only.

Created 2026-12-03 for `docs/army-expansion/soldiers.md`. The accepted Phase 1 Trooper design
([`../../army-expansion-infantry/design/`](../../army-expansion-infantry/design/README.md)),
animated on the shared soldier skeleton. Offline review art only: not loaded by the mod; no
sequences, rules, sounds or gameplay values. Owner decisions used: 64 × 64 frame at scale 0.5,
8 facings, no prone, single-facing idles, 3 deaths + crushed, muzzle flash drawn into `shoot`.

## Clips

| Clip | Frames | Facings | What happens | Proposed tick |
|---|---|---|---|---|
| `stand` | 1 | 8 | Rest pose, pixel-identical to the accepted Phase 1 design | – |
| `run` | 6 | 8 | Stride loop: counter-swinging legs and arms, small bob, forward lean | 100 ms |
| `shoot` | 6 | 8 | Brace, two recoil kicks with the flash drawn in (steps 1 and 3), back to rest | 80 ms |
| `idle1` | 14 | 1 | Raises the left wrist gauge across the chest and reads it | 120 ms |
| `idle2` | 14 | 1 | Lifts the carbine and twists the shoulders | 120 ms |
| `die1` | 10 | 1 | Shot or blown back: knees buckle, falls sideways, helmet pops off | 80 ms |
| `die2` | 12 | 1 | Burned: flames flicker, the armour chars to soot from the legs up, collapses | 80 ms |
| `die3` | 12 | 1 | Electrocuted: cyan arcs and stiff jitter, then collapses | 80 ms |
| `die-crushed` | 6 | 1 | Pressed flat in place, limbs splayed | 80 ms |

No gore: deaths are collapses, charring, sparks and fallen plates. Single-facing clips face the
camera (Red Alert convention). Ticks are proposals for the later `sequences` file.

## Review files (view at 100%)

- Native GIFs: [run, all 8 directions](native-run.gif), [shoot, all 8 directions](native-shoot.gif),
  [idle1 then idle2](native-idle.gif), [the four deaths side by side](native-deaths.gif).
- [Every frame of every clip](native-phases.png) at 2× native, for reading.
- [Ownership in motion](native-ownership.png): run and firing frames in four colours on ash
  and concrete (offline HSV recolour, **not** the engine's `PlayerColorShift`).
- [Beside the current roster](native-roster.png): Relay Scout and K-6 at native scale.
- [Build icon](icon-preview.png): the 64 × 48 cameo (`icon.png`) beside the existing Scout,
  Cinder and Lance icons. The green mask is kept so it can be player-coloured.

## Checks (`export-manifest.json`, `tools/review_infantry_animation.py`)

- All 172 frames fit 64 × 64 with at least a 2 px margin, including every fall and recoil frame.
- `stand` is byte-identical (RGBA) to the accepted Phase 1 rest renders in all 8 directions.
- `shoot` ends on rest in every direction; both idles start and end on rest; run frames all differ.
- The muzzle flash shows on the firing frames, and only there, in all 8 directions.
- Every death ends collapsed (final height 0.57–0.61 of standing).
- The ownership mask is present in every non-death frame. Charred death frames have none, by design.
- Nine samples re-rendered from the saved animated source matched exactly
  (`.work/infantry-trooper-anim-20261203/verify`).
- No git-tracked file under `mods/pvphit` changed (`preservation.json`).

## Source and tools

- Animated source: `../../source/army-expansion-infantry/trooper-animated.blend`, made by
  appending the reviewed `trooper.blend`. Every skeleton pivot and effect is keyed on every
  clip frame (constant interpolation), so clips cannot bleed into each other. Effects: muzzle
  flash, flames, soot-material copies of the armour (revealed in three stages), electric arcs,
  and a helmet pivot. All are hidden at rest.
- Render: `tools/infantry_animation.py` (Blender CLI; `prepare`, then `render --output NEW_DIR`).
- Review: `tools/review_infantry_animation.py`.

## Owner decision requested

Accept the Trooper animation, or ask for changes (timing, gestures, deaths, icon framing).
After acceptance, next would be the Breacher and Engineer animations on the same skeleton.
Packing, sequences and engine labs wait for gameplay values.
