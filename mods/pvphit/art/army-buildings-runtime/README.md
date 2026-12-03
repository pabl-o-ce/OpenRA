# Army-expansion buildings: runtime sprites (gameplay integration)

Created 2026-12-03. These are the engine sheets for the **Muster Hall**, **Flak Stack**
and **Lift Deck**. They are packed from the owner-accepted v2 gothic-detail animations
([`../army-expansion-v2-animation/`](../army-expansion-v2-animation/README.md)).

Owner decisions:
- use v2 for all three buildings
- gameplay values proposed from the existing roster and approved
- **option A**: integrate all three now

Muster Hall and Lift Deck production goes live when the soldier and aircraft categories
add buildable units.

## Files

| Building | Image | Sheets |
| --- | --- | --- |
| Muster Hall | `fc-muster` | idle 8, damaged-idle 8, make 12, build-top 5, damaged-build-top 5 (door-only overlay) |
| Flak Stack | `fc-flak` | idle, turret 32, recoil 32×4, make 5, damaged variants, muzzle (shared `art/motion-effects/scout-muzzle.png`) |
| Lift Deck | `fc-liftdeck` | idle 8, damaged-idle 8, make 12, active 16, damaged-active 16 (rearm cycle) |

Each building folder also holds an `icon.png` and an `export-manifest.json`.

Wiring:
- Sequences: `sequences/army-buildings.yaml` (generated).
- Rules: `rules/army-buildings.yaml`.
- Weapon: `weapons/army-buildings.yaml` (`FCFlakGun`).
- Strings: `fluent/army-buildings.ftl`.
- `mod.yaml`: four additive lines. Existing actors, weapons and strings are unchanged.

## Gameplay values (approved)

| | Muster Hall | Flak Stack | Lift Deck |
| --- | --- | --- | --- |
| Footprint | 3×3 (`xxx xxx ===`) | 1×1 | 2×2, one pad |
| Cost | 600 | 700 | 800 |
| HP | 80,000 | 35,000 | 80,000 |
| Power | −20 | −40 | −20 |
| Prerequisites | `fc.generator, ~fc.hq` | `fc.generator, ~fc.hq` | `fc.factory, ~fc.hq` |
| Palette order | 25 | 45 | 35 |
| Provides / produces | `fc.infantry`; Infantry, Soldier | air targets only (`^AACannon`, burst 2, range 8c0) | `fc.aircraft`; Aircraft, Helicopter; rearm pad |

Build time is derived from cost, as for the existing buildings.

## Pack

```sh
python3 mods/pvphit/tools/pack_army_buildings.py                  # refuses to overwrite
python3 mods/pvphit/tools/pack_army_buildings.py --validate-only  # re-checks every cell
```

The packer:
- checks the v2 render receipts, sidecars and provenance before packing
- checks every packed cell against its source render
- masks the Muster door overlay to the changing door pixels only (3,044 px), minus
  anything the idle loop animates

## In-game lab (private, `.work` only)

```sh
python3 mods/pvphit/tools/check_army_buildings.py --tag <tag>   # Xvfb :137
```

It generates `.work/army-buildings-<tag>/`, a 64×64 lab map. The map re-enables E1 and
HELI only inside its own inline rules, so Muster Hall and Lift Deck production can be
exercised. Last passing run: `.work/army-buildings-20261203h` (27 checks plus the completion line; the door strip is in `-20261203g`). It checks:

- **Paid production:** each building's real queue spends exactly 700, 600 and 800.
- **Gating:**
  - The Lift Deck stays locked without a factory.
  - Losing the Muster Hall or Lift Deck removes `fc.infantry` or `fc.aircraft`.
- **Power:** draws of 40, 20 and 20.
- **Flak targeting:**
  - It damages an `AirborneActor` target (900 per hit).
  - It does no damage to ground targets.
  - A full-health sale refunds 350.
- **Muster Hall:**
  - It trains soldiers, who exit through the south door.
  - The roll-up door opens during exit. See `muster-door-video-strip.png`, taken from
    the 15 fps recording; the door is open for well under a second, so the 2 s
    screenshots miss it.
- **Lift Deck:**
  - It produces an aircraft.
  - After the aircraft spends all its ammo, it returns to the pad and is rearmed
    (ammo 0 → 7).

Native captures of intact and damaged buildings (three team colours, eight Flak
facings) are in the lab folder.

**Lab finding fixed during integration:** RA soldiers use
`BuildAtProductionType: Soldier`, so the Muster Hall produces `Infantry, Soldier`
(the same as RA barracks).

**Scope:** private Linux Xvfb lab. No human balance, feel or listening acceptance
is claimed.

**Addendum 2026-12-03:** the owner reviewed the lab evidence and accepted the gameplay integration of all three buildings (v2 art, approved values, option A). Not committed.
