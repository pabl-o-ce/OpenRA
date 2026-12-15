# Infantry Phase 1: still design candidates

> **Superseded (2026-12-03):** the owner rejected this look; it is replaced by the Kiln Warden redesign
> (`docs/infantry-art-direction.md`, `art/army-expansion-infantry/warden-design/`). Kept as evidence only.

Created 2026-12-03 for `docs/army-expansion/soldiers.md`. Three original Kiln Directorate
soldiers on one shared skeleton, as **still** designs (no animation yet), so their looks and
silhouettes can be judged side by side. Owner decisions used: Line Trooper, Coil Breacher and
Foundry Engineer; 2.2 BU soldier in a 64 × 64 frame at scale 0.5 (Phase 0,
[`../size/`](../size/README.md)). Offline review art only: not loaded by the mod, no rules,
sequences or gameplay values.

| Candidate | Proposed role | What sets it apart | Ownership colour on |
|---|---|---|---|
| Line Trooper | Basic anti-infantry | Short carbine at the hip, rebreather mask, compact back cell | Shoulder plates |
| Coil Breacher | Anti-armor and anti-air | Long shoulder induction tube with cyan coil rings, large back cell with a cyan window, heavy pauldrons | Pauldrons, tube band |
| Foundry Engineer | Capture and repair | No weapon; tool rig on the back with a crane arm reaching out sideways and an amber beacon, dark work hood with a big amber lamp, large tool satchel | Shoulder guards, chest stripe, satchel flap |

## Boards (view at 100%)

- [Design review](design-review.png): enlarged presentation views (red stands in for the
  ownership colour).
- [Roster comparison](native-roster-comparison.png): beside the Relay Scout, K-6, Cinder and
  Headquarters at native scale, on ash and concrete, aligned on the ground anchor.
- [Silhouettes](native-silhouettes.png): flat shapes, eight directions — the distinctness check.
- [Ownership](native-ownership.png): four player colours (offline HSV mask recolour, **not**
  the engine's `PlayerColorShift`).
- [Eight directions](native-directions.png).
- [64 px fit probes](fit-probes.png): widest run stride (side and front) and a sideways
  collapse, inside the frame outline.

## Measurements (`export-manifest.json`)

Every frame keeps at least the 2 px margin inside 64 × 64. Smallest margins are 2 px: the
Breacher's tube tip at rest, and the Engineer's crane arm at rest and in the side stride.
Everything else is 3 px or more. Standing height on screen: Trooper 25.5 px, Engineer 27 px,
Breacher 27.5 px (the tube). Ground anchor at pixel (32, 51.94).

The fit probes are placeholder poses that test frame size, not the final animation. In the
collapse probe the Breacher's tube falls along the body; pointing at the camera it would leave
the frame, and the real death animation should keep that behaviour.

## Revision 2 (2026-12-03, owner request)

The first review found two Engineer weaknesses, both fixed:

- **Silhouette too close to the Trooper's.** The crane arm now reaches out sideways (nearly
  level; steeper clips the frame top) and the satchel is larger, so the Engineer has its own
  asymmetric outline in every direction.
- **Ownership colour too faint.** The shoulder guards now carry the colour too, and the chest
  stripe is wider.

The first Engineer source is kept as evidence in
`.work/infantry-design-20261203/superseded-r1/engineer.blend`; the Trooper and Breacher are
unchanged. These boards are from revision 2 (`.work/infantry-design-20261203/render-r2`).

## Source and tools

- Sources: `../../source/army-expansion-infantry/{trooper,breacher,engineer}.blend`, one owned
  scene each. Shared pivots: body, hips, hip/knee L/R, torso, head, shoulder/elbow L/R, plus
  `weapon` and `back` sockets (and the Breacher's `launcher`, the Engineer's `satchel` and
  `crane arm`). Each pivot stores its rest rotation and location for later animation.
- Render: `tools/infantry_visuals.py` (Blender CLI; imports `directorate_expansion_visuals.py`
  and `refine_visuals.py` unchanged). Frames are in `.work/infantry-design-20261203/render-r2`.
- Review: `tools/review_infantry_visuals.py`. Nine frames re-rendered from the saved sources
  matched exactly; no git-tracked file under `mods/pvphit` changed against the pre-run baseline.

## Owner decision requested

Accept each design, or ask for changes. Phase 2,
the Line Trooper animation (stand, idle1/idle2, run, shoot, 3 deaths + crushed, icon), is
planned after acceptance.
