---
name: mio3-uv-agent
description: Unwrap, straighten, sort, symmetrize, stack, pack and check UVs of Blender meshes from scripts, with the tools of the Mio3 UV add-on but without installing it or opening a window. Works on .blend, .fbx, .obj and .glb files and inside a live Blender session. Use it whenever UVs or texture layout come up - "UV 펴줘", "UV 정리해줘", "언랩", "심 넣어줘", "UV 배치", "텍셀 밀도", "UV 좌우 대칭", "UV 겹침 확인", "베이크 전에 UV 봐줘", "Mio3", "unwrap this mesh", "clean up the UVs", "mark seams", "pack islands", "check UV overlap", "make the UVs symmetrical", "texel density" - and before baking or texturing a mesh that has no UVs, poor UVs or unchecked UVs, even when the user does not say UV. Not for painting textures or for the bake itself.
license: GPL-3.0-or-later
compatibility: Blender 5.0 or later (tested on 5.3). No Python packages needed.
---

# Mio3 UV for agents

41 tools ported from the [Mio3 UV](https://github.com/mio3io/mio3_uv) add-on by Mio, plus seam drawing, level-seam relaxing, mirrored packing, measuring and preview pictures. Everything runs from one command:

```sh
python scripts/uv.py model.blend --islands --check --preview look.png      # look, change nothing
python scripts/uv.py model.blend --recipe steps.json --save out.blend --check --preview after.png
```

It finds Blender by itself (`BLENDER_BIN` overrides), starts it without the user's settings or add-ons, and never writes over the input unless `--in-place` is given. `--tools` lists the tools, `--describe sort` shows one tool's options. In a live session or a longer script, use the Python side: see [references/python.md](references/python.md).

## How to work

UV work goes wrong in ways numbers hide: a seam across a face, an island upside down, a layout that measures well but cannot be painted on. So make a picture, open it, and judge that first. The measurements confirm what you saw; they do not replace it.

1. **Look.** Run with `--objects`, then `--islands --check --preview`. The picture shows the UV sheet beside the model, with the same colour and number for each island in both, red lines for island borders, and overlaps in solid red. Learn what the model is, whether it is symmetric across X, and whether modifiers, several UV maps or shared meshes are involved. Ask what the texture is for only if it changes the plan (tiling material, baking, hand painting).
2. **Decide the cuts.** Skip this when good seams exist. Put seams where they will not be seen and where cloth would have them: inside of legs, under arms, back of the head, along hard edges. [references/seams.md](references/seams.md) lists cuts that work for torso, limbs, head, hands and hard surfaces, and how to draw them; read it before marking seams on a new model.
3. **Mark and unwrap.** `mark_seam`, then look at the red lines from every side (`--views front,back,left,bottom`), then `blender_unwrap`, then look again. Fix the seams now; everything later builds on them.
4. **Turn, then relax.** `orient_world` puts islands the way the model stands. Blender leaves them at any angle, and a tilted leg misses its own seam by hundreds of pixels. After that `relax_seam` evens out stretch, keeps both banks of a lengthwise cut exactly level, so stripes and cloth weave meet across the seam, and pushes small overlaps along the outline apart. Turning an island afterwards by anything but quarter turns undoes the levelling.
5. **Lay out.** `pack_mirror` for a symmetric model that will be painted or shared left and right (it keeps islands upright; `rotate: [0, 90, -90]` fills better at the cost of that), `pack` for anything else. `sort`, `unfoldify` or `body_preset` when the order of the islands should make sense to a person.
6. **Check and show.** `--check --preview` once more, look at every warning, and give the user the picture with two or three numbers that matter to them.

Work on a copy or save to a new name until the user has agreed. Other objects may share the mesh, and textures already painted for the old layout no longer fit after a change: say so before you replace anything.

## Steps

A recipe is a JSON list of steps, or `{"settings": {...}, "steps": [...]}`. Each step names a tool, what to select, and options:

```json
[
 {"tool": "mark_seam", "ring": [0.65, 0, 1.43], "axis": "X", "mirror": true, "note": "wrist"},
 {"tool": "mark_seam", "path": [[0.2, 0.01, 1.36], [0.63, 0, 1.37]], "mirror": true, "note": "under the arm"},
 {"tool": "blender_unwrap"},
 {"tool": "orient_world", "select": {"match": {"side": "+X", "z": [1.38, 1.45]}}, "axis": "X"},
 {"tool": "relax_seam"},
 {"tool": "pack_mirror", "groups": [{"match": {"x": [0.7, null], "faces": [100, 200]}}]}
]
```

- `ring` is a point on a limb plus the way the limb runs; the loop around it becomes a seam. `path` runs through points or vertex numbers along the edges. `around` puts a border around an area. Points are in world space: read them off `--islands`, or ask for the nearest vertices with `--near x,y,z`. `mirror` marks the other side too.
- `select` takes island numbers (`3`, `[3, 4]`), `"all"`, or rules that survive renumbering such as `{"match": {...}}`. Full list: [references/selection.md](references/selection.md). **Island numbers change whenever seams or the unwrap change**, so within one recipe prefer `match`, or split the work into two runs and read the table in between.
- What no tool covers can go in a Python file: `--script more.py` runs it after the steps with `uv`, `bpy` and `np` ready.
- A step that prints `NOTHING DONE` or a message did not do what you asked. Read it before going on.

Start from a tested recipe when one fits: [figure.json](recipes/figure.json) (character: seams to finished layout), [hard-surface.json](recipes/hard-surface.json), [tidy.json](recipes/tidy.json) (existing UVs, seams kept).

## Which tool

| Need | Tool | Good to know |
|---|---|---|
| Draw or remove seams | `mark_seam`, `clear_seam` | `sharp` marks by angle, `material` by material border |
| Cut what cannot lie flat | `open_tubes` | Finds pipes, rings and closed bodies between the seams and opens them on the side named by `hide` |
| First flattening | `blender_unwrap` | `unwrap` instead re-flattens a part in place, keeping its position, size and angle |
| Less stretch, level seams | `relax_seam` | Opens folded faces as well. `relax` only smooths and `straight` straightens one loop; both usually add stretch |
| Upright islands | `orient_world` | Along the model's X, Y or Z. `orient` turns to the nearest right angle instead |
| Straight grid from quads | `gridify`, `rectify` | For belts, ribbons, pipes. Trades shape accuracy for straight lines |
| Same size everywhere | `average_scale`, `texel_density_set` | `texel_density_get` reads the current value |
| Meaningful order | `sort`, `unfoldify`, `body_preset` | `body_preset` guesses body parts and tilts very small islands; check toes and fingers |
| Exact left/right match | `pack_mirror`, `symmetrize` | `symmetrize` mirrors around one shared centre: run it for one island at a time with `center: SELECT` |
| Share texture space | `stack` | Needs islands with identical topology |
| Find problems | `--check`, `select_flipped_faces`, `select_zero`, `select_similar` | |

All 51 tools with selections and pitfalls: [references/tools.md](references/tools.md). Read it before using a tool that is not in this table.

## Reading the check

- `overlap_px`, `folded_triangles`: 0, unless islands are stacked on purpose.
- `not_one_open_sheet`: islands that are still rings or closed. They fold or stretch badly until `open_tubes` or another seam opens them. `with_small_holes` is only a note: eyes and mouths can stay open.
- `gap_px_min`: at least 8 px at 2048 and 16 px at 4096 for game textures, because mip maps mix neighbouring islands. Set it with `margin` (share of the sheet: 0.005 is about 20 px at 4096) and pass `--size` for the real texture size.
- `stretch_mean`: 1.00 is perfect. Organic models end around 1.03 to 1.10. It measures angles only: Blender's unwrap scores lower than `relax_seam`, but its pixel density varies more inside an island (`px_per_unit`). A single island far above the rest needs another cut, not more relaxing.
- `cut_bank_offset_px`: how far the two sides of a lengthwise cut disagree as the island lies now. `if_turned` is what would remain at the best angle: small there but large as it lies means `orient_world` is missing, large in both means `relax_seam` is. When you report the number, say which of the two it is.
- `seams_on_one_side`: a cut that was made left but not right. Fix it before unwrapping.
- `mirror_error_px`: 0 after `pack_mirror`.

## Limits

- The packer of `pack_mirror` needs a mesh that is exactly symmetric across its own X = 0. It stops with a message otherwise; use `pack`.
- One object at a time. For several objects sharing one texture, join copies or lay each out in its own area with `scale` and `move`.
- Normals, vertices and faces are never changed. Seams and the UV map are. If the user wants to keep the old layout, give a new name with `--uv-map`.

The code is GPL-3.0-or-later, as the add-on is. Files made with it, such as models, UVs and textures, are not affected by that licence.
