# Aircraft sprite lab (2026-12-03)

`tools/check_aircraft_lab.py --tag c` (script `tools/aircraft_lab.lua`). It's a private Linux
Xvfb/llvmpipe lab under `.work/aircraft-lab-c`. The lab map loads `sequences/fc-aircraft.yaml`
through its own `Sequences:` field and defines lab-only `AIRLAB.SKIMMER` / `AIRLAB.ANVIL`
(`^Helicopter`, 32-facing BodyOrientation, CameraPitch 120). `mod.yaml` and rules weren't
edited; the harness checks `mod.yaml` is unchanged at the end.

The actors use the proposed offsets from `art/aircraft-runtime/*/export-manifest.json`:
- rotor and slow-rotor `WithIdleOverlay`s on `airborne` / `!airborne`
- `Armament` LocalOffset with `MuzzleSequence: muzzle` and `WithMuzzleOverlay`

Weapons are placeholders (FCScoutGun / FCInduction). Within the lab map only, the muzzle runs at
Tick 400 so screenshots can catch it.

## Asserted by the script
- 32 facings x airborne/landed per unit: each actor keeps facing i*32 and the expected altitude.
- Each of 8 hovering attackers (one per 45°) hits its target:
  - Skimmer: 15 hits per direction.
  - Anvil: 4 hits per direction.

## Judged from the captures (visual, not pixel-measured)
- `skimmer-facings.png`, `anvil-airborne.png`, `anvil-landed.png`: every disc sits on its duct
  at all 32 facings, airborne and landed. The engine rotates the overlay offsets independently
  of the body sprite, so this also confirms the packed facing order.
- `skimmer-hover.gif`: the rotor spins.
- `skimmer-firing.png/.gif`, `anvil-firing.png/.gif`: the flash appears at the nose, toward the
  target, in all 8 directions.
- Engine draw order: rotors use ZOffsetFromCenter +1 and the muzzle +2, so both always draw
  above the hull. Facing away, the flash sits at or beyond the far edge of the nose and reads
  correctly. The offline concern ("muzzle over hull") isn't visible in the engine.
- Both units are left/right symmetric, so the sign of the rotor Y offsets doesn't affect the image.

## Limits
- Lab only: no gameplay values, production, husk or death sequences.
- Default CruiseAltitude (1280).
- Some dummy targets drift from their spawn cells during the duel. The per-direction hit check
  is still valid.
