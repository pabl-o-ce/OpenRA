# Environment congestion fixture correction — 2026-11-10

**Result: the corrected `foundry-environment-checks` laboratory completed twice
(`ENVIRONMENT YARD PASSED: candidate systems suite complete`).** This closes the
automated environment-lab failure only. Step 7 remains incomplete; human, hardware,
listening, accessibility and authenticated end-to-end acceptance are still open, and
nothing here is a release-readiness claim.

## What failed and why

The original failure (`stranded tank 31 at 30,59` / `groups-back` timeout) and its
diagnosis are preserved unchanged in [../step7/README.md](../step7/README.md),
[../step7/congestion-excerpt.log](../step7/congestion-excerpt.log) and
[../step7/congestion-manifest.json](../step7/congestion-manifest.json). Tank 31 reached
29,60 and was nudged by a friendly tank in the same tick (`Mobile.OnNotifyBlockingMove`
nudges idle actors), so the `Tick()` poll never saw "at goal and idle" in one frame.

## What changed

Only the laboratory Lua. No C#, rules, weapons, costs, balance or map geometry changed.

- [../step7/proposed-congestion-fixture.patch](../step7/proposed-congestion-fixture.patch)
  applied verbatim to `maps/foundry-environment-checks/checks.lua`.
- `tools/environment_checks.lua` (the source that `tools/build_environment_maps.py`
  copies into the map) byte-copied from the patched file; both are `c21e44f5…`.
- Each tank queues `CallFunc` after its final `Move`; the callback asserts the exact
  goal cell at Move completion. A queued activity also keeps the tank non-idle at
  arrival, so it can't be nudged off its goal before it is counted. A blocked or
  cancelled move still fails immediately. All 36 tanks, waypoints, destinations and
  the 100 s group timeout are unchanged.
- `map.yaml`, `map.bin` and `map.png` are byte-unchanged; no map was regenerated.
- Because map UIDs hash `*.lua`, the map UID changed `417bb951…` → `0952d317…`.
  The pre-fix map and script are kept in `.work/congestion-fix-20261110/before/`
  so the original replay remains playable against its original map.

Historical manifests that pin the old `checks.lua` (`52b970ff…`) describe earlier
runs and were deliberately left unchanged: `../environment/artifact-sha256.json`,
`../environment/map-reproduction.json`, `../slag/checks.json`. Running
`tools/check_environment.py` again will report the fixture change as unexpected
against `../environment/before-sha256.json`; that is expected and was not run.

Not changed: the `travel` phase uses the same at-goal-and-idle polling. It passed in
every run, so it was left alone.

## Commands

```sh
mods/pvphit/.work/dotnet/dotnet bin/OpenRA.Utility.dll pvphit --check-yaml   # exit 0
python3 mods/pvphit/tools/run_visual_checks.py --map foundry-environment-checks \
  --tag congestion-fix-20261110 --display :111 --seconds 1000
python3 mods/pvphit/tools/run_visual_checks.py --map foundry-environment-checks \
  --tag congestion-fix-20261110-r2 --display :111 --seconds 1000
```

(Run with `ENGINE_DIR="$PWD"` and `XDG_CONFIG_HOME="$PWD/mods/pvphit/.work/config"`
from the repository root, as in [../environment/README.md](../environment/README.md).)

## Results

| Run | PASSED lines | FAILED / stranded | outbound / return goal checks | suite complete |
|---|---|---|---|---|
| `congestion-fix-20261110` | 118 | 0 / 0 | 36 / 36 | yes |
| `congestion-fix-20261110-r2` | 118 | 0 / 0 | 36 / 36 | yes |

For the first time in this build, the run reached and passed the siege-damage,
flank-scout, station-capture, ten production exits and two-hauler delivery assertions.
Both runs pass the same assertions. The order of arrivals and hauler trips differs
between them (separate live sessions), so the logs are not tick-identical.

[run-excerpt.log](run-excerpt.log) holds the group, tank 31 and later-phase lines.
[manifest.json](manifest.json) records the script, map, log, video and replay hashes.
Raw logs, videos, captures and replays stay in ignored `.work/`. Replays and support
directories may contain handshake material; do not distribute them.

## Addendum 2026-12-03 — Lua cleanup and rerun

A review cleanup changed both copies of the script again (now `51a9cf18…`, still
byte-identical): the unused `local goal` and loop variable were removed from the group
loop, and the completion-callback comment moved next to the first `CallFunc` in
`startGroups()`. Behavior is unchanged. The map UID changed `0952d317…` → `570852aa…`
(`OpenRA.Utility pvphit --map-hash`; the same command reproduces `417bb951…` for the
pre-fix backup). `map.yaml`, `map.bin` and `map.png` are unchanged. The 2026-11-10 runs above
were made against `0952d317…` and remain the record of that state.

Same commands as above, with tags `lua-cleanup-20261203` and `lua-cleanup-20261203-r2`;
`--check-yaml` exited 0.

| Run | PASSED lines | FAILED / stranded | outbound / return goal checks | suite complete |
|---|---|---|---|---|
| `lua-cleanup-20261203` | 118 | 0 / 0 | 36 / 36 | yes |
| `lua-cleanup-20261203-r2` | 118 | 0 / 0 | 36 / 36 | yes |

Both runs have the same sorted set of PASSED lines as `congestion-fix-20261110`. Hashes are
in [manifest.json](manifest.json) under `cleanup_20261203`.
