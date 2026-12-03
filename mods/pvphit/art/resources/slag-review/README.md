# Harvestable slag — density artwork review

This is an offline refinement proposal for the existing harvestable slag. The
live game still uses `art/effects/slag.png`; no rule, sequence, map, deposit,
resource value, or harvesting behavior is changed by this batch.

Review the [twelve density states](density-review.png),
[native fields on ash and concrete](native-fields.png), and
[native hauler/tank readability](native-unit-readability.png). The first board
includes both nearest-neighbor enlargement and native 24-pixel samples. Field
and unit boards are explicitly offline composites, not in-game evidence.

## Direction and contract

The original warm mineral treatment gains fractured upper faces, darker
iron-rich sides, short cleavage lines, and restrained warm highlights. There is
no glow, cyan effect, or green ownership mask. The original clast centers, sizes,
addition order, and per-frame alpha coverage are preserved. This makes the
proposal directly comparable to the current fields without implying additional
resource or a larger occupied tile.

There are twelve distinct 24x24 RGBA frames, at scale 1 and offset `(0,0)`.
These are density states, not an animation. Coverage is cumulative and matches
the original frame by frame: 58, 115, 164, 184, 220, 255, 257, 270, 300, 320,
342, and 348 opaque pixels. The engine's existing resource renderer selects a
frame from density; this proposal does not change that mapping or the configured
maximum density of 12. Zero density continues to render no resource sprite.

The stronger local highlights improve separation from ash in the offline
comparison. They also make dense fields busier. The native unit board includes
the current red Slag Hauler and blue K-6 sprites to support review of that tradeoff.
The repeated clast arrangement remains the existing layout; no extra random
variants or resource renderer changes are introduced.

## Editable source and reproduction

The editable source is
[`art/source/resources/slag-layout.json`](../../source/resources/slag-layout.json).
It records the preserved seed-41 layout from `tools/pack_assets.py` as explicit
clast data, plus the editable material palette and original sheet hash. The
existing source was procedural pixel art; this family does not use a Blender
camera or the vehicle/building scale contract. The broad legacy packer is never
executed by the new tool.

```sh
python3 mods/pvphit/tools/slag_visuals.py
python3 mods/pvphit/tools/slag_visuals.py --frames-only --output /tmp/slag-reproduction
```

`slag_visuals.py` reads the source, validates the family contract, and renders
deterministic per-clast facets. It verifies twelve distinct frames, cumulative
coverage, and exact alpha equality with the current resource sheet. It retains
individual frames, a horizontal sheet with embedded PNG metadata, a sidecar,
review boards, and an [export manifest](export-manifest.json). It refuses the
active original asset directory as an output destination.

Palette edits stay in the JSON. Changing layout or density coverage requires an
explicit scope decision and corresponding validation changes; the current
preservation guard deliberately rejects that. The legacy source and original
sprite sheet remain untouched.

All twelve frames and the complete sheet reproduced byte-for-byte in a separate
output directory. See [validation](validation.json) and
[preexisting-file preservation](preservation.json).

## Integration remains separate

These files are not referenced by the live mod. After design review, integration
should use a focused sequence override and verify resource density/depletion,
actual harvesting/delivery, ownership-color separation, and unchanged deposits
and resolved resource rules. Offline previews do not establish in-game visual
acceptance, hardware/accessibility acceptance, balance, or release readiness.
The existing Step 7 failure evidence and unapplied correction remain unchanged.

## Addendum 2026-12-03 — tool hardening

`review_emplacement.py` (a recorded helper here) gained an isolated-verification guard; its board helpers are unchanged. `pack_slag.py` accepts the recorded helper/renderer hashes through the ledger.

No artwork, frame, sheet, sequence, rule, map or recorded receipt/manifest changed. Hashes recorded here describe the tools as they were when the evidence was made; validators accept them only through the dated ledger. Revised tools ([ledger](../../../tools/tool-revisions.json)):

- `review_emplacement.py`: `2480fa2a…` → `8a1a545a…`
- `pack_slag.py`: `b832a1ab…` → `73786fcf…`
