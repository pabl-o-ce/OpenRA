# Refit Gantry animation candidate

Created 2026-12-03 as an offline animation quality target for the Refit Gantry
expansion candidate. It is artwork only. The Gantry remains outside gameplay;
repair behavior, cost, prerequisites, footprint, power and balance are undefined.
Nothing is wired into sequences, rules or maps. Layer names follow common
building conventions so a later integration has an obvious mapping. They are
not a runtime contract.

## Layers

| Layer | Frames | Tick | Content |
| --- | --- | --- | --- |
| `rest` | 1 | — | Parked pose; matches the static design render |
| `idle` | 8 | 80 ms | Pod lamps pulse slowly; carriage settles very slightly; seamless loop |
| `active-mechanics` | 16 | 80 ms | Repair cycle without effects, for review |
| `active` | 16 | 80 ms | Same cycle with a brief weld flash and sparks at the tool head (steps 7–10) |
| `make` | 12 | 160 ms | Construction, played once; the last step is the rest pose |
| `damaged-idle` | 8 | 80 ms | Idle with the static damage set; the lamp on the damaged side flickers |
| `damaged-active` | 16 | 80 ms | Active cycle with damage applied; motion unchanged |

The repair cycle works like this:
- The bridge travels forward over the deck while the carriage centers on it.
- The tool head lowers on the stretching hoist piston, the grippers close, and the wrist turns while the weld flashes.
- The tool head then rises, and the bridge and carriage return to park.

No vehicle is shown on the deck.

Construction raises the foundation, then the deck, the pods and cabinets, the piers, and the overhead rails. The bridge spans out next, then the carriage, and finally the lamps light.

## Source and reproduction

The reviewed static model remains `../../source/directorate-expansion/refit.blend`.
The separate editable animated source is
`../../source/directorate-expansion/refit-animated.blend`. It keeps the original
scene and materials and adds editable actions and controls:
- bridge travel
- carriage travel
- hoist extension (wrist, grippers, piston, cable)
- gripper close
- per-pod lamp lens materials
- construction groups
- explicit emissive weld meshes

Timeline markers name each range. There is no particle simulation, cache or render-time randomness. Damage geometry is applied at render time from the static model's `fc_damage_*` tags, using the same rules as `tools/directorate_expansion_visuals.py`.

Frames are 256×256 RGBA. They use the established building camera: scale 0.5, offset `(0,-14)`, orthographic scale 9.8, one facing. The animated lamp lenses and weld meshes have Cycles light sampling turned off. Otherwise every lamp step would change the light-sampling tree and reshuffle render noise across the whole sprite.

The renderer's `prepare` command appends the static source. It refuses to replace an existing animated source. To render from the saved animated source into a fresh directory, run from the repository root:

```sh
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/refit_animation.py -- render \
  --output /absolute/path/to/new-render-directory
```

A render directory is single-use and must not already exist. When using Blender MCP instead, first inspect the live session and any registered render jobs. Never open a file over the user's live file.

## Review and evidence

These products are offline composites, not engine captures. Recoloring does not verify `PlayerColorShift`.
- `native-idle.gif`, `native-active.gif` (mechanics beside the weld effect), `native-make.gif` and `native-damaged.gif`. Each shows the sprite at native 128 px display size on ash and concrete.
- `native-active-phases.png`, with every active step and every construction step.
- `native-ownership.png`, which shows rest and the weld peak in four illustrative colors.
- `native-rest-comparison.png`, which compares the static design renders with the animated rest and damaged rest.

The export was rendered with Blender 5.3.0. The static design renders used 5.2.x. The animated rest differs from static `intact/00.png` in 428 pixels by at most one channel level. Damaged idle step 0 differs from `damaged/00.png` in 454 pixels by at most one level.

The `.work/` inputs below are git-ignored local evidence, so these commands
reproduce only on the recording machine or after regenerating those inputs.

```sh
python3 mods/pvphit/tools/review_refit_animation.py \
  --verification-dir mods/pvphit/.work/refit-animation-20261203/reproduction \
  --baseline mods/pvphit/.work/refit-animation-20261203/baseline.json
```

The reviewer checks the following, using the reproduction directory, which must lie outside this art directory:
- the render inventory and the source and renderer hashes (renderer hashes are accepted via `tools/tool-revisions.json`)
- that every frame decodes to the same RGBA as a fresh saved-source reproduction
- alpha margins and ownership masks
- rest-pose endpoints
- that the weld appears only in steps 7–10, that damage is applied in every damaged frame, and that construction steps are distinct

It also records per-step loop change counts. The baseline is a 5,206-file snapshot of the mod, taken before this work; the reviewer confirms none of those files changed.

No runtime sequence, rule, weapon, map or gameplay value is changed. No in-game verification is claimed.

`preservation.json` was written before one intended preexisting-file change:
a two-line pointer to this README appended to `../README.md`. Re-running the
reviewer against the same baseline therefore reports that file.

**Addendum 2026-12-03:** the native-size Refit Gantry GIFs were reviewed and
accepted by the project owner as an offline animation candidate. This covers the
look of the animation only, not gameplay integration, balance or in-game behavior.
