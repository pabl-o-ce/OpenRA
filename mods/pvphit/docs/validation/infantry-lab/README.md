# Kiln Warden infantry: private lab (2026-12-03)

`python3 tools/check_infantry.py --tag <TAG> --display :141` writes a private lab map into an
ignored `.work/infantry-lab-<TAG>/` (existing maps are untouched). It runs `--check-yaml` and
`--check-missing-sprites`, starts the game in Xvfb, records `review.mkv` and takes screenshots. The
script is `tools/infantry_lab.lua`; the expected numbers are the owner-accepted table
([`../../army-expansion/soldier-values-proposal.md`](../../army-expansion/soldier-values-proposal.md)).

Run `20261203c`: **42/42 checks passed, suite complete**; both engine checks reported 0 errors.

| Area | Checked |
|---|---|
| Production | Muster Hall builds each unit; costs 150 / 400 / 500 and HP 6000 / 5500 / 3000 are exact |
| Movement | all three move on order (run animation in `running.png`) |
| Trooper carbine | 1650 vs infantry, 440 vs light, 110 vs heavy; reloads every 20 ticks; no hit at 7 cells |
| Breacher coil | 1250 vs infantry, 4250 vs light, 5000 vs heavy; reloads every 55 ticks; no hit at 7 cells |
| Deaths | Default/Bullet/Explosion → fall, Fire → burned, Electricity → electrocuted, for all 15 victims |
| Real weapons | Cinder kill shows burned; Lance and K-6 kills show electrocuted; a K-6 crushes a Trooper |
| Engineer | captures an enemy generator and a neutral Facility, instantly repairs an own generator; consumed each time; the Scout still cannot capture Furnace buildings |

Checked by eye in the screenshots:

- **Facings.** The diagonal directions point the right way: the NE soldier aims up-right and the SW soldier down-left.
- **Ownership.** Tester (red) and Blue both recolour correctly while alive.
- **Death palette bug, found and fixed.** Dying and crushed Wardens first showed the raw green enamel. The engine's
  default death palettes (`player`, `effect`) ignore the Furnace hue shift; `^FCSOLDIER` now sets
  `furnace-player` for both, and run `c` shows them in the owner's colour.

Not covered: human balance judgement, listening to the voices, multiplayer sync.

## Coil Breacher requires the Laboratory (2026-12-15)
`FC.BREACHER` prerequisites are now `~fc.infantry, fc.factory, fc.lab` (owner decision). `check_infantry.py`
refuses to run unless the rules say so, and the lab adds two tech-tree checks (no `fc.lab` before the
Induction Laboratory; all three prerequisites met once it stands). `Player.Build` ignores prerequisites,
so the gate is not checked as a refused build. `check_infantry.py --tag breacher-lab-20261215`: 44/44 pass.
