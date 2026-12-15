# Infantry art direction: Kiln Wardens

Owner decision 2026-12-03. The Kiln Directorate's foot soldiers are **Kiln Wardens**: heavy,
heroic foundry infantry in forged gunmetal plate with brass trim (palette changed from
white ceramic to metal by the owner, 2026-12-03). The target is the weight, density and
finish of AAA tabletop-to-PC war games, expressed only through this faction's own material
language. It replaces the rejected block-model soldiers (kept as evidence in
`art/army-expansion-infantry/design/` and `art/army-expansion-infantry-animation/trooper/`).

## Originality rule

Inspiration is limited to genre qualities: heft, layered plate, ornament density, grim
industrial mood. No borrowed marks: no aquila or double-headed birds, skulls, purity seals,
gothic script, Space Marine helmet "beaks" or backpack shapes, chapter-style iconography.

The Wardens' own identifiers:

- **Kiln grille faceplate**: horizontal furnace bars across the face, amber glow behind them.
- **Crest**: a fired-ceramic ridge running front to back over the helmet (rank reads by height).
- **Chimney stack**: a short flue on the back with a flared cap, cooling fins and ember glow.
- **Forged gunmetal** plate with brushed finish, faint blue/straw heat tint and bright worn edges;
  **blackened steel** secondary plates; **worn brass** trims (rims, rivets, crest base, badges,
  grille frame, fittings).
- **Heat-cloth tabard** in oxide red with a scorched hem, carrying the **Directorate badge**
  (three upright bars and a crossbeam, as on the vehicles and buildings).

## Shape and proportion

- Heroic, chunky: head and helmet about 1.15× natural, shoulders about 1.4× wide, short
  thick limbs, heavy stepped boots, planted stance.
- Weapons exaggerated 1.3–1.5× (RTS convention) so the role reads at native size.
- One silhouette anchor per unit, visible in all 8 directions:
  Line Trooper = crest + chimney + long carbine; Coil Breacher = huge shoulder launcher;
  Foundry Engineer = chimney-crane tool rig.
- Read order at native size: silhouette, then value groups, then accent colour, then detail.

## Value groups and colour

1. Gunmetal plate (largest area, mid value), brightened enough to separate from the ash ground.
2. Blackened steel and dark iron (secondary plates, joints, under-suit, weapon bodies).
2b. Worn brass trims: small bright highlights that outline the forms at native size.
3. Saturated accents, small and deliberate: ownership enamel (green mask, recoloured per
   player; must stay inside the HSV window hue 0.27–0.42 used by the review helper), oxide
   tabard, amber furnace glow, cyan induction glow. Glows never touch the ownership mask.

## Rendering contract

- Frame 80 × 80 RGBA, scale 0.5, 8 facings; vehicle pixel density (26.12 px per Blender unit
  at final size, ortho 3.0625 for 80 px); same camera direction as every pvphit family.
- Render 4× (320 px) with 64 samples, then downscale to 80 px with a filtered resize and a
  light sharpen; keep a 2 px transparent margin on every frame.
- Sprite studio: warm key, cool fill, strong rim/back light for silhouette separation.
- Deaths stay non-gory: plates fall away, charring, sparks, collapse.

## Tools

- `tools/infantry_warden_visuals.py`: builds the editable Warden sources (rig, shader library,
  mesh kit) and renders still review frames.
- `tools/review_infantry_warden.py`: validates frames and composes the review boards in
  `art/army-expansion-infantry/warden-design/`.
- `tools/infantry_warden_animation.py` and `tools/review_infantry_warden_animation.py`: Phase C
  animation of the metal Wardens (`art/army-expansion-infantry-animation/warden/`).
- `tools/infantry_warden_metal.py` and `tools/review_infantry_warden_metal.py`: the gunmetal + brass
  palette over the accepted shapes (`art/army-expansion-infantry/warden-metal/`).
- `tools/infantry_warden_roster.py` and `tools/review_infantry_warden_roster.py`: the Coil Breacher
  and Foundry Engineer on the same kit (boards in `art/army-expansion-infantry/warden-roster/`).
