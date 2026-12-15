# Kiln Wardens in gunmetal + brass (metal revision of all three)

Created 2026-12-03. Before animation started, the owner asked for "more metal colors over white
colors, like Warhammer metal suits" and chose **gunmetal + brass**. The shapes, rig, camera, 80 × 80
frame and unit designs are the accepted ones (Line Trooper: [`../warden-design/`](../warden-design/README.md);
Breacher and Engineer: [`../warden-roster/`](../warden-roster/README.md)). Only the materials changed.
Offline review art only: no sequences, rules or gameplay values.

## Palette

| Role | Before (ceramic) | Now (metal) |
|---|---|---|
| Main plates (breastplate, helmet, tassets, lames, greave ridges, housings) | cream glazed ceramic | **gunmetal**: worn forged steel, brushed roughness, faint heat tint, bright worn edges |
| Secondary plates (knee cops, boots, backplate, fins) | dark ceramic | **blackened steel** |
| Joints, gun bodies, flues, cells | tempered iron | darker iron, so the plates separate from it |
| Trims (pauldron rims and rivets, crest base, iron badges, grille frame, buckle, collars, coil rings, muzzles, flue caps, crane fittings, carbine fins) | iron or ceramic | **worn brass** |
| Team colour, heat-cloth tabard, amber and cyan glows | — | unchanged |

The studio gets a soft gradient world (metal needs something to reflect) and a little more key and
rim light. The first draft used darker steel and read as black plastic, sinking into the ash ground;
the gunmetal was brightened one step (draft 2), per the readability rule in the plan.

## Review files (view at 100%)

- [Ceramic vs metal](ceramic-vs-metal.png): the accepted look above the metal look (hero), then native.
- Hero and turnaround: [Trooper](trooper-hero-turnaround.png), [Breacher](breacher-hero-turnaround.png),
  [Engineer](engineer-hero-turnaround.png); [line-up](roster-lineup.png).
- [Beside the current roster](native-roster-comparison.png), [8 directions](native-directions.png),
  [ownership](native-ownership.png) (offline HSV recolour, **not** the engine's `PlayerColorShift`),
  [silhouettes](native-silhouettes.png), [fit probes](fit-probes.png). Reviewed renders are in `frames/`.

## Checks (`export-manifest.json`, `tools/review_infantry_warden_metal.py`)

- Every 80 px frame keeps the 2 px margin, and the ownership mask is present in every frame.
- **All 33 sprites have alpha identical to the accepted ceramic frames.** The silhouettes are
  unchanged; only the colour changed.
- Directions are distinct per unit, and the units are distinct from each other.
- Nine samples re-rendered from the saved sources matched exactly
  (`.work/infantry-warden-metal-20261203/verify`).
- No git-tracked file under `mods/pvphit` changed (`preservation.json`).

Readability note: at native size the metal Wardens are darker than the ceramic ones. They read
clearly on concrete. On dark ash the legs (blackened steel) merge a little with the ground, and the
team-colour pauldrons, crest and brass highlights carry the read. If wanted, a lighter gunmetal or
brighter boots are a one-line change.

## Source and tools

- Sources: `../../source/army-expansion-infantry/warden-metal/{trooper,breacher,engineer}.blend`
  (the ceramic sources in `warden/` stay as evidence).
- Build/render: `tools/infantry_warden_metal.py`. It imports the accepted Phase A/B tools unchanged
  and only swaps the palette, adds brass trims and adjusts the studio.
- Review: `tools/review_infantry_warden_metal.py`. Drafts are in `.work/infantry-warden-metal-20261203/`.

## Owner decision requested

Accept the gunmetal + brass Wardens, or ask for changes (lighter or darker steel, more or less
brass, boot or leg colour). After acceptance: Phase C, animating all three, starting from these
metal sources.

## Owner acceptance (2026-12-03)

The owner accepted the gunmetal + brass Wardens ("go ahead with phase C animation"). Phase C
animates these metal sources.
