# Flak Stack animation candidate

Created 2026-12-03 as an offline animation candidate for the owner-accepted static
Flak Stack design ([`../../army-expansion/flak/`](../../army-expansion/flak/README.md)).
It is artwork only. Nothing is packed or wired into sequences, rules, weapons or
maps. Cost, power, air-only targeting, weapon values and balance are undefined.

The layer contract follows the Gatewatch runtime pipeline
([`../../emplacements/gatewatch-runtime/`](../../emplacements/gatewatch-runtime/README.md)).
Base and turret are separate layers, and poses are applied at render time from the
saved rest pose. Unlike Gatewatch, there are **no packed sheets**: the frames stay
individual PNGs for review.

## Layers

| Layer | Facings × steps | Tick | Content |
| --- | --- | --- | --- |
| `idle` | 1 × 4 | 80 ms | Base only (stack, crown lamps pulse); turret hidden |
| `damaged-idle` | 1 × 4 | 80 ms | Base with damage; the left crown lamp flickers |
| `turret` | 32 × 1 | — | Turret only, 32 source directions |
| `damaged-turret` | 32 × 1 | — | Turret with the damaged cheek and scorched shroud |
| `recoil` | 32 × 4 | 80 ms | Guns, receivers and shields kick back 0 / 0.12 / 0.06 / 0 along the gun axis; steps 0 and 3 equal the turret frame |
| `damaged-recoil` | 32 × 4 | 80 ms | Same with damage |
| `muzzle` | 32 × 2 | 80 ms | Reference flashes only, rendered **in place** at the four barrel tips (full / 55%) |
| `make` | 1 × 5 | 400 ms | Footing → fins and skirt → lower stack, ladder and hoist → upper stack, crown and lamps → turret (full composite) |

The facings are source +Z rotations in 11.25° steps, not engine order (Gatewatch's
packer maps source 16–31 then 0–15). The muzzle layer is a review reference. An
engine `WithMuzzleOverlay` sequence would need flashes drawn at the Armament offset
rather than baked in place; that is a packing-stage decision.

## Source and reproduction

The reviewed static model remains `../../source/army-expansion/flak.blend`. The
animated copy is `../../source/army-expansion/flak-animated.blend`. It adds:
- per-lamp lens materials (`fc_lamp`, `fc_base_emission`)
- four emissive muzzle-flash meshes on the gun pivot (`fc_effect`)
- construction stages (`fc_stage`)

Recoil parts (`fc_recoil`) and base/turret layering (`fc_layer_part`) come from the
static model. There is no simulation, cache or render-time randomness. The lamp
lenses have Cycles light sampling turned off.

`tools/flak_animation.py` imports `tools/flak_visuals.py` unchanged. Frames are
256×256 RGBA: scale 0.5, offset `(0,-14)`, ortho 9.8, one camera. Rendered with
Blender 5.3.0. From the repository root:

```sh
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/flak_animation.py -- render --mode verify --output /abs/new-dir
```

`prepare` refuses to replace an existing animated source. Samples and verify renders
must go outside this directory.

## Review and evidence

These products are offline composites, not engine captures:
- `native-sweep.gif` (32-direction sweep, intact and damaged)
- `native-fire.gif` (four aims plus damaged: recoil with the muzzle reference, then hold)
- `native-idle.gif` and `native-make.gif`
- `native-directions.png` (all 32 aims)
- `native-ownership.png` (rest and firing in four HSV colors on ash and concrete)

```sh
python3 mods/pvphit/tools/review_flak_animation.py \
  --verification-dir mods/pvphit/.work/flak-animation-20261203/reproduction \
  --baseline mods/pvphit/.work/flak-animation-20261203/baseline-adjusted.json
```

The reviewer checks:
- the 397-frame inventory, and the source and renderer hashes
- that 61 sample frames decode to the same RGBA as a fresh saved-source reproduction
- alpha margins and ownership masks (none on muzzle frames)
- 32 distinct aims per state, and recoil that starts and ends on the turret frame and moves in between
- damage at every aim and every base step
- a changing idle and five distinct construction stages
- that none of the 5,522 baseline files changed

**Baseline note:** the original snapshot (`baseline.json`, 5,523 files) included
`tools/infantry_visuals.py`. That is another session's untracked, in-flight infantry
tool, and it was edited during this phase. `baseline-adjusted.json` is derived from
the original by removing only that entry, and it records the removal. No file this
work owns or depends on changed.

No runtime sequence, rule, weapon, map or gameplay value is changed. No in-game verification is claimed.

**Addendum 2026-12-03:** the native-size Flak Stack GIFs were reviewed and accepted by
the project owner as an offline animation candidate. This covers the look of the
animation only, not packing, gameplay integration, balance or in-game behavior.
