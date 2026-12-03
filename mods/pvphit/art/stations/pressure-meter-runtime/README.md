# Pressure Meter — runtime station artwork

The approved Pressure Meter artwork now supplies the existing `FC.FACILITY`
income stations. It uses two four-frame operating loops: intact `idle` and
`damaged-idle`, each at 80 ms per frame. The legacy explicitly named `damaged`
sequence points at damaged frame zero, and the icon uses the new intact model.
Frames remain 256x256 RGBA at scale 0.5 and offset `(0,-14)`.

The saved source and approved review frames under
[`../pressure-meter/`](../pressure-meter/README.md) are preserved unchanged.
No Blender rebuild is needed to repack them. The new sequence override is loaded
after the previous station sequences. `FC.FACILITY` remains preplaced and
capturable; it has no `WithMakeAnimation` trait. Its unused legacy make sequence
is retained without introducing construction or production behavior.

## Reproduction

```sh
XDG_CONFIG_HOME="$PWD/mods/pvphit/.work/config" python3 mods/pvphit/tools/pack_station.py
ENGINE_DIR="$PWD" XDG_CONFIG_HOME="$PWD/mods/pvphit/.work/config" mods/pvphit/.work/dotnet/dotnet bin/OpenRA.Utility.dll pvphit --check-yaml
ENGINE_DIR="$PWD" XDG_CONFIG_HOME="$PWD/mods/pvphit/.work/config" mods/pvphit/.work/dotnet/dotnet bin/OpenRA.Utility.dll pvphit --check-missing-sprites
python3 mods/pvphit/tools/check_station.py --tag NEW_TAG --display :138
```

Use a new tag and unused display. `pack_station.py --validate-only` checks source
and dependency hashes, approved frame hashes, RGBA dimensions/margins, operating
motion, and damage differences. Packing appends complete canvases without
compositing, imports engine PNG metadata through the existing utility, and checks
every decoded sheet cell against its approved source before installing it.
Sidecars and [manifest](export-manifest.json) retain the export contract and hashes.

The private lab shows intact and damaged stations in neutral plus four ownership
colors, then exercises initial income, neutral capture, opposing recapture,
surviving scouts, income transfer, capture of the second station, damage/restoration,
and destruction. Only display clones remove income; functional test stations and
scouts use unchanged runtime definitions. No gameplay map is regenerated.

The existing `CashTrickler` configuration remains Amount 25, InitialDelay 125,
Interval 125. This engine pre-decrements the counter and pays when it becomes
negative, producing a 126-tick steady cadence. The lab checks that existing
behavior; no timing correction or economic rebalance is applied.

See [in-game evidence and limits](../../../docs/validation/station/README.md).
The laboratory uses isolated settings/content links and an unadvertised game.
It does not alter the normal profile, account keys, map layout, collision,
footprints, capture rules, vision, combat statistics, or other assets. Step 7
remains incomplete, including its retained environment-test failure.
