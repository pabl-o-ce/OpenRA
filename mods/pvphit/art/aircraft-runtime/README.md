# Aircraft runtime sheets (packed offline, 2026-12-03)

Packed by `tools/pack_aircraft.py pack` from the owner-accepted animations in
`art/aircraft-animation/{skimmer,anvil}` (Skimmer v3 128 px, Anvil 192 px). Every source frame
was validated with the accepted reviewers and matched to its `export-manifest.json` hash, and
each sheet cell was compared back to its source frame (alpha exact; RGB exact where alpha > 0).

| sheet | cells | sequence |
|---|---|---|
| `idle.png` | 32 | `idle`: Facings 32, engine facing i = source (16+i)%32 |
| `rotor.png` | 4 | `rotor`: Length 4, default tick (40 ms) |
| `slow-rotor.png` | 4 | `slow-rotor`: Length 4, Tick 80 |
| `muzzle.png` | 8 x 3 | `muzzle`: Facings 8, engine direction j = source index (4+j)%8 |
| `icon.png` | 64x48 | `icon`, from assembled facing 4 |

All sequences: Scale 0.5, Offset 0,-7 (rotor and muzzle sprites are centred on the origin).

## State
- `sequences/fc-aircraft.yaml` started out unlisted. Since the owner decision of 2026-12-03 it is
  listed in `mod.yaml` and used by `rules/fc-aircraft.yaml`. Gameplay evidence:
  `docs/validation/aircraft-gameplay/`.
- Engine checks (`tools/pack_aircraft.py check`) run `--check-missing-sprites` and
  `--check-yaml` against a scratch copy of the mod in `.work/aircraft-pack-20261203` that
  lists the file. Both add no messages over an unmodified scratch copy. A negative control
  with a broken path is reported (see `negative-control.txt`).
- In-engine lab (2026-12-03, `docs/validation/aircraft-lab/`, lab-only actors): the proposed
  rotor and armament offsets look correct at all 32 facings, airborne and landed. The muzzle
  flash shows at the nose toward the target in 8 directions. The engine draws overlays above the
  hull (+1/+2), and the flash reads correctly facing away. Gameplay values are still open.
