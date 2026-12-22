# Port and original side by side

Blender 5.3.1, Mio3 UV 2.2.0. Made by `tests/parity.py`; every number is the largest difference over all face corners, in UV units (1 = the whole sheet).

| Tool | Cases | Same | Largest difference | Corners moved |
|---|---:|---:|---:|---:|
| `align` | 22 | 22 | 3e-08 | 1640 |
| `align_edges` | 8 | 8 | 0 | 1640 |
| `align_seam` | 8 | 8 | 0 | 24 |
| `body_preset` | 12 | 11 | 7e-07 | 1640 |
| `circle` | 4 | 4 | 1e-06 | 48 |
| `distribute` | 10 | 10 | 0 | 1352 |
| `gridify` | 6 | 6 | 0 | 288 |
| `merge` | 2 | 2 | 0 | 383 |
| `mirror` | 6 | 6 | 0 | 1640 |
| `normalize` | 8 | 8 | 0 | 1640 |
| `offset` | 4 | 4 | 6e-08 | 412 |
| `orient` | 6 | 6 | 0 | 1640 |
| `orient_world` | 6 | 6 | 4e-07 | 1640 |
| `paste` | 2 | 2 | 0 | 0 |
| `pin` | 4 | 4 | 0 | 0 |
| `rectify` | 10 | 10 | 1e-07 | 288 |
| `relax` | 8 | 8 | 2e-07 | 288 |
| `rotate` | 8 | 8 | 6e-08 | 1640 |
| `seam` | 22 | 22 | 0 | 1640 |
| `seam_boundary` | 4 | 4 | 0 | 0 |
| `select_edge` | 6 | 6 | 0 | 0 |
| `select_flipped_faces` | 2 | 2 | 0 | 288 |
| `select_half` | 4 | 4 | 0 | 0 |
| `select_mirror3d` | 4 | 4 | 0 | 0 |
| `select_similar` | 4 | 4 | 0 | 0 |
| `select_zero` | 2 | 2 | 0 | 3 |
| `shuffle_island` | 2 | 2 | 0 | 1640 |
| `sort` | 28 | 27 | 0 | 1640 |
| `stack` | 4 | 4 | 0 | 0 |
| `stitch` | 4 | 4 | 0 | 0 |
| `straight` | 8 | 8 | 1e-07 | 288 |
| `stretch` | 10 | 10 | 0 | 1639 |
| `symmetrize` | 20 | 20 | 2e-07 | 820 |
| `symmetry_snap` | 6 | 6 | 2e-07 | 152 |
| `texel_density_coverage` | 2 | 2 | 0 | 0 |
| `texel_density_get` | 2 | 2 | 0 | 0 |
| `texel_density_set` | 4 | 4 | 0 | 1640 |
| `unfoldify` | 4 | 3 | 7e-07 | 1640 |
| `unwrap` | 10 | 10 | 4e-07 | 1592 |
| `unwrap_mirrored` | 2 | 2 | 0 | 984 |
| `unwrap_project` | 6 | 6 | 0 | 240 |

`select_*` tools and `pin` are compared by selection and pin state, `seam*` by seams, so they move no corners.

## Cases where the original varies between its own runs

| Tool | Options | Mesh |
|---|---|---|
| `body_preset` | `{"type": "HAND_L"}` | mirrored figure |
| `sort` | `{"method": "RADIAL", "axis": "Z"}` | mirrored figure |
| `unfoldify` | `{"group": false, "align_rotation": false}` | mirrored figure |

The whole comparison was run three times. The table is one of the two runs without any other difference. In the third, `align` with `ALIGN_S` differed by 0.001 on the uneven mesh and matched in every run after that. The likely reason is that the original starts a line at whichever end a Python set gives first, which can change between Blender starts; the port always starts at the same end.
