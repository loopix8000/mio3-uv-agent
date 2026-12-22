# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Loopix8000 (mio3-uv-agent). Stands in for the parts of Blender's UI that Mio3 UV reads.
import contextlib
import types
import bpy
from mathutils import Matrix, Vector


class _Zero:
    def __getattr__(self, k):
        return 0


icons = _Zero()
PREFS = types.SimpleNamespace(ui_guide=False, default_symmetry_priority="POSITIVE", auto_uv_sync=False)
SETTINGS = dict(edge_mode=False, island_mode=False, align_mode="AUTO", udim=False, symmetry_uv_axis="X", symmetry_3d_axis="AUTO", texture_size_x="2048", texture_size_y="2048", texture_size_link=True, texel_density=256.0, texel_density_coverage_type="SELECT", texel_density_percent=0.0, texel_use_checker=False, checker_map_size="2048")
VIEWS = dict(FRONT=(90, 0), BACK=(90, 180), RIGHT=(90, 90), LEFT=(90, -90), TOP=(0, 0), BOTTOM=(180, 0))          # rotation X, Z in degrees


def get_preferences():
    return PREFS


def view_matrix(view, target=(0, 0, 0), distance=10.0):
    """view: a name in VIEWS, (rotation X, rotation Z) in degrees, or a ready 4x4 matrix."""
    if isinstance(view, Matrix):
        return view
    from math import radians
    rx, rz = VIEWS[view.upper()] if isinstance(view, str) else view
    r = Matrix.Rotation(radians(rz), 4, "Z") @ Matrix.Rotation(radians(rx), 4, "X")
    return (Matrix.Translation(Vector(target) + r @ Vector((0, 0, distance))) @ r).inverted()


class _Proxy:
    def __init__(self, base, **over):
        object.__setattr__(self, "_base", base)
        self.__dict__.update(over)

    def __getattr__(self, k):
        return getattr(object.__getattribute__(self, "_base"), k)


def context(objs, settings, cursor=(0.0, 0.0), pivot="BOUNDING_BOX_CENTER", view="FRONT", area="IMAGE_EDITOR"):
    scene, vl = bpy.context.scene, bpy.context.view_layer
    s = types.SimpleNamespace(**settings)
    image = types.SimpleNamespace(size=(int(settings["texture_size_x"]), int(settings["texture_size_y"])))          # lets pixel units work
    space = types.SimpleNamespace(cursor_location=Vector(cursor), pivot_point=pivot, image=image, region_3d=types.SimpleNamespace(view_matrix=view_matrix(view, objs[0].matrix_world.translation)))
    ar = types.SimpleNamespace(type=area, spaces=types.SimpleNamespace(active=space), tag_redraw=lambda: None)
    return _Proxy(bpy.context, scene=_Proxy(scene, mio3uv=s), window_manager=_Proxy(bpy.context.window_manager, mio3uv=s), tool_settings=scene.tool_settings, view_layer=vl, active_object=objs[0], object=objs[0], objects_in_mode=list(objs), selected_objects=list(objs), space_data=space, area=ar, screen=types.SimpleNamespace(areas=[]))


@contextlib.contextmanager
def uv_editor(ui="UV"):
    """Some bpy.ops.uv tools refuse to run outside a UV editor. Use an open one, or lend one area for a moment."""
    wm = bpy.context.window_manager
    wins = [w for w in ([bpy.context.window] if bpy.context.window else []) + list(wm.windows) if w and w.screen.areas]
    if not wins:
        yield {}
        return
    pick = next(((w, a) for w in wins for a in w.screen.areas if a.ui_type == ui), None)
    back = None
    if pick is None:
        w = wins[0]
        a = max(w.screen.areas, key=lambda x: x.width * x.height)
        back = a.ui_type
        a.ui_type = ui
        pick = (w, a)
    w, a = pick
    try:
        yield dict(window=w, screen=w.screen, area=a, region=next(r for r in a.regions if r.type == "WINDOW"))
    finally:
        if back:
            a.ui_type = back


class _Ops:
    def __init__(self, group):
        self.group = group

    def __getattr__(self, name):
        def call(**kw):
            if name.startswith("mio3_"):
                from . import registry
                return registry()[name[5:]](CURRENT["ctx"], **kw).execute(CURRENT["ctx"])
            fn = getattr(getattr(bpy.ops, self.group), name)
            if self.group == "object":
                return fn(**kw)
            ctx = CURRENT["ctx"]
            with uv_editor("VIEW_3D" if ctx is not None and ctx.area.type == "VIEW_3D" else "UV") as over:
                with (bpy.context.temp_override(**over) if over else contextlib.nullcontext()):
                    return fn(**kw)
        return call


CURRENT = {"ctx": None}
uvops, meshops, objectops = _Ops("uv"), _Ops("mesh"), _Ops("object")
