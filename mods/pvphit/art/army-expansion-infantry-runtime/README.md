# Kiln Wardens: runtime sprite sheets (wired)

Packed 2026-12-03 from the owner-accepted Phase C animation
([`../army-expansion-infantry-animation/warden/`](../army-expansion-infantry-animation/warden/README.md)).
First packed as sprites only; after the owner accepted the gameplay values (same day) the sequences
moved to `sequences/fc-infantry.yaml` (written by the packer) and are loaded by `mod.yaml`.

## Contents

- `<unit>/<clip>.png` + `.yaml` for `trooper`, `breacher` and `engineer`: 80 × 80 cells, 8 columns,
  facing-major. Engine PNG metadata is embedded with `OpenRA.Utility pvphit --png-sheet-import`, as for
  the Cinder and Lance sheets.
  - Clips: `stand`, `run`, `shoot` (not for the Engineer), `idle1`, `idle2`, `die1` (shot/explosion),
    `die2` (burned), `die3` (electrocuted) and `die-crushed`.
  - Frame counts: Trooper and Breacher 172, Engineer 124.
- `<unit>/icon.png`: the accepted 64 × 48 cameo.
- `<unit>/export-manifest.json`: sheet hashes and the sequence contract.
- The sequences for `fc-trooper`, `fc-breacher` and `fc-engineer` are in `../../sequences/fc-infantry.yaml`.

## Sequence contract

| Setting | Value |
|---|---|
| Scale | `0.5` |
| Offset | `0,-12` (anchor at 64 px in an 80 px frame) |
| Facings | 8, `UseClassicFacings: false`, engine facing i uses source facing `[4,5,6,7,0,1,2,3][i]` (the same half-turn mapping as the vehicles) |
| Ticks | run 100, shoot 80, idles 120, deaths 80 ms |
| Deaths | Red Alert numbering kept: `die1`–`die4` use the shot/explosion art, `die5` the burned art (`FireDeath`, Cinder weapons), `die6` the electrocuted art (`ElectricityDeath`, Lance and coil weapons) |
| `stand2` | aliases `stand`, for `^Soldier` stand sequences |

## Checks

- Every accepted frame matched its reviewed hash before packing, and kept the 2 px margin.
- Every sheet cell matches its accepted frame exactly. Alpha is exact everywhere; RGB is exact wherever alpha > 0.
- Every sheet carries `FrameSize: 80,80` and the right `FrameAmount` in its engine metadata.
- Re-check without rewriting: `python3 tools/pack_infantry.py pack --validate-only`.

**Verified in game** (`tools/check_infantry.py`, [`../../docs/validation/infantry-lab/`](../../docs/validation/infantry-lab/README.md)):
`--check-missing-sprites` is clean; the diagonal facings point the right way (the engine counts facings
counter-clockwise from north, the renders counter-clockwise from the south-facing front view, so engine
facing i = render i+4); each damage type shows its death art; deaths and crushed bodies use the
`furnace-player` palette so they keep the owner's colour.
