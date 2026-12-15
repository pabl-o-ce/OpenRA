# Kiln Wardens: Coil Breacher and Foundry Engineer (infantry redesign, Phase B)

> **Palette superseded (2026-12-03):** the owner asked for metal instead of white ceramic; the same
> shapes now use gunmetal + brass (`../warden-metal/`). Kept as the accepted shape evidence.

Created 2026-12-03 after the owner accepted the Kiln Warden Line Trooper
([`../warden-design/`](../warden-design/README.md)). Same art direction
([`docs/infantry-art-direction.md`](../../../docs/infantry-art-direction.md)), same rig, armour kit,
materials, studio and 80 × 80 frame. Offline review art only: no sequences, rules or gameplay values.

## The two new Wardens

- **Coil Breacher** (anti-armour and anti-air): a heavy induction lance-launcher braced on the
  right shoulder, with five cyan coil bands between iron rings, a finned heat sink at the rear, a
  flared muzzle, a sight with a cyan lens, and a ceramic housing with a team-colour stripe and flanks.
  It has an extra-heavy left pauldron, and a big back cell pack with two cyan induction cells, a
  chimney stack and a feed cable to the launcher.
- **Foundry Engineer** (capture and repair): lighter plate (small pauldrons), a heat-cloth work
  hood under the crested helmet, a kiln-torch in the right hand with a fuel hose, and a heavy
  wrench in the left. On the back is a chimney-crane tool rig: a crane mast with a jib swung over
  the right shoulder, a hanging crucible lamp with an amber glow, and a team-colour counterweight.

## Review files (view at 100%)

- [Roster line-up](roster-lineup.png): the three Wardens side by side.
- [Breacher](breacher-hero-turnaround.png) and [Engineer](engineer-hero-turnaround.png): hero and
  turnaround sheets.
- [Silhouette check](native-silhouettes.png): alpha only, all 8 directions. Every unit is told
  apart by shape alone. The Breacher is closest to the Trooper in the front view, where the launcher
  shows as a stub above the shoulder.
- [Beside the current roster](native-roster-comparison.png): Scout, K-6, Cinder, HQ, and the three Wardens.
- [8 directions](native-directions.png), [ownership](native-ownership.png) (offline HSV recolour,
  **not** the engine's `PlayerColorShift`), and [80 px fit probes](fit-probes.png).
- `frames/`: the reviewed renders.

## Checks (`export-manifest.json`, `tools/review_infantry_warden_roster.py`)

- Every 80 px frame of all three units keeps at least a 2 px margin, including the stride and
  lying probes.
- The ownership mask survives in every frame. Directions are distinct per unit, and the three units
  never render identically.
- The Line Trooper frames are byte-identical (RGBA) to the accepted Phase A frames (11 of 11).
- Standing heights in the frame: Trooper 55 px, Breacher 56 px, Engineer 63 px (the crane adds
  height). On screen that is about 27.5–31.5 px.
- Nine samples re-rendered from the saved sources matched exactly
  (`.work/infantry-warden-roster-20261203/verify2`).
- No git-tracked file under `mods/pvphit` changed (`preservation.json`).

Probe note: the Breacher's lying probe falls on its left side. On the right side the shoulder
launcher would sit under the body, below the ground. Its real death animations (Phase C) will
drop or tip the launcher.

## Source and tools

- Sources: `../../source/army-expansion-infantry/warden/{breacher,engineer}.blend`, next to the
  accepted `trooper.blend`.
- Build/render: `tools/infantry_warden_roster.py`. It imports the accepted Phase A tool unchanged
  and renders all three Wardens with it.
- Review: `tools/review_infantry_warden_roster.py`. The first draft and the clipped first render
  are in `.work/infantry-warden-roster-20261203/`.

## Owner decision requested

Accept the Breacher and Engineer looks, or ask for changes (launcher size, crane, tools,
colours). After acceptance: Phase C, animating all three on the new rig (same clip list as
before: stand, run, shoot, two idles, three deaths and crushed; the Engineer has no `shoot`).
