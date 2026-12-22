# Selecting

`select` in a step, or the first argument of `uv.select()`.

| Spec | Means |
|---|---|
| `"all"` | every face |
| `3`, `[3, 7]`, `{"islands": [3, 7]}` | islands by number, as printed by `--islands` and in the preview |
| `{"match": {"z": [0.1, 0.4], "side": "+X", "faces": [20, 200]}}` | islands whose centre lies in a range (world space; `null` leaves one end open), on one side, with so many faces |
| `{"box": {"x": [0.1, null], "z": [1.2, 1.6]}}` | faces whose centre lies in a box, world space. Needs no UVs, so it works for seams |
| `{"facing": [0, 1, 0]}`, `[0, 1, 0, 45]` | faces that look this way, within 60 degrees or the given angle. Combine it with `box` |
| `{"material": "Skin"}` | faces with this material |
| `{"faces": [1, 2]}` | faces |
| `{"verts": [1, 2]}`, `{"group": "Hand"}` | vertices, or the vertices of a vertex group |
| `{"edges": [[1, 2], [2, 3]]}` | edges as vertex pairs |
| `{"seams": "inner"}` | cuts with the same island on both sides (sleeve, leg) |
| `{"seams": "border"}` | the outline of the islands. `"all"`: both |
| `{"attribute": "name"}` | a boolean point or edge attribute |
| `"invert": true` | turns the island part of the rule around |

Rules combine: `{"islands": [2], "seams": "inner"}` is the lengthwise cut of island 2. `match`, `islands` and `material` narrow the area, the others pick elements inside it.

Leave `select` out to keep the selection of the step before, or to take everything when there is none (tools marked + in [tools.md](tools.md) always take everything). This is how the `select_*` tools are used:

```json
[
 {"tool": "select_similar", "select": 5},
 {"tool": "orient"}
]
```

**What a tool does with a selection.** Tools marked *island* act on every island that has something selected. Tools marked *loop* need an edge selection, and work on the connected run of edges. Several do both and decide by what is selected, exactly like the add-on's buttons: with whole faces selected they work on islands, with edges on loops. Pass `island: true` or `false` to decide yourself.

**World and own space.** Points and `match` use world coordinates. Mirroring uses the object's own X, as Blender's mirror modifier does.
