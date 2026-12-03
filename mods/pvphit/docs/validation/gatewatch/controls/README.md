# Gatewatch repair and manual power controls

The extended private lab passed on 2026-10-28. Run:
`.work/gatewatch-controls-20261028`. Gameplay rules, artwork, editable sources,
and the earlier validation captures were unchanged.

## Observed results

- UI repair restored health incrementally and deducted credits.
- Cancelling repair stopped both healing and charges; resuming completed repair.
- Restoring 31,500 HP cost exactly 90 credits with the inherited repair rules.
  Charges stopped at full health.
- Manual power-off released 30 power while the grid remained normal, displayed
  the offline indicator, and prevented firing.
- Manual power-on restored the 30-power load and ballistic fire.
- The full surrounding Gatewatch suite also passed: paid placement, construction
  gating, light/heavy hit values, range and air-category exclusion, generator-loss
  shutdown/recovery, damaged firing, sale/refund, and destruction.

Review [active repair](repair-active.gif), [cancelled repair](repair-paused.png),
[completed repair](repair-complete.png), [manual power-off](manual-power-off.gif),
and [restored firing](manual-power-on.gif). GIFs use unscaled native game pixels.
The repair wrench and power-off indicator were inspected in the in-game captures.
See [event log](gatewatch-checks.log), [run hashes](checks.json), and
[preservation check](preservation.json).

Damage was seeded through Lua. Repair and manual power orders used the normal
`C` and `X` UI modes followed by world clicks, sent only to the owned Xvfb display.
No direct health assignment was used to complete the repair in this run. Runtime
repair costs, rates, power, and weapon values were not overridden.

## Reproduction and limits

From the repository root:

```sh
python3 mods/pvphit/tools/check_gatewatch.py --controls --tag NEW_TAG --display :136 --seconds 240
python3 mods/pvphit/tools/collect_gatewatch_evidence.py mods/pvphit/.work/gatewatch-NEW_TAG --output NEW_EVIDENCE_DIRECTORY
```

Choose an unused display, run tag, and evidence directory. The collector refuses
an existing destination. The exact generated map is retained in `fixture/`;
`check_gatewatch.py` and `gatewatch_lab.lua` beside this document are provenance
snapshots, not entry points to run from this directory. The earlier YAML/sprite
and systems logs are copied for context; those checks were not rerun because
runtime definitions and assets are unchanged.

This was one automated Linux Xvfb/software-rendering run with null audio. It does
not establish human balance, final listening, hardware/accessibility acceptance,
or multiplayer/replay determinism. Air exclusion still uses a private airborne
target category. Step 7 remains incomplete; its failed environment evidence and
unapplied fixture patch are preserved. No release or deployment action was taken.
