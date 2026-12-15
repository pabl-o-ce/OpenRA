# Kiln Warden: Line Trooper look-dev (infantry redesign, Phase A)

> **Palette superseded (2026-12-03):** the owner asked for metal instead of white ceramic; the same
> shapes now use gunmetal + brass (`../warden-metal/`). Kept as the accepted shape evidence.

Created 2026-12-03 after the owner rejected the first block-model soldiers. Art direction:
[`docs/infantry-art-direction.md`](../../../docs/infantry-art-direction.md). Offline review art
only: not loaded by the mod; no sequences, rules or gameplay values. Owner decisions used:
Kiln Warden style, 80 × 80 frame at scale 0.5, full rebuild on a real armature.

## What changed from the rejected design

- **Real rig:** a Skin-modifier under-suit weighted to a named armature (body, hips, torso,
  head, hip/knee and shoulder/elbow L/R, weapon and back sockets). Armour is parented to bones,
  so Phase C animates bones instead of boxes.
- **Forged plate, not boxes:** curved shell plates with solidified thickness and bevelled
  creases (breastplate, tassets, knee cops, greave ridges, layered pauldrons with rivet rims),
  plus tapered iron thigh and shin guards.
- **Kiln Warden identifiers:** a tall crest fin in ownership enamel, a kiln-grille face mask with
  amber glow, a back kiln cell with a finned chimney stack and a short exhaust, an oxide
  heat-cloth tabard with an iron Directorate badge, and the badge in ownership enamel on the chest.
- **Oversized kiln carbine** held forward at the hip (finned shroud, drum, cyan induction cell).
- **Materials:** glazed ceramic with crackle and terracotta chips on worn edges, tempered iron
  with heat tint and bright worn edges, heat-cloth with a scorched hem, emissive amber and cyan.
- **Rendering:** warm key, cool fill and a strong rim light; rendered 4× (320 px, 64 samples)
  and downscaled to 80 px with Lanczos and a light sharpen. Vehicle pixel density.

## Review files (view at 100%)

- [Hero and turnaround](hero-turnaround.png): materials and shapes up close (red presentation).
- [Beside the current roster](native-roster-comparison.png): Scout, K-6, Cinder, HQ, the
  Warden, and the rejected trooper, all at native scale on ash.
- [8 directions](native-directions.png): native scale, and the 80 px frame at 1×.
- [Ownership](native-ownership.png): four colours on ash and concrete (offline HSV recolour,
  **not** the engine's `PlayerColorShift`).
- [80 px fit probes](fit-probes.png): rest, two strides and a lying pose (placeholders for
  the widest animation extents).
- `frames/`: the reviewed renders.

## Checks (`export-manifest.json`, `tools/review_infantry_warden.py`)

- Every 80 px frame keeps at least a 2 px margin, including the stride and lying probes.
- The ownership mask survives the downscale in every frame; all 8 directions are distinct.
- Standing height 55 px in the frame, about 27.5 px on screen (target about 28).
- Three samples re-rendered from the saved source matched exactly
  (`.work/infantry-warden-20261203/verify`).
- No git-tracked file under `mods/pvphit` changed (`preservation.json`).

## Known limits

All geometry is procedural (no hand sculpting), so surface detail is cleaner and simpler than
a hand-sculpted AAA miniature. Most fine detail (crackle, chips, rivets) is lost at 27 px.
At native size the readable features are the crest, pauldrons, chimney, carbine and value groups.

## Source and tools

- Source: `../../source/army-expansion-infantry/warden/trooper.blend`.
- Build/render: `tools/infantry_warden_visuals.py` (Blender CLI; `build`, then `render --output NEW_DIR`).
- Review: `tools/review_infantry_warden.py`. Drafts 1–4 are in `.work/infantry-warden-20261203/`.

## Owner decision requested

Accept the Kiln Warden look for the Line Trooper, or ask for changes (proportions, pauldron
size, crest, colours, weapon). After acceptance: Phase B (Coil Breacher and Foundry Engineer
in the same language), then Phase C (animation on the new rig).

## Owner acceptance (2026-12-03)

The owner accepted the Kiln Warden Line Trooper look ("go ahead") and asked to continue with
Phase B: the Coil Breacher and Foundry Engineer in the same language and on the same rig.
