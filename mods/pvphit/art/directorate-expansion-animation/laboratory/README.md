# Induction Laboratory animation candidate

Created 2026-12-03 as an offline animation quality target for the Induction
Laboratory expansion candidate. It is artwork only. The Laboratory remains
outside gameplay. Its tech-tree purpose, cost, prerequisites, footprint, power
and balance are undefined, so `active` is a generic operating loop, not
tied to research or power. Nothing is wired into sequences, rules or maps.

## Layers

| Layer | Frames | Tick | Content |
| --- | --- | --- | --- |
| `rest` | 1 | — | Matches the static design render |
| `idle` | 8 | 80 ms | Cyan seams and the instrument slit breathe slowly; seamless loop |
| `active-mechanics` | 16 | 80 ms | Three shield fins lean out up to 6° in turn and settle; seams and slit brighten; no field glow |
| `active` | 16 | 80 ms | Same plus field bands between the induction rings: a charge travels front to rear (steps 1–6), all four bands peak (7–10), then fade |
| `make` | 12 | 160 ms | Construction, played once; the last step is the rest pose |
| `damaged-idle` | 8 | 80 ms | Static damage set; the front seam and the slit flicker unevenly |
| `damaged-active` | 16 | 80 ms | Active cycle with damage applied; the front field band sputters and the front seam flickers |

Construction raises the foundation, then the sealed block and deck, the control vault and front terminal, and the coil (cradles, chamber and rings). The shield fins grow up from the deck at their pivots, then the insulators, rear power unit and cable appear. Finally the cyan instruments light.

The iron rings hide most of the cyan seams at native size. The visible charge travel is therefore carried by the field bands, and the seam glow is secondary detail.

## Source and reproduction

The reviewed static model remains `../../source/directorate-expansion/laboratory.blend`.
The separate editable animated source is
`../../source/directorate-expansion/laboratory-animated.blend`. It keeps the
original scene and materials and adds editable controls and actions:
- shield-fin pivots at each fin's base on the deck
- per-seam and instrument-slit materials
- four explicit emissive field-band meshes
- construction groups

Timeline markers name each range. There is no particle simulation, cache or render-time randomness. Damage geometry is applied at render time from the static model's `fc_damage_*` tags, using the same rules as `tools/directorate_expansion_visuals.py`.

Frames are 256×256 RGBA. They use the established building camera: scale 0.5, offset `(0,-14)`, orthographic scale 9.8, one facing. The animated seam and slit materials have Cycles light sampling turned off, so their pulse steps do not reshuffle render noise across the sprite. The field bands keep light sampling, so their glow lights the chamber.

To render the saved source into a fresh directory, run from the repository root:

```sh
ALSOFT_DRIVERS=null blender --background --factory-startup \
  --python mods/pvphit/tools/laboratory_animation.py -- render \
  --output /absolute/path/to/new-render-directory
```

A render directory is single-use and must not already exist. `prepare` refuses to replace an existing animated source. When using Blender MCP instead, first inspect the live session and any registered render jobs. Never open a file over the user's live file.

## Review and evidence

These products are offline composites, not engine captures. Recoloring does not verify `PlayerColorShift`.
- `native-idle.gif`, `native-active.gif` (mechanics beside the field glow), `native-make.gif` and `native-damaged.gif`. Each shows the sprite at native 128 px display size on ash and concrete.
- `native-active-phases.png`
- `native-ownership.png`, which shows rest and the field peak in four illustrative colors.
- `native-rest-comparison.png`

The export was rendered with Blender 5.3.0. The static design renders used 5.2.x, and the static seams lit their surroundings. The animated rest differs from static `intact/00.png` in 325 pixels by at most four channel levels. Damaged idle step 0 differs from `damaged/00.png` in 337 pixels by at most four levels.

The `.work/` inputs below are git-ignored local evidence, so these commands
reproduce only on the recording machine or after regenerating those inputs.

```sh
python3 mods/pvphit/tools/review_laboratory_animation.py \
  --verification-dir mods/pvphit/.work/laboratory-animation-20261203/reproduction \
  --baseline mods/pvphit/.work/laboratory-animation-20261203/baseline.json
```

The reviewer refuses a verification directory inside this art directory. It then checks the following:
- the render inventory and the source and renderer hashes (renderer hashes are accepted through `tools/tool-revisions.json`)
- that every frame decodes to the same RGBA as a fresh saved-source reproduction
- alpha margins and ownership masks
- the rest endpoints
- that the field glow appears only in steps 1–10, that damage is applied, and that construction steps are distinct

It also records loop change counts. The baseline is a 5,297-file snapshot of the mod, taken before this work. `preservation.json` was written before one intended preexisting-file change: a pointer to this README appended to `../README.md`.

No runtime sequence, rule, weapon, map or gameplay value is changed. No in-game verification is claimed.

## Owner acceptance (2026-12-03)

The owner accepted the v1 Laboratory animation look on 2026-12-03 (asked in the aircraft session).
Game integration of the Refit Gantry and Laboratory belongs to the buildings session (support v2
plan, Phase C), which uses the v2 art.
