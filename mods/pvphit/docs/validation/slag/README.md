# Refined slag integration — 2026-10-29

The reviewed candidate is integrated unchanged through a focused sequence
override. Original artwork, editable source, offline review and earlier asset
work are preserved. Base HEAD: `fed2c328ec6ac21e10ba65b6f27f223d5d7e0668` on
`pvphit-release-20250330`. The checkout includes uncommitted asset work; this
evidence describes that working tree, not a published build.

## Native in-game evidence

- [Original/refined comparison on ash and concrete](native-comparison.png):
  native pixel crops, with no resizing or recoloring. Rows are Slag Hauler,
  Relay Scout, K-6 and Brace Mortar Carrier; columns are red, blue, yellow,
  and purple ownership.
- [Full density strip and ash screenshot](display-density-and-ash.png),
  [full concrete screenshot](display-concrete-ownership.png).
- [Actual harvesting and delivery](harvest-and-delivery.gif),
  [harvesting frame](candidate-harvesting.png),
  [fully depleted field](candidate-depleted-field.png).

The fractured faces separate the resource from muted ground more clearly.
Dense patches are busier than the original. Ceramic vehicle silhouettes and
ownership panels remain distinguishable in these captures, including the
smaller scout. This is a local native-zoom inspection, not human accessibility
or combined-battlefield acceptance. No palette adjustments followed approval.

## Verified results

- Twelve distinct 24×24 RGBA states, unchanged order, scale 1, offset `(0,0)`,
  and a 288×24 sheet with embedded engine metadata. Every packed cell matches
  its reviewed source pixels; runtime sheet bytes equal the reviewed sheet.
- Fresh isolated reproduction matched all twelve PNG frames and the full
  sheet byte-for-byte. Exact alpha and cumulative coverage match the original;
  counts remain 58, 115, 164, 184, 220, 255, 257, 270, 300, 320, 342, and 348.
- Automated registration of the real screenshots found all twelve states on
  both ash and concrete: **24 exact opaque-pixel matches**, with transparent
  pixels and both zero-density samples matching bare terrain. The same check
  passed against the original-art baseline. The existing renderer mapping is
  `floor(11 * density / 12)`; zero density draws no resource sprite.
- World, Player, FC.HAULER and FC.PROCESSOR rules resolved under Pressure
  Station Nine are byte-identical before/after. See the retained YAML pairs.
- All **27 existing map files** are unchanged. The battlefield retains 260
  resource cells in two 49-cell and two 81-cell deposits, recalculating to
  398/686 units per home/contested deposit and **54,200 nominal credits** total.
  [Map/resource hashes and deposit bounds](map-preservation.json) are retained.
- A live free processor hauler harvested the functional fixture's 3×3 field,
  depleted it, and delivered all 50 recalculated ore units as **1,250 credits**.
  Its three loads began unloading at ticks **425, 882 and 1281**; final payment
  occurred at tick **1290**. Each accepted unit increased stored resources by 25.
- The candidate replay used the exact baseline recording, seed **1160064136**,
  and byte-identical fixture. All **2,498 consecutive ticks from 3 through 2500**
  match in world position, cell position, cash and stored resources. Logging
  starts after the free hauler's insertion/discovery callback. No desync or
  gameplay assertion failure occurred in the completed comparison.
- Full YAML validation and SNOW, INTERIOR, TEMPERAT and DESERT sprite checks
  passed. The unchanged systems lab passed capture, surviving scout, income,
  harvesting/refinery delivery and paid factory production/exit.

Machine-readable provenance, tool/engine hashes, replay hash, exact density
checks and evidence hashes are in [checks.json](checks.json). The complete
compared timeline is [matched-timeline.txt](matched-timeline.txt). The final
preexisting-file audit is [preservation.json](preservation.json).

## Fixture distinctions and retained failures

The display fixture alone disables initial density recalculation so its rows
can show exact densities 0–12. Display haulers omit harvesting/docking traits
to stay parked. The functional fixture uses the actual resource, hauler and
processor rules, including neighbor-based initial density recalculation. No
resource-growth actors are present. Fog/victory/start-position changes are
private lab setup only. Static capture states last at least five seconds
after markers; functional captures observe continuous real harvesting.

Three harness/collection issues are retained and are not gameplay failures:

1. Initial Xvfb startup was denied by the sandbox's socket restrictions. The
   separately tagged run with expanded execution permission started normally.
2. The initial harvesting run passed, but terminating its process left an
   unfinished replay footer. The first replay attempt stayed at startup and
   timed out. The runner now closes the SDL window normally and checks replay
   metadata. Both baseline and candidate were rerun successfully; no recording
   was repaired or overwritten.
3. Initial evidence collection assumed trace availability by tick 2. Both
   complete traces begin at tick 3 after actor insertion/discovery. The collector
   now requires exactly every tick from 3 through 2500. Lua, gameplay and raw
   evidence were not changed.

Private raw runs under `mods/pvphit/.work/`:

- `slag-baseline-clean-20261029/`: final original-art run, finalized replay and
  original fixture. Fixture UID: `ddc728c8f8163676153b4654bf2ba1b9825947a9`.
- `slag-candidate-clean-replay-20261029/`: final candidate replay and recording.
- `slag-display-final-20261029/`: final native candidate display capture.
- `slag-display-baseline-20261029/`: original-art display captures.
- `slag-regression-20261029-systems-lab*`: unchanged systems regression.
- `slag-integration-20261029/`: preservation baseline, isolated reproduction,
  resolved rules, utility logs and initial collector-failure explanation.
- `slag-baseline-20261029/`, `slag-baseline-sockets-20261029/`, and
  `slag-candidate-replay-20261029/`: original startup failure, initial successful
  harvesting run with unfinished replay, and failed replay launch. Initial
  candidate display and short shutdown-check runs are also retained.

## Reproduction and limits

Use the [focused packer and runner instructions](../../../art/resources/slag-runtime/README.md).
The evidence collector takes explicit baseline, candidate, display,
baseline-display, integration and systems-log paths; it refuses an existing
output directory. Run it with `--help` for its arguments.

These are automated tests on one Linux machine using Xvfb, software rendering
and null audio. They establish the listed art/loading and local regression
results, not human matches, final listening, broad pathfinding/balance,
hardware/accessibility or authenticated end-to-end acceptance.

**Step 7 remains incomplete and the slice is not release-ready.** Its original
environment failure and proposed unapplied fixture correction are unchanged.
Next priorities remain a combined battlefield art review at native zoom, human
playtesting/final listening, then outstanding Step 7 acceptance. No roster
expansion, commit, publication, deployment or version change occurred.

## Addendum 2026-12-03 — path-only metadata correction

Before commit, the review manifest's `source` field was changed from an absolute local
path to `mods/pvphit/art/source/resources/slag-layout.json`, and `tools/slag_visuals.py`
now writes it that way. No artwork, frame, sheet, sequence or rule changed. The hash
chain was updated to match: review manifest `renderer_sha256` (`681c1370…`), runtime
manifest `review_manifest_sha256` (`b30c13ec…`) and `checks.json`
`runtime_manifest_sha256` (`30c739ee…`). `pack_slag.py --validate-only` passes.

## Addendum 2026-12-03 — tool hardening

`collect_slag_evidence.py` now also requires the `--baseline-display` run to have completed (the recorded `slag-display-baseline-20261029` run did) and validates every input before creating output. `check_slag.py` documents that `--kind display` makes no in-game assertions; its pixels are asserted by `verify_strip()`. The generated lab Lua is unchanged.

No artwork, frame, sheet, sequence, rule, map or recorded receipt/manifest changed. Hashes recorded here describe the tools as they were when the evidence was made; validators accept them only through the dated ledger. Revised tools ([ledger](../../../tools/tool-revisions.json)):

- `collect_slag_evidence.py`: `0bbc2b21…` → `18e72f93…`
- `check_slag.py`: `1391473e…` → `32f3c687…`
- `pack_slag.py`: `b832a1ab…` → `73786fcf…`
