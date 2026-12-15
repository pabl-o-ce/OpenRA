# Kiln Wardens: gameplay values (ACCEPTED, wired)

Proposed 2026-12-03 at the owner's request; **accepted by the owner the same day ("accept and go ahead"),
including option 1 below**. Wired in `rules/fc-infantry.yaml`, `weapons/fc-infantry.yaml`,
`sequences/fc-infantry.yaml`, `audio/infantry-voices.yaml` and `fluent/fc-infantry.ftl`; checked in a
private lab ([`../validation/infantry-lab/`](../validation/infantry-lab/README.md)). All three inherit
Red Alert's `^Soldier` (selection, crushing, death sounds, production queue) with `TakeCover` removed
(no prone, as decided).

## Design intent

- The Kiln Wardens are heavy, armoured, expensive infantry: tougher and slower than Red Alert's
  rifleman, fewer on the field.
- They do **not** replace Furnace vehicles. Troopers hold ground against infantry, Breachers hunt
  vehicles, and the Engineer is a one-shot specialist.
- All numbers sit on the same scale as the accepted Furnace roster: Scout 450, K-6 tank 1000,
  Cinder 1100, Lance 1600.

## Units

| | Line Trooper | Coil Breacher | Foundry Engineer |
|---|---|---|---|
| Actor | `FC.TROOPER` | `FC.BREACHER` | `FC.ENGINEER` |
| Role | anti-infantry line | anti-vehicle | capture / instant repair (consumed) |
| Cost | **150** (RA rifleman: 100) | **400** (RA rocket soldier: 300) | **500** (RA engineer: 400) |
| HP | **6000** (RA rifleman: 5000) | **5500** | **3000** |
| Armor | None (infantry) | None | None |
| Speed | **50** (RA rifleman: 54) | **46** | **50** |
| Sight | 5c0 | 5c0 | 4c0 |
| Weapon | `FCWardenCarbine` | `FCCoilLauncher` | none |
| Prerequisites | `~fc.infantry` (Muster Hall) | `~fc.infantry`, `fc.factory`, `fc.lab` (2026-12-15) | `~fc.infantry` |
| Build order | 10 | 20 | 30 |
| Voice set | `FurnaceTrooper` | `FurnaceBreacher` | `FurnaceEngineer` |

The Breacher is gated behind the factory so anti-vehicle infantry comes once vehicle tech exists.
Owner 2026-12-15: it also requires the Induction Laboratory (`fc.lab`), as the buildings brief suggested.
Build time follows cost, the engine default; no `BuildDuration` override.

## Weapons

| | `FCWardenCarbine` (Trooper) | `FCCoilLauncher` (Breacher) |
|---|---|---|
| Reload | 20 ticks | 55 ticks |
| Range | 5c0 | 5c512 |
| Projectile | InstantHit | Bullet, speed 700, `fc-bolt` image (placeholder) |
| Damage / spread | 1100 / 64 | 5000 / 128 |
| Versus None / Wood / Light / Heavy / Concrete | 150 / 20 / 40 / 10 / 10 | 25 / 70 / 85 / 100 / 60 |
| Damage type | `BulletDeath` | `ElectricityDeath` (coil: owner decision) |
| Targets | ground only | ground only (air defence stays with the Flak Stack) |
| Fire sound | placeholder `scout.wav` until the audio pass | placeholder `induction.wav` |

## Foundry Engineer

The owner decided it is consumed on capture (Red Alert style). It would:

- capture `furnace-facility` (the neutral Facilities that pay a trickle), consumed, with a 125-tick capture delay (same as the Scout);
- instantly repair own Furnace buildings, consumed (`InstantlyRepairs`; Furnace buildings already inherit `InstantlyRepairable`).

**Open question:** Furnace buildings are currently not capturable (`^FCBUILDING` has `-Capturable`), and
all maps are Kiln against Kiln. So today the Engineer can only take Facilities, which the Scout already
captures without being consumed. Options:

1. **(Recommended; accepted)** Let the Engineer, and only the Engineer, capture enemy Furnace buildings (a new
   capture type on `^FCBUILDING`, 200-tick delay as in Red Alert). This changes existing buildings, so it
   needs your explicit yes.
2. Keep buildings uncapturable. The Engineer is then a repair and Facility specialist; drop its cost to about 300.

## How it plays (25 ticks = 1 second)

| Attacker → target | Shots | Time |
|---|---|---|
| Trooper → Trooper | 4 | 2.4 s |
| Trooper → Scout | 35 | 27 s (don't) |
| Breacher → K-6 tank | 10 | 20 s alone; four Breachers (1600) ≈ 4.4 s |
| Breacher → Scout | 4 | 6.6 s |
| Breacher → Trooper | 5 | 8.8 s (weak, as intended) |
| Scout gun → Trooper | 23 | 13 s (the Scout gun keeps the K-6's 30% against infantry) |
| Cinder → Trooper | 3 | 2.4 s, with splash (Cinder is the infantry counter) |
| K-6 tank → Trooper | 4 | 7.2 s |
| Lance → Trooper | 3 | 10 s (Lance is anti-armour) |

Tracked Furnace vehicles crush all three (the `die-crushed` art).

## Required change to existing weapons (owner decision on death types)

The decided death mapping only shows in game if the existing weapons carry those damage types. Today
they all deal `ExplosionDeath`. At wiring time:

| Weapon | Now | Becomes |
|---|---|---|
| `FCCinderProjector` (Cinder) | ExplosionDeath | **FireDeath** (burned death) |
| `FCLanceDriver` (Lance) | ExplosionDeath | **ElectricityDeath** (electrocuted death) |
| `FCInduction` (K-6 tank, induction coil) | ExplosionDeath | **ElectricityDeath** |
| `FCScoutGun`, `FCMortar` (inherit `FCInduction`) | ExplosionDeath | keep **ExplosionDeath**, by explicit override, so they don't inherit the tank's change |

Only the damage type changes; no damage numbers. These weapons live in files the vehicle session owns
(`weapons/furnace.yaml`, `weapons/expansion-vehicles.yaml`), so the edit is made at wiring time.

## Voices (built, awaiting a listen)

- `audio/infantry/`: 17 original synthesized clips (`tools/build_infantry_voices.py`); `audio/infantry-voices.yaml` (not registered).
- Each unit gets 2 select clips, a move clip, and attack (Trooper, Breacher) or action (Engineer). The commands sit at the same loudness as the vehicle voices.
- All three share 3 deaths, a burned death and an electrocuted death, at the same loudness as the vehicle death sounds.
- Listen to everything at once: `art/army-expansion-infantry-animation/warden/voices-preview.wav` (kept out of `audio/` so it does not ship).

## After acceptance (wiring step)

1. `rules/fc-infantry.yaml` and `weapons/fc-infantry.yaml` with the accepted values.
2. Move the draft `art/army-expansion-infantry-runtime/fc-infantry-sequences.yaml` into `sequences/`, and register it with the voices in `mod.yaml`.
3. Add names and descriptions to `fluent/`.
4. Apply the death-type change above.
5. Run the engine checks (`--check-yaml`, `--check-missing-sprites`) and a lab map to verify facings, offset, deaths, crushing and capture in game.
