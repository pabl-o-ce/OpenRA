# Gatewatch Twin Sentry — animation and gameplay integration

The approved Gatewatch model now has a separate editable animation source and
an additive playable actor. The original design source, review renders, and
existing roster/terrain assets remain preserved.

## Initial gameplay role

Gatewatch is a stationary, ground-only perimeter defense against scouts and
light vehicles. It costs **800 credits**, consumes **30 power**, occupies **2x2
cells**, and requires a Pressure Generator and Directorate HQ. It uses the
existing Building queue; no new production category or starting unit is added.

It has 45,000 health, Concrete armor, six-cell vision, and four-cell weapon range.
Each volley fires two simultaneous ballistic shots for 1,800 base damage each,
with a 30-tick reload. Damage multipliers are None/Light 100%, Wood 35%, Heavy
20%, Concrete 10%. At normal speed the reload is 1.2 seconds. Existing scout
projectile/impact/muzzle artwork and visibility-gated ballistic sounds are reused;
the existing 56-clip audio inventory is unchanged. No other weapon is retuned.

Low power, manual power-down, and construction prevent attacks. The turret uses
uniform facings and shot-driven recoil. The structure can be repaired and sold
through inherited building behavior, returns 400 credits when sold at full
health, and uses the existing building-collapse effect when destroyed.
It grants no buildable area and has no MustBeDestroyed trait, so a remaining
sentry does not postpone conquest after required base structures are lost.

The K-6 and mortar outrange it. These are provisional values for human playtesting;
this change does not establish competitive balance or repair the inherited AI's
missing Directorate build plan.

## Sources and export contract

- Approved model: `art/source/emplacements/gatewatch-sentry.blend`, unchanged.
- Animation copy: `art/source/emplacements/gatewatch-sentry-animated.blend`.
  Its 93 editable objects retain separate ground/turret anchors and material roles.
  `fc_stage`, `fc_part`, `fc_spin`, and `fc_recoil` define assembly, layering,
  cooling rotation, and barrel/receiver motion relative to the saved rest pose.
- 333 source renders: four intact/four damaged base operating frames; 32 intact
  and 32 damaged turret directions; four recoil frames per direction and damage
  state; five construction stages. Operating/recoil frames use 80 ms; construction
  uses 400 ms. Recoil starts and ends on the corresponding idle turret pixels.
- Full 256x256 RGBA canvases, sequence scale 0.5, offset `(0,-14)`, orthographic
  scale 9.8, -Y forward, +Z source rotations in 11.25-degree increments. Engine
  ordering is source directions 16–31 then 0–15. Turret/root offsets are baked
  consistently; the runtime turret offset remains zero.
- Construction is footing, armored base, bearing assembly, machinery, finished
  sentry. The packer composes the last make frame from the exact base idle frame
  zero and turret source facing zero. This avoids a shadow/alpha discontinuity
  when the engine switches to separate layers. Initial engine facing is 512.
- A small three-blade cooling rotor is added to the animation copy's front deck.
  It is cosmetic, not a power or resource mechanic. Damage retains the approved
  missing cheek, exposed mechanism, displaced fragment, and bent heat shield.

Packed sheets embed this fork's PNG metadata. Their sidecars, icon, manifest,
source hashes, individual frame hashes, renderer settings, and sampled source
reproduction evidence are retained here. Intermediate frames are retained locally
under ignored `frames/` and can be reproduced from the saved source.

## Reproduction

Inspect Blender MCP, unsaved scenes, rendering, and timer batches before starting.
Import `tools/emplacement_animation.py` into a fresh module and keep it in
`bpy.app.driver_namespace`. Use `load_source()` for the saved animation copy.
`prepare_source()` is first creation only: it loads the approved model and refuses
to overwrite an existing animation source. Never call the older geometry builders.

Run `start_render('samples')`, inspect the 53 representative frames, then run
`start_render('sprites')`. Use separate calls and wait for the relevant status
file to report `running: false`, no error, and `done == total`. The complete batch
has 333 frames. Loading/exporting does not save over source files; render completion
and failures restore transforms, materials, visibility, settings and active scene.

From the repository root:

```sh
XDG_CONFIG_HOME="$PWD/mods/pvphit/.work/config" \
  python3 mods/pvphit/tools/pack_emplacement.py
ENGINE_DIR="$PWD" XDG_CONFIG_HOME="$PWD/mods/pvphit/.work/config" \
  mods/pvphit/.work/dotnet/dotnet bin/OpenRA.Utility.dll pvphit --check-yaml
ENGINE_DIR="$PWD" XDG_CONFIG_HOME="$PWD/mods/pvphit/.work/config" \
  mods/pvphit/.work/dotnet/dotnet bin/OpenRA.Utility.dll pvphit --check-missing-sprites
python3 mods/pvphit/tools/check_gatewatch.py --tag unique-review --display :136
# Extended UI checks (allow time for normal-speed paid repairs):
python3 mods/pvphit/tools/check_gatewatch.py --controls --tag unique-controls --display :136 --seconds 240
```

Substitute valid isolated content/runtime paths and an unused display. The packer
supports `--validate-only`. It checks complete frame inventory, RGBA canvas and
alpha margins, actual operating/recoil motion, all 32 directions, recoil endpoints,
damage differences, source/script receipts, and embedded engine metadata before
installing sheets. The generated sequence file belongs only to this batch.

For source reproduction, import a fresh module, call `load_source()`, then
`start_render('verify', output='/absolute/isolated/directory')`. This rerenders
53 samples across base operation, construction, cardinal turret aims, damage and
recoil states. `reproduction-check.json` records the decoded-pixel comparisons
performed for this revision.

## Local laboratory and acceptance

`check_gatewatch.py` generates a private map under a fresh `.work/gatewatch-TAG/`
directory. It does not regenerate Pressure Station Nine or another laboratory.
The runner uses its own support/settings directory, installed-content link,
unadvertised game, Xvfb display, XTest input, recording, and captures. Normal user
settings/account files are untouched and no match identity is supplied.

The lab shows 32 intact and 32 damaged aims in four player colors, starts real paid
production, and places the ready building through sidebar input. It checks the
actual actor/anchor, cash debit, power drain, construction pause, light/heavy hit
values, range and airborne-target exclusion, low-power interruption/recovery,
damaged firing, full-health restoration, sale/refund, and destruction. Air exclusion
uses a private target with the AirborneActor category, not a new flying unit.
Display actors consume zero power; target health is increased only in this fixture.
The tested playable actor and weapon keep their runtime values.

With `--controls`, the lab activates repair through its normal UI hotkey and a
world click, checks incremental health and cash changes, cancels and resumes it,
then waits for full repair without assigning health. It also turns the sentry
off and on through UI input and checks power use and firing. These input tests
run only on the runner's isolated display. Damage is still seeded through Lua.

To retain a successful run, use `collect_gatewatch_evidence.py RUN --output NEW_DIR`.
The destination must not exist: previous evidence is never overwritten. The
collector retains native captures, selected recording excerpts, hashes, and the
exact generated fixture and harness snapshot for that run.

Read the [retained validation evidence](../../../docs/validation/gatewatch/README.md)
for observed outcomes and failures. Native
captures and recordings establish the tested local presentation behavior, not human
art approval, final listening, hardware accessibility, multiplayer determinism, or
balance. Step 7 remains NO-GO; its original environment failure and unapplied
congestion-fixture patch are unchanged. No release version, account/result contract,
packaging, publication, deployment, or sibling-repository work is included.

## Addendum 2026-12-03 — tool hardening

verify and samples renders now require an explicit output outside this directory. `pack_emplacement.py` decodes every packed cell (including `--validate-only` against the committed sheets) and compares it with its source frame: alpha exactly, RGB wherever alpha is non-zero. ImageMagick `montage` zeroes RGB beneath fully transparent pixels, which is invisible; all 333 committed cells pass. `frames/` is gitignored, so a clean clone cannot run the packer, even `--validate-only`; it now stops with an explicit message. The committed sheets stay authoritative.

No artwork, frame, sheet, sequence, rule, map or recorded receipt/manifest changed. Hashes recorded here describe the tools as they were when the evidence was made; validators accept them only through the dated ledger. Revised tools ([ledger](../../../tools/tool-revisions.json)):

- `emplacement_animation.py`: `4b2809fb…` → `b8a9a93c…`
- `emplacement_visuals.py`: `601a5e45…` → `43519f9b…`
- `pack_emplacement.py`: `e2cf3b63…` → `39e3240c…`
