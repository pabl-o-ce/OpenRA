# Anvil Gunship — static design candidate (offline)

Kiln Directorate army expansion, aircraft step 2 (Stage A). Offline review art only: not packed,
no sequences or rules, not in game. Requires the Induction Laboratory (rules later).

- Look (owner direction 2026-12-03): dark iron and brushed steel with oxide accents, ceramic only
  on small trim (`tools/aircraft_metal.py`). Original grimdark-gothic design: armored keel and
  oxide belly plates, citadel with amber lancet windows, four corner fans on outriggers with
  flying buttresses and pinnacles, keel-slung induction cannon with cyan seams, rear stacks and
  banner with the faction badge. Model scale 1.25.
- Source: `art/source/aircraft/anvil.blend` (`tools/anvil_visuals.py`, imports `aircraft_visuals.py` unchanged)
- Review: `tools/review_anvil.py --verification-dir <isolated> --baseline <baseline.json> --skimmer-v3 <review dir>`
- Contract: 192×192 RGBA, scale 0.5, offset 0,−7, ortho 7.35 (26 px/BU, same as vehicles), forward −Y,
  non-classic facings. Four flat blade discs share one 1×4 rotor overlay. No landed pose.
- Boards: `design-review.png`, `native-roster-comparison.png`, `native-altitude.png`,
  `native-ownership.png`, `native-palette.png` (Skimmer v2 90.9 → v3 draft 71.4, Anvil 70.1 mean brightness).

Skimmer v3 (metal recolour, materials only, geometry hash-checked) is still a draft:
`.work/aircraft-anvil-20261203/skimmer-v3-draft2.blend`, review render in `skimmer-v3-draft2-review/`.

## Owner acceptance

2026-12-03: the owner reviewed the boards and said "accept" — the Anvil static design (source sha256
`814550296f5c47122b74ef0233125a8da21120bdbbd559508c91e3c6ae57af83`) and the Skimmer v3 metal recolour are accepted as offline candidates.
Stage B (Skimmer v3 finalisation, Anvil animation) follows.
