# Muster Hall animation candidate

Created 2026-12-03 as an offline animation candidate for the owner-accepted static
Muster Hall design ([`../../army-expansion/`](../../army-expansion/README.md)). It is
artwork only. The Muster Hall remains outside gameplay; cost, power, prerequisites,
exit cell and balance are undefined. Nothing is wired into sequences, rules or maps.
Layer names follow the Refit Gantry / Laboratory convention so a later integration
has an obvious mapping. They are not a runtime contract.

## Layers

| Layer | Frames | Tick | Content |
| --- | --- | --- | --- |
| `rest` | 1 | — | Door closed; identical to the static design render |
| `idle` | 8 | 80 ms | Clerestory and barrack windows breathe; the apron rally beacon pulses twice; seamless loop |
| `active-mechanics` | 16 | 80 ms | Door cycle without effects, for review |
| `active` | 16 | 80 ms | Same cycle plus the lit interior and a strobing rally beacon while the door is open (steps 1–14) |
| `make` | 12 | 160 ms | Construction, played once; the last step is the rest pose |
| `damaged-idle` | 8 | 80 ms | Idle with the static damage set; the left buttress lamp (damaged side) flickers |
| `damaged-active` | 16 | 80 ms | Active cycle with damage applied; motion unchanged |

The door cycle:
- The roll-up shutter rises over steps 1–4. Each slat disappears into the lintel once it passes it.
- The door holds fully open for steps 4–10 (560 ms) and closes over steps 11–15.
- The door is at least partly open for steps 1–14 (1,120 ms).

No soldier is shown. **For the soldiers brief:** a unit leaving the hall must clear
the door within this window. If infantry walk-out turns out longer, the hold steps can
be extended in `LIFT` without changing anything else.

Construction raises the foundation, then the apron, plinth and steps, then the walls,
buttresses and door portal. The roof, lintel and ownership panel follow, then the
clerestory, ventilators, exhaust, lamps and rally post. The shutter drops in after
that, and finally the lamps and windows light.

## Source and reproduction

The reviewed static model remains `../../source/army-expansion/muster.blend`. The
separate editable animated source is `../../source/army-expansion/muster-animated.blend`.
It keeps the original scene and materials and adds editable actions and controls:
- per-slat door roll-up keys (`Door roll-up`)
- door drop-in (`Door`)
- emitter materials for the window glow, the left lamp, the right lamp and the rally beacon
- construction groups
- explicit emissive interior-flood and beacon-flare meshes (`Door effects`)

Timeline markers name each range. There is no particle simulation, cache or
render-time randomness. Damage geometry is applied at render time from the static
model's `fc_damage_*` tags, using the same rules as
`tools/directorate_expansion_visuals.py`. The animated emitters have Cycles light
sampling turned off, so their pulse steps do not reshuffle render noise across the sprite.

Frames are 256×256 RGBA. They use the established building camera: scale 0.5, offset
`(0,-14)`, orthographic scale 9.8, one facing. Rendered with Blender 5.3.0. The
animated rest and damaged idle step 0 are pixel-identical to the static
`intact/00.png` and `damaged/00.png`.

From the repository root:

```sh
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/muster_animation.py -- render \
  --output /absolute/path/to/new-render-directory
```

A render directory is single-use and must not already exist. `prepare` refuses to
replace an existing animated source. When using Blender MCP instead, first inspect
the live session and any registered render jobs. Never open a file over the user's live file.

## Review and evidence

These products are offline composites, not engine captures. Recoloring does not verify `PlayerColorShift`.
- `native-idle.gif`, `native-active.gif` (mechanics beside the effects), `native-make.gif`
  and `native-damaged.gif`. Each shows the sprite at native 128 px on ash and concrete.
- `native-active-phases.png`, with every active step and every construction step.
- `native-ownership.png`, which shows rest and door-open in four illustrative colors.
- `native-rest-comparison.png`, which compares the static design with the animated rest.

The `.work/` inputs below are git-ignored local evidence, so these commands reproduce
only on the recording machine or after regenerating those inputs.

```sh
python3 mods/pvphit/tools/review_muster_animation.py \
  --verification-dir mods/pvphit/.work/army-buildings-muster-animation-20261203/reproduction \
  --baseline mods/pvphit/.work/army-buildings-muster-animation-20261203/baseline.json
```

The reviewer refuses a verification directory inside this art directory. It then checks:
- the render inventory, and the source and renderer hashes
- that all 77 frames decode to the same RGBA as a fresh saved-source reproduction
- alpha margins and ownership masks
- the rest endpoints
- that the door is open exactly on steps 1–14 and holds still on steps 4–10
- that effects appear only on steps 1–14
- that damage is applied in every damaged frame and construction steps are distinct

It also records loop change counts. The baseline is a 5,402-file snapshot of the mod
taken before this work. It leaves out git-ignored `.work/` evidence and another
session's in-flight untracked Cinder/Lance files (listed in `preservation.json`).
No preexisting file was changed.

No runtime sequence, rule, weapon, map or gameplay value is changed. No in-game verification is claimed.

**Addendum 2026-12-03:** the native-size Muster Hall GIFs were reviewed and accepted
by the project owner as an offline animation candidate. This covers the look of the
animation only, not gameplay integration, balance or in-game behavior.
