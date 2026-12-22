# Notice

mio3-uv-agent is free software under the GNU General Public License, version 3 or (at your option) any later version. See [LICENSE](LICENSE).

## Mio3 UV

`scripts/uvkit/mio3/classes`, `scripts/uvkit/mio3/operators` and `scripts/uvkit/mio3/utils` are modified copies of files from **Mio3 UV 2.2.0**, Copyright 2025 Mio, <https://github.com/mio3io/mio3_uv>, GPL-3.0-or-later. This project is not made, checked or endorsed by the author of Mio3 UV. Please report problems with the port here, not there.

Changed on 2026-12-23:

- `classes/operator.py` is written anew: the tools are plain Python classes with checked options, no Blender operators.
- Panels, menus, icons, translations, drawing in the viewport, registration and preferences are removed. `host.py` (new) supplies what the tools read from the window: 2D cursor, pivot, 3D view, settings.
- Calls to Blender's own UV tools go through `host.py`, which lends them a UV editor area when none is open.
- Sets of mesh elements are walked in a fixed order (`utils/ordered.py`, new), so the same input always gives the same result.
- `sort`: different `grid_x` and `grid_y` can be given together. In the original the last one set wins.
- Not included: checker map, padding preview, UV Mesh, automatic selection sync.

`utils/uv_manager_utils.py` in Mio3 UV is itself adapted from code by the Blender Authors (Copyright 2022-2023, GPL-2.0-or-later), with changes by Mio (2026). The notice is kept in the file.

## New here

`uv.py`, `run.py`, everything else in `scripts/uvkit`, `tests`, `recipes` and `examples`: Copyright 2026 Loopix8000, GPL-3.0-or-later.
