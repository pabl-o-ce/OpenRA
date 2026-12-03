# Combined battlefield art review — 2026-10-29

**Recommendation: retain the current artwork for human playtesting.** The
combined native-zoom scenes have a consistent material language and readable
roles. No blocking alignment, clipping or scale defect was observed in the
captured views. Two presentation questions remain for humans: dense slag's
visual prominence and the subtle damaged states of the smaller structures.

This is a visual review of the existing roster, not approval of a new asset
revision or release. No art, rules, source models or existing map was changed.

## Evidence

- [Native overview](native-overview.png): west/east intact bases, captured north
  station with contested slag, and staged west-base damage. Crops retain the
  original gameplay pixel scale; labels occupy added margins.
- Full [west base](west-base-intact.png), [east base](east-base-intact.png),
  [damaged west base](west-base-damaged.png), and
  [restored west base](west-base-restored.png).
- [Four ownership colors on the central apron](central-four-colors.png),
  [movement frame](central-moving.png), and [recorded movement](central-movement.gif).
- North station: [neutral](north-station-neutral.png),
  [captured](north-station-captured.png), [damaged](north-station-damaged.png).
- South station: [neutral](south-station-neutral.png),
  [captured](south-station-captured.png).

## Findings and decisions

| Area | Observed at native zoom | Decision |
| --- | --- | --- |
| Building family | HQ's stepped command form, paired generator vessels, processor chimney/cyclone and factory entrance remain distinct. Pale ceramic upper surfaces and red/blue ownership panels separate them from concrete. | Retain the current silhouettes, lighting and scale. |
| Gatewatch | The compact twin-gun platform fits alongside the 2×2 generator and larger production buildings without overtaking them visually. Ownership panels remain visible. | Retain its current size and integration. |
| Vehicle family | Broad K-6, narrow scout, hopper hauler and mortar carrier remain distinguishable. Tanks/scouts stay readable while moving across the apron; deployed mortar samples provide a stationary reference. | Retain. The small scout is the most demanding identification sample for human review. |
| Ownership | Red, blue, yellow and purple panels remain distinguishable on the paved central apron. Cyan details remain separate, though blue ownership and cyan machinery share a nearby hue family. | Keep current masks. Test rapid identification in human matches, especially small scouts and yellow panels near warm slag. |
| Terrain and slag | Muted ash/concrete keep the roster visible. Refined slag reads clearly as a resource, but dense contested fields are the strongest repeated texture in the station views. | No palette change from this review. Ask humans whether resource contrast pulls attention away from scouts or station ownership during active play. |
| Stations | Neutral and captured ownership are distinguishable at their original locations. Mast/roof shape separates stations from low decorative skids; the surrounding apron remains visually open. | Retain. Confirm ownership recognition during a real approach, without pausing. |
| Damage | HQ roof loss, collapsed generator hardware, processor damage and darker factory structure are visible. Gatewatch and station differences occupy fewer pixels and are subtler at native zoom. | Watch during human playtesting. If players miss these states, review a focused silhouette/contrast adjustment separately. No automatic revision is proposed. |

No global darkening is needed. The review does not justify expanding the roster.
The densely tiled resource fields should be evaluated in motion and combat
before making another art pass based only on still screenshots.

## How the review was run

The private fixture copies Pressure Station Nine's `map.bin` byte-for-byte,
preserving ground, deposit positions and stored densities. The complete original
actor block is retained, including both stations and every environment prop.
Thirty review actors add both reference bases, Gatewatch, vehicles and four-color
central samples. Actual processors spawn their ordinary haulers, which harvest
the existing home fields during the tour.

Only the private fixture substitutes review player slots, disables starting-unit
spawning/fog/victory, and adds the review script. Actors use their live definitions.
The script moves the camera and selected vehicles, issues real scout capture
activities, seeds 30% health for the west structures/tank and north station,
and restores the west group. Mortar display actors start deployed. Static
capture states remain visible for at least six seconds after their markers.

All eleven captures completed. Both stations were captured by the intended
owners, both scouts survived, and the staged west damage was restored. These
checks establish that the intended review states were reached; they are not a
new economy, combat or balance acceptance suite. The exact private fixture
passed [YAML validation](yaml.log). The game closed normally and finalized its
replay metadata.

[checks.json](checks.json) records file/tool/sequence hashes, capture times and
preservation evidence. **All 4,503 preexisting non-work mod files remain
byte-identical**, including prior uncommitted art, the live manifest, original
maps and all Step 7 evidence. [tour.log](tour.log) retains the staging checks.
Raw recording, finalized replay and profile are under
`mods/pvphit/.work/battlefield-review-native-20261029/`; the preflight baseline
is under `.work/battlefield-review-preflight-20261029/`.

To repeat with a fresh tag and unused display:

```sh
python3 mods/pvphit/tools/review_battlefield.py --tag unique-review --display :145
```

**Addendum 2026-12-03:** before commit, the replay path on the first line of
`replay-metadata.txt` was made repo-relative (it was an absolute local path), and
`tools/review_battlefield.py` now writes it that way. `checks.json` `evidence` and
`tools` hashes were updated to match. `run_checks` is kept verbatim as the run's own
record, so its `review_battlefield.py` hash (`81df37b1…`) is the script that ran.
No capture, log or other evidence changed.

## Acceptance limits and next work

This was one Linux/Xvfb/software-rendering run at native zoom and UI scale 1,
with null audio. It covers staged bases, station ownership/damage and small
vehicle formations. It does not cover a human competitive match, large crowded
combat, simultaneous weapon effects, fog/selection/accessibility stress,
hardware frame pacing or final listening.

Next: execute the existing human playtest/listening protocol, recording the
two visual questions above, then finish the outstanding Step 7 gates. The
original environment failure and proposed unapplied correction are untouched.
**Step 7 remains incomplete; the slice is not release-ready.** No commit,
publication, deployment, version change or external contact occurred.

## Addendum 2026-12-03 — tool hardening

`collect_battlefield_review.py` validates every input before creating output and documents that `yaml.log` is hand-saved `--check-yaml` output placed in the run directory.

No artwork, frame, sheet, sequence, rule, map or recorded receipt/manifest changed. Hashes recorded here describe the tools as they were when the evidence was made; validators accept them only through the dated ledger. Revised tools ([ledger](../../../tools/tool-revisions.json)):

- `collect_battlefield_review.py`: `7ca0fda5…` → `ae383989…`
- `check_slag.py`: `1391473e…` → `32f3c687…`
