# From Python, or in a live Blender session

```python
import sys, bpy
sys.path.insert(0, "/path/to/mio3-uv-agent/scripts")
import uvkit

uv = uvkit.UV(bpy.data.objects["Body"])          # uv_map="UVMap2" for another or a new map
uv.settings["texture_size_x"] = uv.settings["texture_size_y"] = "4096"
uv.run("orient_world", select={"match": {"z": [0, 1]}}, axis="Z")
uv.steps([{"tool": "relax_seam"}, {"tool": "pack"}])          # the same steps as a recipe
print(uv.check(size=4096)["warnings"])
uv.preview("look.png", views=("front", "back", "left"))
uv.leave()          # back to object mode; do this before saving
```

| Call | Gives |
|---|---|
| `uv.islands()` | list of dicts: id, faces, centre, size, UV bounds, scale |
| `uv.get()`, `uv.put(a)` | UVs as an array (face corners, 2). Take one before trying something to be able to go back |
| `uv.mesh()` | arrays of the mesh: `co`, `lv`, `le`, `fs`, `fn`, `isl` (island per face), `weld`, `stretch()` |
| `uv.near(point, n)` | the vertices nearest to a world point, with the way they face |
| `uv.selected()` | faces, vertices and islands a `select_*` tool picked |
| `uvkit.tools()`, `uvkit.describe(name)` | the tools and their options |

`run` returns a dict: `ok`, `messages`, `moved_corners`, `seams_changed`, and what the tool measured. An unknown tool, option or choice raises an error that lists the valid ones.

**Live session.** The tools change the open file directly. Look at the mode, the active object and unsaved work first, and take `uv.get()` as a backup, because a script is one undo step at best. Tools that need a UV editor borrow the largest area for a moment and give it back. `uv.leave()` ends in object mode and restores hidden faces, selected objects and the selection settings.

**Settings** (`uv.settings`, or `settings` in a recipe) are the add-on's panel options: `udim`, `symmetry_uv_axis` (X, Y), `symmetry_3d_axis` (AUTO, X, Y, Z), `texture_size_x`, `texture_size_y`, `island_mode`, `edge_mode`. `cursor=(u, v)`, `pivot=` and `view=` (FRONT, BACK, LEFT, RIGHT, TOP, BOTTOM or a 4x4 matrix) stand in for the 2D cursor, the pivot menu and the 3D view.

**A script without a session.** `python scripts/uv.py model.blend --script more.py --save out.blend` runs your file after the steps, with `uv`, `uvkit`, `bpy` and `np` defined. `python scripts/uv.py --blender` prints the path of the Blender it uses.

**Your own headless script.** Start Blender with `--factory-startup` *and* a throwaway `BLENDER_USER_RESOURCES` folder, as `uv.py` does. Factory start-up alone looks like "no add-ons enabled" to Blender, which can then clean Python packages of installed add-ons out of the user's folder.
