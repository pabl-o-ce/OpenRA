# Draft Skimmer — static design v3 (offline)

Kiln Directorate army expansion, aircraft step 1. Offline review art only: not packed, no
sequences or rules, not in game.

- v3 = metal recolour of the accepted v2 gothic design (materials only; geometry hash-checked),
  made by `tools/aircraft_recolor.py` + `tools/aircraft_metal.py` and rendered with the
  unchanged `tools/aircraft_visuals.py`. v1 and v2 are kept in `.work/aircraft-skimmer-20261203/`.
- Source: `art/source/aircraft/skimmer.blend` (byte-identical to the accepted draft
  `skimmer-v3-draft2.blend`)
- Review: `tools/review_aircraft.py --verification-dir <isolated> --baseline <baseline.json>`
- Contract: 128×128 RGBA, scale 0.5, offset 0,−7, ortho 4.9, forward −Y, non-classic facings,
  flat-disc 1×4 rotor overlay, no landed pose. Model scale 1.25.

## Owner acceptance

- 2026-12-03: v2 gothic design accepted ("go ahead"); v2 animation accepted ("accept").
- 2026-12-03: v3 metal recolour accepted together with the Anvil look ("accept").
