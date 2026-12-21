# Kiln Directorate — game asset roadmap

Status tracker for finishing the game's assets. Update the checkboxes and the progress
table whenever an item lands (same commit as the work).

**Target (owner decision, 2026-12-21):** one complete original faction, the Kiln
Directorate, at parity with one Red Alert side (about 43 units and buildings), plus the
theme around it: audio, music, terrain, UI and maps. Red Alert stays as the opponent.
Naval is planned as the last milestone and can be dropped.

**Rules that apply to every item**
- The owner names roles, costs, prerequisites and weapon values. Proposals are marked
  *proposal* until accepted; nothing is invented silently.
- Original art and names only, in the existing Kiln look (gunmetal, brass, ceramic,
  amber lights, cyan induction glow, green ownership mask).
- New tools import accepted tools unchanged; changes to reviewed tools go through
  `tools/tool-revisions.json`.

## Pipeline per asset

Every unit and building goes through the same gates. In the tables below each step is a
column; mark it `✓` when done, `~` when in progress, `—` when not needed.

| Step | Meaning | Gate |
|---|---|---|
| **R** Role | Name, role and values proposed | Owner accepts |
| **S** Static | Design render and native-size boards | Owner accepts the look |
| **A** Anim | Animation, native GIFs, reviewer passes | Owner accepts the motion |
| **P** Packed | Runtime sheets, icon, sequences | Packer validates every cell |
| **G** Gameplay | Rules, weapons, strings, voices, sounds wired; lab passes | Lab passes |
| **T** Playtest | Played by the owner, balance tuned | Owner signs off |

## Progress

| Area | Done | Target | % |
|---|---|---|---|
| Buildings | 8 | 13 | 62% |
| Defenses | 2 | 6 | 33% |
| Infantry | 3 | 6 | 50% |
| Vehicles | 6 + MHQ (placeholder art) | 10 | 65% |
| Aircraft | 3 | 4 | 75% |
| Naval (optional) | 0 | 3 | 0% |
| **Units and buildings** | **22.5** | **42** | **54%** |
| Theme (audio, music, terrain, UI, maps) | — | — | ~25% |

Counted as done when it is in gameplay with final art (step G). Playtest sign-off is
tracked separately in Milestone 1.

---

## Milestone 1 — Playtest and balance what exists *(in progress)*

Goal: everything already in the game is balanced and signed off before the roster grows.

- [x] Balance duel table tool (`check_duel_table.py`) and private Kiln Sandbox map
- [x] Refit Gantry hit shape fixed; Kiln building armour Concrete → Wood
- [ ] Owner playtest of each unit and building, notes recorded in `docs/first-human-playtest.md`
- [ ] Balance pass from duel table results + playtest notes
- [ ] Listening sign-off: UnitLost, AirUnitLost, Training tones; infantry voices; aircraft weapon sounds
- [ ] Owner sign-off (step **T**) per actor:

| Actor | Name | T |
|---|---|---|
| FC.HQ / FC.MHQ | Directorate HQ / mobile HQ | |
| FC.GENERATOR | Pressure Generator | |
| FC.PROCESSOR | Processor | |
| FC.FACTORY | Factory | |
| FC.MUSTER | Muster Hall | |
| FC.LIFTDECK | Lift Deck | |
| FC.REFIT | Refit Gantry | |
| FC.LAB | Induction Laboratory | |
| FC.GATEWATCH | Gatewatch Twin Sentry | |
| FC.FLAK | Flak Stack | |
| FC.HAULER | Slag Hauler | |
| FC.SCOUT | Relay Scout | |
| FC.TANK | K-6 Induction Tank | |
| FC.SIEGE | Brace Mortar Carrier | |
| FC.CINDER | Cinder Assault Carrier | |
| FC.LANCE | L-9 Lance Destroyer | |
| FC.TROOPER | Line Trooper | |
| FC.BREACHER | Coil Breacher | |
| FC.ENGINEER | Foundry Engineer | |
| FC.SKIMMER | Draft Skimmer | |
| FC.ANVIL | Anvil Gunship | |
| FC.BARGE | Lift Barge | |

## Milestone 2 — Close the core gameplay gaps

Goal: the faction has every answer a Red Alert side has in a normal match.

| Asset | Role | R | S | A | P | G |
|---|---|---|---|---|---|---|
| FC.MHQ art | Mobile HQ (gameplay done, uses the Hauler sprite) | ✓ | | | | ✓ |
| Heavy ground defense | Strong anti-armor emplacement (Tesla-coil tier) | | | | | |
| Walls | Buildable wall segments | | | | | |
| Anti-air vehicle | Mobile AA escort for the army | | | | | |
| Armored transport | Carries infantry (APC role) | | | | | |
| Cinder / Lance effects | Muzzle, impact and wreck effects (step S3) | ✓ | | | | |

## Milestone 3 — Economy and tech buildings

| Asset | Role | R | S | A | P | G |
|---|---|---|---|---|---|---|
| Advanced generator | Higher power output | | | | | |
| Storage silo | Extra slag storage | | | | | |
| Radar / survey tower | Minimap, unlocks mid-tier | | | | | |

## Milestone 4 — Audio pass

- [ ] Unique weapon sounds: Cinder, Lance (step S4), Trooper, Breacher, Gatewatch, Flak
- [ ] Unique explosion / death sounds for vehicles and buildings
- [ ] The ~15 announcements heard in normal play (building complete, low power, base under attack, unit ready, insufficient funds, …) — currently 9 of 113 are custom
- [ ] Building sounds: construction, power down, sell
- [ ] Owner listening sign-off

## Milestone 5 — Finish the roster

| Asset | Role | R | S | A | P | G |
|---|---|---|---|---|---|---|
| Infantry 4 | Flamer or other special weapon | | | | | |
| Infantry 5 | Scout (dog role) | | | | | |
| Infantry 6 | Elite unit (Shock-trooper tier) | | | | | |
| Minelayer | Lays mines | | | | | |
| Fixed-wing strike plane | Bombing / strike runs | | | | | |
| Airfield | Builds and rearms fixed-wing planes | | | | | |

## Milestone 6 — Superweapons

| Asset | Role | R | S | A | P | G |
|---|---|---|---|---|---|---|
| Superweapon 1 | Strike superweapon (nuke tier) | | | | | |
| Superweapon 2 | Support superweapon (Iron Curtain / Chronosphere tier) | | | | | |
| Superweapon effects + announcements | Launch, impact, ready / detected speech | | | | | |

## Milestone 7 — World and presentation

- [ ] Terrain: decide which climates to support; build the missing Kiln tilesets (1 of 4 custom today: temperate-industrial)
- [ ] Maps: a playable set (proposal: 4–6 maps, 2–4 players) beside Pressure Station Nine
- [ ] UI: finish the custom chrome; custom cursors
- [ ] Music: original soundtrack (proposal: menu theme + 4–6 in-game tracks)
- [ ] Remaining announcements (rest of the 113)

## Milestone 8 — Naval *(optional, last)*

| Asset | Role | R | S | A | P | G |
|---|---|---|---|---|---|---|
| Naval yard | Builds and repairs ships | | | | | |
| Submarine | Anti-ship | | | | | |
| Attack boat | Fast patrol / anti-air | | | | | |
| Transport boat | Carries ground units | | | | | |

## Milestone 9 — Release

- [ ] Full owner playtest of the finished faction against Red Alert
- [ ] Final balance pass
- [ ] Packaging check (only referenced art ships), release build
- [ ] Remove placeholders (none may remain: check sequences for borrowed sprites)

---

## Change log

- 2026-12-21: roadmap created. Target set to one full faction with naval last.
