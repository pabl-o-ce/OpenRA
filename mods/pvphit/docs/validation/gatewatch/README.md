# Gatewatch local integration evidence

Recorded 2026-10-28 against base commit
`fed2c328ec6ac21e10ba65b6f27f223d5d7e0668`, with the local Gatewatch additions.
This is asset and local gameplay validation, not release acceptance.

The later [repair and manual power control run](controls/README.md) also passed.
It adds real UI repair/cancellation/resumption and manual power-off/on evidence
without replacing the original run below.

## Presentation

- [Construction at native size](construction.gif)
- [Intact firing at native size](intact-firing.gif)
- [Damaged firing at native size](damaged-firing.gif)
- [32 intact directions in four player colors](intact-directions.png)
- [32 damaged directions in four player colors](damaged-directions.png)
- [Low power](low-power.png), [restored health](repaired.png), and
  [destruction](destruction.png)

The GIFs are unscaled crops from the recorded game. The approved design source
is preserved; animation uses a separate editable Blender source. All 333 source
frames passed packing checks. Reloading that saved source and rendering 53
representative frames reproduced identical decoded RGBA pixels; see the
[reproduction record](../../../art/emplacements/gatewatch-runtime/reproduction-check.json).
The final packed construction frame exactly matches the composite idle layers.

## Observed checks

The successful private run was `.work/gatewatch-damage-records`. Its
[event log](gatewatch-checks.log) and [hashes and capture timings](checks.json)
are retained here. The runner exercised real paid production and sidebar placement:

- Correct placement anchor, 800-credit debit, and 30-power consumption.
- No firing during construction.
- Paired ballistic fire, with 1,800 damage per light-target hit and 360 per
  heavy-target hit.
- No firing at the out-of-range target or the airborne-category target.
- Low-power shutdown and restored-power firing.
- Damaged-state firing and full-health restoration.
- Reverse-construction sale, 400-credit full-health refund, and released power.
- Destruction and successful completion of the complete fixture.

The [YAML check](yaml.log) and [missing-sprite check](sprites.log) returned zero.
The unchanged systems laboratory also completed capture/income, harvesting and
delivery, and paid production/factory-exit checks; see [systems log](systems-checks.log).
Resolved definitions for `FCInduction`, `FCScoutGun`, and `FCMortar` were compared
with the pre-integration baseline and remained byte-identical.

## Retained fixture failures

Earlier unsuccessful attempts remain recorded, rather than being counted as passes:

- [local](failed-local.log): the fixture waited for a unit-production callback
  after placing a building. It now polls the actual actor, placement, and cash debit.
- [placement](failed-placement.log): an attack order preceded frame-end insertion
  of a newly created target. The fixture now delays the order one tick.
- [target-order](failed-target-order.log): old target callbacks wrote into a shared
  hit list after switching targets. Each target now owns its own hit list.

These corrections changed the private test fixture, not the sentry's runtime
weapon values. Raw logs and recordings remain under the corresponding `.work/`
directories. The original Step 7 environment test and its unapplied correction
were not modified.

## Limits and reproduction

The run used Linux Xvfb, software rendering, and null audio. It does not establish
final listening, hardware/accessibility acceptance, multiplayer/replay determinism,
or human balance acceptance. This original run restored health through Lua;
the later control run verifies paid repair through real UI input. Air exclusion
used a private `AirborneActor` category target.
The initial 800-credit/30-power anti-light role remains provisional for playtesting.
Step 7 remains incomplete and the slice is not release-ready.

See the [runtime source and reproduction instructions](../../../art/emplacements/gatewatch-runtime/README.md).
The [preservation record](preservation.json) checks preexisting files against the
baseline captured before this integration batch.

## Addendum 2026-12-03 — tool hardening

See the [runtime addendum](../../../art/emplacements/gatewatch-runtime/README.md). `collect_gatewatch_evidence.py` (not hash-recorded) now validates all inputs, including the systems and control checks, before creating output.

No artwork, frame, sheet, sequence, rule, map or recorded receipt/manifest changed. Hashes recorded here describe the tools as they were when the evidence was made; validators accept them only through the dated ledger. Revised tools ([ledger](../../../tools/tool-revisions.json)):

- `emplacement_animation.py`: `4b2809fb…` → `b8a9a93c…`
- `emplacement_visuals.py`: `601a5e45…` → `43519f9b…`
- `pack_emplacement.py`: `e2cf3b63…` → `39e3240c…`
