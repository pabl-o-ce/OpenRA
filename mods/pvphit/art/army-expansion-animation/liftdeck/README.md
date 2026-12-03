# Lift Deck animation candidate

Created 2026-12-03 as an offline animation candidate for the owner-accepted static
Lift Deck design ([`../../army-expansion/liftdeck/`](../../army-expansion/liftdeck/README.md)).
It is artwork only. The Lift Deck remains outside gameplay; production, `Reservable`,
rearm and repair behavior, cost, power and balance are undefined. Nothing is wired
into sequences, rules or maps. Layer names follow the Refit / Muster convention; they
are not a runtime contract.

## Layers

| Layer | Frames | Tick | Content |
| --- | --- | --- | --- |
| `rest` | 1 | — | Arm folded along the rear edge; landing lights at chase position 0 |
| `idle` | 8 | 80 ms | The eight pad-edge landing lights chase around the pad (bright head, two-light trail); seamless loop |
| `active-mechanics` | 16 | 80 ms | Rearm cycle without effects, for review |
| `active` | 16 | 80 ms | Same cycle plus a cyan transfer glow under the coupling head on steps 7–10 |
| `make` | 12 | 160 ms | Construction, played once; the last step is the rest pose |
| `damaged-idle` | 8 | 80 ms | Static damage set (one landing light out); light 6 flickers |
| `damaged-active` | 16 | 80 ms | Active cycle with damage applied; motion unchanged |

The rearm cycle:
- The arm swings 40° over the pad (steps 1–4).
- The coupling head lowers on the stretching drop line (steps 4–6) and holds just
  above the pad centre (steps 6–10). The transfer glow shows during that hold.
- The head rises (steps 11–12) and the arm swings back to its folded rest by step 15.

The landing lights keep chasing through the cycle. No aircraft is shown.

Construction:
- the footing
- the pylons, girders and under-deck tanks
- the deck, fascia, lamps and stair
- the pad markings, light housings and corner plates
- the mast and cab
- the arm unfolds
- the landing lights and lamps come on

**Rest versus the static design:** the rest pose is chase position 0, so one landing
light is brighter than in the static render. The animated rest differs from static
`intact/00.png` in 760 pixels (at most 53 channel levels), all at the landing lights.
The accepted static design is otherwise unchanged.

## Source and reproduction

The reviewed static model remains `../../source/army-expansion/liftdeck.blend`. The
separate editable animated source is
`../../source/army-expansion/liftdeck-animated.blend`. It adds editable actions and
controls:
- arm swing (`Arm swing`)
- drop line and coupling (`Hoist drop`)
- eight per-light lens materials (`Landing lights`)
- construction groups
- an explicit emissive transfer-glow mesh (`Rearm effect`)

Timeline markers name each range. There is no simulation, cache or render-time
randomness. Damage geometry is applied at render time from the static model's
`fc_damage_*` tags. The light lenses have Cycles light sampling turned off.

`tools/liftdeck_animation.py` carries over the loading, keying and rendering code of
`tools/muster_animation.py` verbatim (that file is left unchanged). Frames are
256×256 RGBA: scale 0.5, offset `(0,-14)`, ortho 9.8, one facing. Rendered with
Blender 5.3.0.

```sh
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/liftdeck_animation.py -- render \
  --output /absolute/path/to/new-render-directory
```

A render directory is single-use, and `prepare` refuses to replace an existing
animated source.

## Review and evidence

These products are offline composites, not engine captures:
- `native-idle.gif`, `native-active.gif` (mechanics beside effects), `native-make.gif`
  and `native-damaged.gif` on ash and concrete
- `native-active-phases.png`
- `native-ownership.png`
- `native-rest-comparison.png`

```sh
python3 mods/pvphit/tools/review_liftdeck_animation.py \
  --verification-dir mods/pvphit/.work/liftdeck-animation-20261203/reproduction \
  --baseline mods/pvphit/.work/liftdeck-animation-20261203/baseline.json
```

The reviewer refuses a verification directory inside this art directory. It then checks:
- the render inventory, and the source and renderer hashes
- that all 77 frames decode to the same RGBA as a fresh saved-source reproduction
- alpha margins and ownership masks
- the rest endpoints
- that the transfer glow appears only on steps 7–10
- that the arm is out of its rest pose on steps 1–14, and the cycle starts and ends folded
- that damage is applied in every damaged frame and construction steps are distinct
- that none of the 5,949 baseline files changed

The baseline leaves out `.work/` evidence and other sessions' in-flight work (listed
in `preservation.json`). No preexisting file was changed. No runtime sequence, rule,
weapon, map or gameplay value is changed. No in-game verification is claimed.

**Status:** awaiting owner review of the native GIFs.
