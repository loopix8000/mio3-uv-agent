# Tools

`python scripts/uv.py --describe NAME` prints every option with its default and choices. This page says when to use a tool, what to select, and what surprises.

*island*: acts on whole islands. *loop*: needs selected edges. *both*: decides by the selection, or by `island: true/false`.

## Seams and flattening

| Tool | Select | Use and pitfalls |
|---|---|---|
| `mark_seam` + | - | `path`, `ring` + `axis`, `around` + `slack`, `loop`, `edges`, `sharp` (degrees), `material`; add `mirror`. See [seams.md](seams.md). A path that ends up to `join` edges (2) before another seam is run on into it. It reports loose ends and open loops |
| `clear_seam` + | island | Without options: all seams of the selection. With the options of `mark_seam`: just those |
| `open_tubes` + | island | Run it after the seams you care about: whatever is still a pipe or ring gets the shortest cut, on the `hide` side. A closed body is split by direction, which is rough. Small openings (`holes`) stay |
| `seam` | island | By angle. `threshold_rad` is in radians. `use_box_mode` with `wrap` and `view` leaves box-like parts connected on one side |
| `seam_boundary` | faces | Around the selected faces |
| `blender_unwrap` + | island | Blender's unwrap for whole islands, first step after the seams |
| `unwrap` | both | Again in place: keeps position, scale and angle unless switched off. `axis: X` moves points only sideways |
| `unwrap_project` | faces | Flat projection along the average normal of the faces; with `link_unwrap` the rest of the island follows |
| `unwrap_mirrored` | all | For half a mesh with a Mirror modifier: flattens as if both halves were there |
| `straight` | loop | Flattens the island with this loop as a straight line. Adds stretch when the loop is not straight on the surface |
| `gridify` | island | Quads into a rectangle grid. Only quads take part. `normalize` fills the 0..1 square |
| `rectify` | 4 corner vertices | Outline into a rectangle. Pick the corners as `verts` |
| `stitch` | loop | Joins islands across the selected seam and clears it |

## Shape

| Tool | Select | Use and pitfalls |
|---|---|---|
| `relax_seam` + | island | Even stretch with a level lengthwise cut; opens folds and pushes small overlaps along the outline apart (`crossings: [before, after]`). Turn islands first. `tie: false` for free banks |
| `relax` | both | Smooths points. `DEFAULT` evens out edges and does not know the 3D shape; `MINIMIZE` is Blender's Minimize Stretch |
| `align_seam` | cut (`seams: inner`) | Copies the height of one bank to the other (`A`, `B`, `Average`). Only the border points move, so follow with `relax_seam` or start with that |
| `circle` | loop | Loop into a circle (eyes, buttons, limb ends) |
| `offset` | island | Moves the outline out or in, `offset` in UV units |
| `merge` | any | Welds points closer than `threshold`. Large values collapse small faces |
| `align_edges` | island | Levels the edges that are already nearly horizontal (`X`) or vertical (`Y`) |
| `distribute` | both | Loops: even spacing, or spacing as on the surface. Islands: even gaps |
| `stretch` | both | Gives islands the same width or height |

## Turning, order and placing

| Tool | Select | Use and pitfalls |
|---|---|---|
| `orient_world` | island | Turns islands so the model's axis points up. For a limb along X use `axis: X`, not Z. Very flat islands seen along the axis have no clear direction; look at them |
| `orient` | both | To the nearest right angle, by the average edge or by one selected edge. With several edges selected it uses the first |
| `rotate`, `mirror` | both | `angle` in radians. `pivot_point: INDIVIDUAL_ORIGINS` for each island by itself. A mirrored island reads backwards |
| `align` | both | `type`: MAX_X, MIN_Y, ALIGN_X, CENTER ... `align_to`: BBOX, UV_AREA, CURSOR. `method: MOVE` keeps the spacing |
| `sort` | island | In 3D order along an axis, around it (`RADIAL`) or on a `GRID`. `group_type` and `by_group` for several rows. The option is spelled `aling_mode` as in the original |
| `body_preset` | island | Fingers, toes, hair, buttons: turns and orders them. `AUTO` decides by position on the body. Can tilt the big and little toe; then use `orient_world` and `sort` |
| `unfoldify` | island | Places islands as they lie around each other on the model, like an unfolded box |
| `shuffle_island` | island | Swaps places at random, to spread repeats |
| `normalize` | island | Fits into 0..1. Fills both directions unless `keep_aspect` |
| `average_scale` + | island | Same pixels per area for all |
| `pack` + | island | Blender's packer. `rotate: null` keeps the directions |
| `pack_mirror` + | - | Whole sheet as an exact mirror image. `groups` keeps islands together, e.g. five fingers, as ids or selections. Islands stay upright unless `rotate` allows more. Use it last |
| `move`, `scale` + | island | `by: [u, v]` or a number |

## Symmetry and stacking

| Tool | Select | Use and pitfalls |
|---|---|---|
| `symmetrize` | island | Copies UVs to the mirrored faces. `direction`: which side is the source. `center`: GLOBAL (U = 0.5), CURSOR, SELECT. All selected islands share one centre: with several centre islands, run them one by one. `stack` puts both halves on top of each other |
| `symmetry_snap` | loop, vertices | Snaps nearly symmetric points in UV space, for shapes that are not symmetric in 3D |
| `stack` | island | Puts islands with the same topology on the selected one |
| `paste` | island | `mode: AUTO` copies the shape between the selected islands |
| `pin` | any | `clear: true` removes pins |

## Density

| Tool | Select | Use and pitfalls |
|---|---|---|
| `texel_density_get` | faces | Pixels per metre for the texture size in `settings` |
| `texel_density_set` | island | `td` is the target. `individual: false` keeps the arrangement |
| `texel_density_coverage` | faces | Share of the sheet in use |

## Selecting

`select_half` (one side in 3D), `select_mirror3d` (the mirrored partner), `select_similar` (same topology), `select_edge` (outline, horizontal, vertical), `select_flipped_faces`, `select_zero` (no area). The step's result lists the faces and islands; the next step without `select` works on them.

---

+ not in Mio3 UV. Left out from the original because they only show something in the window: checker map and padding preview (use `--preview` and `--check`), UV Mesh, automatic selection sync.
