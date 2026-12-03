# Pressure Meter integration evidence

The approved station artwork is integrated through a sequence override. The
successful final private run was `.work/station-capture-hold-20261028` on
2026-10-28, based on commit `fed2c328ec6ac21e10ba65b6f27f223d5d7e0668` with
the existing local Gatewatch work retained.

## In-game review

- [Capture, recapture, damage and restoration at native size](native-state-review.png)
- [Neutral and four player colors, intact and damaged](ownership-intact-damaged.png)
- [Recorded capture transfer](capture-transfer.gif)
- [Recorded damaged operation](damaged-operation.gif)
- [Destruction](destruction.png)

The contact sheet and GIFs are unscaled crops from the game. Full screenshots
are retained beside them. The ownership panels recolor independently of the
amber lamps; damaged states expose the right-side hardware and bend the mast.
The full intact and damaged 256x256 source frames, saved Blender source, and
approved review boards remain unchanged.

## Checks performed

The [station event log](station-checks.log) records:

- Neutral stations did not pay the player before capture.
- A newly created functional station retained 150,000 max health and paid
  exactly 25 credits per payment, after its initial delay.
- The engine's existing steady payment cadence remained 126 simulation ticks
  with the configured Interval 125. The first payment was observed 127 ticks
  after the creation request, including insertion and polling order.
- The Relay Scout captured a neutral station, survived, and received station
  income through its owner.
- An opposing scout recaptured it; both scouts survived. Income went to the new
  owner and stopped paying the former owner.
- The same original scout then captured the second station, which paid its owner.
- Damage and restored-health artwork were observed in-game.
- Both stations could be destroyed, and their income stopped.

Display clones remove `CashTrickler` solely to keep the color-review row out of
the income measurements. All functional test stations and scouts use the live
runtime rules. Damage/restoration is seeded through Lua; scout capture uses
the actual capture activity, including approach and the configured delay.

[YAML validation](yaml.log) and [sprite validation](sprites.log) returned zero;
the latter covered SNOW, INTERIOR, TEMPERAT and DESERT. The unchanged systems
laboratory also passed capture/income, harvesting/delivery, and paid production/
factory exit; see [systems log](systems-checks.log).

Resolved `FC.FACILITY` and `FC.SCOUT` definitions are byte-identical before and
after integration. Both versions are retained here. The packer checked all eight
decoded sheet cells against the approved source pixels, embedded PNG metadata,
RGBA dimensions/margins, distinct operating poses, and damage differences.
See [hashes and timings](checks.json), [preservation](preservation.json), and the
[runtime export manifest](../../../art/stations/pressure-meter-runtime/export-manifest.json).

## Capture-timing correction

The first run, `.work/station-integration-20261028`, passed gameplay checks but
changed health immediately after the damage capture marker and killed the actors
immediately after the restoration marker. The external screenshot process saw
the following states instead. Those two screenshots are not accepted damage/
restoration evidence. Raw logs, video, screenshots, and the initial evidence
collection remain under that run, including `evidence-initial/`.

The fixture now holds each state for two seconds after its capture marker.
The full station lab was rerun, and the corrected images above were inspected.
No runtime rules, assertions, artwork, or economic values changed for this fix.
This is separate from the original Step 7 congestion fixture, which remains
unmodified with its proposed correction still unapplied.

## Limits and reproduction

This is automated Linux Xvfb/software-rendering evidence with null audio. It is
not human balance, final listening, hardware/accessibility acceptance, or
multiplayer/replay validation. The private laboratory layout is not a battlefield
regeneration. No new actor role or mechanic was added. Step 7 remains incomplete
and the slice is not release-ready.

Use the [runtime workflow](../../../art/stations/pressure-meter-runtime/README.md)
to reproduce the pack and private lab. `fixture/` retains the exact test map and
Lua script; the Python/Lua files beside this document are provenance snapshots.
Run the working tools from `mods/pvphit/tools/`, using new tags and unused displays.
