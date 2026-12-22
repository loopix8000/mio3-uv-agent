# SPDX-License-Identifier: GPL-3.0-or-later
"""Run every ported tool next to the original Mio3 UV add-on on the same mesh and selection, and compare corner by corner.

    blender -b --factory-startup --python-exit-code 1 --python tests/parity.py -- /path/to/mio3_uv [report.json] [filter]

The add-on is loaded from that folder for the test only; it is not part of this repository. Some original tools walk
Python sets, so ties can come out differently from run to run. Each case therefore runs the original four times and
counts as a match when the port equals one of those outcomes, on two meshes: one mirrored (many ties), one uneven.

Left out on purpose: sort with different grid_x and grid_y. Called from a script, the original always copies the second
value over the first; the port uses both.
"""
import importlib.util
import json
import math
import os
import random
import sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import bmesh
import bpy
import numpy as np
import uvkit
from uvkit.mio3 import host, registry

ARG = sys.argv[sys.argv.index("--") + 1:]
C = bpy.context
IN3D = ("seam", "seam_boundary", "unwrap_project")


def load_original(folder):
    """Register the add-on's operators and settings without installing it."""
    import types
    pk = types.ModuleType("mio3orig")
    spec = importlib.util.spec_from_file_location("mio3orig", os.path.join(folder, "__init__.py"), submodule_search_locations=[folder])
    pk = importlib.util.module_from_spec(spec)
    sys.modules["mio3orig"] = pk
    spec.loader.exec_module(pk)
    prefs = types.SimpleNamespace(ui_guide=False, default_symmetry_priority="POSITIVE", auto_uv_sync=False)
    sys.modules["mio3orig.globals"].get_preferences = lambda: prefs
    for k, m in list(sys.modules.items()):
        if k.startswith("mio3orig.") and hasattr(m, "get_preferences"):
            m.get_preferences = lambda: prefs
    try:
        pk.register()
    except Exception as e:
        print("register:", e)
    op = sys.modules
    # These three expect the button's own start-up step, which Blender skips without a window.
    op["mio3orig.operators.sort"].UV_OT_mio3_sort._draw_state = None
    op["mio3orig.operators.relax"].UV_OT_mio3_relax._face_selected = True
    s = op["mio3orig.operators.symmetrize"].UV_OT_mio3_symmetrize
    s.axis_uv, s.axis_3d = "X", "AUTO"
    return op["mio3orig.operators.circle"].UV_OT_mio3_circle


def wipe():
    if C.object and C.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)


def dummy(uneven):
    """A blocky figure: trunk, two arms and two legs as tubes cut open along the back, and two flat patches."""
    wipe()
    obs = []

    def tube(loc, rot, r, d):
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=r, depth=d, location=loc, rotation=rot, end_fill_type="NOTHING")
        o = C.object
        bpy.ops.object.mode_set(mode="EDIT")
        bm = bmesh.from_edit_mesh(o.data)
        up = lambda e: abs((e.verts[0].co - e.verts[1].co).normalized().z)
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if up(e) > .9], cuts=5, use_grid_fill=True)
        for v in bm.verts:
            v.co.x *= 1 + .25 * math.sin(v.co.z * 3)
            v.co.y *= 1 + .15 * math.cos(v.co.z * 2)
        for e in bm.edges:
            a, b = e.verts
            e.seam = min(a.co.y, b.co.y) > r * .55 and max(abs(a.co.x), abs(b.co.x)) < r * .3 and up(e) > .8
        bmesh.update_edit_mesh(o.data)
        bpy.ops.object.mode_set(mode="OBJECT")
        obs.append(o)

    tube((0, 0, 1.2), (0, 0, 0), .25, .8)
    for s in (1, -1):
        tube((s * .6, 0, 1.45), (0, s * math.pi / 2, 0), .09, .6)
        tube((s * .14, 0, .4), (0, 0, 0), .12, .75)
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=5, y_subdivisions=5, size=.2, location=(s * .3, 0, 2))
        obs.append(C.object)
    for o in obs:
        o.select_set(True)
    C.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o = C.object
    if uneven:
        for v in o.data.vertices:
            c = v.co
            c.x += .02 * math.sin(c.z * 5) + (.03 if c.x > 0 else 0)
            c.y += .05 * c.x + .03 * c.z
            c.z += .013 * c.x if c.x < 0 else .021 * c.x
    uv = uvkit.UV(o)
    uv.run("blender_unwrap", margin=.02)
    uv.leave()
    return uv


def original(tool, opt, st, cursor, box):
    sc, w = C.scene.mio3uv, C.window_manager.mio3uv
    for k, v in st.items():
        setattr(sc if hasattr(sc, k) else w, k, v)
    with host.uv_editor("VIEW_3D" if tool in IN3D else "UV") as ov:
        sp = ov["area"].spaces.active
        if tool in IN3D:
            box[0] = sp.region_3d.view_matrix.copy()
        else:
            sp.cursor_location = cursor
        with C.temp_override(**ov):
            return getattr(bpy.ops.uv, "mio3_" + tool)("EXEC_DEFAULT", **opt) == {"FINISHED"}


def state(uv):
    bm = bmesh.from_edit_mesh(uv.obj.data)
    L = bm.loops.layers.uv[uv.uv_map]
    return uv.get(), uv.seams(), np.array([(l.uv_select_vert, l.uv_select_edge, f.uv_select, f.select, l[L].pin_uv) for f in bm.faces for l in f.loops])


def compare(uv, cases, circle):
    o, base, seam0 = uv.obj, uv.get(), uv.seams()
    circle.objects = [o]
    keys = ("udim", "symmetry_uv_axis", "symmetry_3d_axis", "texture_size_x", "texture_size_y")
    rows = []
    for tool, sel, opt, st, k in cases:
        box, res = [None], []
        for who in ("original",) * 4 + ("port",) * 2:
            uv.put(base)
            o.data.edges.foreach_set("use_seam", seam0)
            o.rotation_euler = k.get("turn", (0, 0, 0))
            C.view_layer.update()
            if "uv" in k:
                uv.put(k["uv"](base.copy()))
            uv.select(sel, mesh=tool in IN3D)
            random.seed(1)
            try:
                if who == "original":
                    r = original(tool, opt, {**{a: host.SETTINGS[a] for a in keys}, **st}, k.get("cursor", (0, 0)), box)
                else:
                    r = uv.run(tool, None, cursor=k.get("cursor", (0, 0)), view=box[0] or "FRONT", **{**st, **opt})["ok"]
            except Exception as e:
                r = "error: " + str(e).strip().splitlines()[-1][:160]
            res.append((r, *state(uv)))
            uv.leave()
        a = min(res[:4], key=lambda x: np.abs(x[1] - res[4][1]).max())
        p = res[4]
        row = dict(tool=tool, options={**st, **opt}, uv_difference=float(np.abs(a[1] - p[1]).max()), seams_different=int((a[2] != p[2]).sum()), selection_different=int((a[3] != p[3]).any(1).sum()),
                   original_varies=float(max(np.abs(res[0][1] - x[1]).max() for x in res[1:4])) > 1e-5, port_varies=float(np.abs(p[1] - res[5][1]).max()) > 1e-6, corners_moved=int((np.abs(p[1] - base).max(1) > 1e-7).sum()), result=[a[0], p[0]])
        row["match"] = a[0] == p[0] and not isinstance(a[0], str) and row["uv_difference"] < 1e-5 and not row["seams_different"] and not row["selection_different"]
        rows.append(row)
        if not row["match"] or row["port_varies"]:
            print(("ORDER " if row["original_varies"] else "DIFF  ") + json.dumps(row), flush=True)
    return rows


def cases_for(uv):
    M, out = uv.mesh(), []

    def case(tool, sel="all", opt=None, st=None, **k):
        out.append((tool, sel, opt or {}, st or {}, k))

    isl, one = 1, {"islands": [1]}
    ls = np.flatnonzero(M.isl[M.lf] == isl)
    E = np.unique(M.le[ls])
    d = M.co[M.ev[E, 0]] - M.co[M.ev[E, 1]]
    ax = int(np.argmax(np.ptp(M.co[M.lv[ls]], axis=0)))
    ring = E[np.abs(d[:, ax]) / np.linalg.norm(d, axis=1) <= .9]
    key = lambda e: [int(x) for x in M.ev[e]]
    ringE = [key(e) for e in ring[np.array_split(np.argsort(M.co[M.ev[ring]].mean(1)[:, ax]), 7)[3]]]
    rows = [key(e) for e in ring]
    f0 = int(np.flatnonzero(M.isl == isl)[0])
    cut, loop = {"islands": [isl], "seams": "inner"}, {"islands": [isl], "edges": ringE}
    q = M.uv[ls]
    corners = {"islands": [isl], "verts": [int(M.lv[ls[np.argmax(q @ np.array(s))]]) for s in ((-1, -1), (1, -1), (1, 1), (-1, 1))]}

    for t in ("MAX_X", "MIN_Y", "ALIGN_X", "ALIGN_Y", "CENTER", "MAX_Y_MIN_X"):
        case("align", opt=dict(type=t, island=True))
    case("align", loop, dict(type="ALIGN_S"))
    case("align", loop, dict(type="ALIGN_Y"))
    case("align", {"islands": [isl], "edges": rows}, dict(type="CENTER", edge_mode=True))
    case("align", opt=dict(type="MIN_X", island=True, align_to="CURSOR"), cursor=(.3, .4))
    case("align", opt=dict(type="MAX_Y", island=True, align_to="UV_AREA", method="MOVE"))
    for a in "XY":
        case("align_edges", one, dict(axis=a))
        case("align_edges", opt=dict(axis=a, threshold=.6, blend_factor=.5))
    for a in ("A", "B", "Average"):
        case("align_seam", cut, dict(align=a))
    case("align_seam", cut, dict(axis="X"))
    for t in ("AUTO", "BODY", "HAIR_F", "HAND_L", "FOOT_R", "BUTTON"):
        case("body_preset", opt=dict(type=t))
    case("circle", {"islands": [6], "seams": "border"})
    case("circle", loop)
    for m in ("FREE", "DISTRIBUTE", "SHIFT"):
        case("distribute", opt=dict(method=m, island=True, axis="X"))
    case("distribute", loop, dict(align_uvs="EVEN"))
    case("distribute", loop, dict(align_uvs="GEOMETRY", straight=True))
    for k in ({}, dict(normalize=True), dict(normalize=True, keep_aspect=True)):
        case("gridify", one, k)
    case("merge", opt=dict(threshold=.02))
    case("mirror", opt=dict(axis="X", island=True))
    case("mirror", one, dict(axis="Y", island=True, pivot_point="CURSOR"), cursor=(.1, .2))
    case("mirror", opt=dict(axis="X", island=True, pivot_point="INDIVIDUAL_ORIGINS"))
    for k in ({}, dict(individual=True), dict(keep_aspect=True)):
        case("normalize", opt=k)
    case("normalize", st=dict(udim=True))
    case("offset")
    case("offset", one, dict(offset=-.01))
    case("orient", opt=dict(island=True))
    case("orient", {"islands": [isl], "edges": ringE[:1]}, dict(island=False))
    case("orient", opt=dict(island=True, center_axis="CENTER"))
    for a in "XYZ":
        case("orient_world", opt=dict(axis=a))
    case("paste", one, dict(mode="AUTO"))
    case("pin", one)
    case("pin", opt=dict(clear=True))
    for k in ({}, dict(distribute="EVEN", bbox_type="BBOX"), dict(unwrap=False), dict(stretch=True), dict(method="CONFORMAL", pin=False)):
        case("rectify", corners, k)
    for k in ({}, dict(keep_boundary=False, iterations=4), dict(method="MINIMIZE"), dict(relax_x=False, strength=.4)):
        case("relax", one, k)
    case("rotate", opt=dict(angle=.5, island=True))
    case("rotate", opt=dict(angle=.5, island=True, pivot_point="CURSOR"), cursor=(.2, .7))
    case("rotate", opt=dict(pivot_point="INDIVIDUAL_ORIGINS", island=True))
    case("rotate", loop, dict(angle=.3))
    case("seam")
    case("seam", opt=dict(remove_seam=True, threshold_rad=.4, unwrap=True))
    for turn in ((0, 0, 0), (.4, 0, 1.3), (1.2, .3, 0)):
        for w in ("BOTTOM", "LEFT", "NONE"):
            case("seam", opt=dict(use_box_mode=True, wrap=w, threshold_rad=.3), turn=turn)
    case("seam_boundary", {"faces": [f0, f0 + 1, f0 + 2]})
    case("seam_boundary", one, dict(clear_seams=True))
    for m in ("BOUNDARY", "X", "Y"):
        case("select_edge", opt=dict(method=m))

    def flip(u):
        u[M.isl[M.lf] == 2, 0] *= -1
        return u

    def zero(u):
        u[M.lf == 5] = u[M.fs[5]]
        return u

    case("select_flipped_faces", uv=flip)
    case("select_zero", uv=zero)
    for d_ in ("NEGATIVE_X", "POSITIVE_Z"):
        case("select_half", opt=dict(direction=d_))
    right = {"match": {"side": "+X"}}
    case("select_mirror3d", right)
    case("select_mirror3d", right, dict(fast=False, expand=False))
    case("select_similar", one)
    case("select_similar", one, dict(area=True, edges=False))
    case("shuffle_island")
    for k in ({}, dict(axis="X"), dict(axis="Z", align_uv="Y"), dict(method="RADIAL", axis="Z"), dict(method="GRID"), dict(method="UV"), dict(reverse=True, alignment="MIDDLE"),
              dict(aling_mode="FIXED", grid_x=.2), dict(group_type="SIMILAR"), dict(group_type="SCALE", by_group=True),
              dict(group_type="DISTANCE"), dict(group_type="MATERIAL"), dict(group_type="OBJECT"), dict(use_wrap=True, wrap_count=3)):
        case("sort", opt=k)
    case("stack", one)
    case("stack", one, dict(use_offset=True, offset=(.5, .1)))
    case("stitch", cut)
    case("stitch", {"islands": [isl], "seams": "border"})
    for t in ("GEOMETRY", "EVEN", "NONE"):
        case("straight", loop, dict(type=t))
    case("straight", loop, dict(keep_length=False))
    for a in ("AUTO", "BOTH", "X", "Y"):
        case("stretch", opt=dict(axis=a, island=True))
    case("stretch", opt=dict(island=True, keep_aspect=True))
    for k in ({}, dict(center="SELECT"), dict(center="CURSOR"), dict(stack=True), dict(merge=False)):
        for d_ in ("POSITIVE", "NEGATIVE"):
            case("symmetrize", opt=dict(k, direction=d_), cursor=(.5, .5))
    for r in ("POSITIVE_X", "NEGATIVE_X", "POSITIVE_Y"):
        case("symmetry_snap", one, dict(ref_direction=r, center="SELECT", threshold=.1))
    case("texel_density_coverage")
    case("texel_density_get")
    case("texel_density_set", opt=dict(td=400.))
    case("texel_density_set", one, dict(td=100., individual=False))
    case("unfoldify")
    case("unfoldify", opt=dict(group=False, align_rotation=False))
    case("unwrap", one)
    case("unwrap", opt=dict(method="CONFORMAL"))
    case("unwrap", one, dict(axis="X"))
    case("unwrap", {"islands": [isl], "edges": rows[:9]}, dict(method="MINIMUM_STRETCH"))
    case("unwrap", one, dict(merge_uv=True, keep_rotate=False, keep_scale=False, keep_position=False))
    four = {"faces": [int(i) for i in np.flatnonzero(M.isl == isl)[:4]]}
    for k in ({}, dict(link_unwrap=False), dict(method="ANGLE_BASED")):
        case("unwrap_project", four, k)
    return out


def mirrored():
    """unwrap_mirrored needs half a model with a mirror modifier."""
    wipe()
    bpy.ops.mesh.primitive_monkey_add()
    o = C.object
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(o.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < -1e-5], context="VERTS")
    bmesh.update_edit_mesh(o.data)
    bpy.ops.object.mode_set(mode="OBJECT")
    o.modifiers.new("Mirror", "MIRROR")
    return uvkit.UV(o)


def main():
    circle = load_original(ARG[0])
    rows = []
    for name, build in (("mirrored figure", lambda: dummy(False)), ("uneven figure", lambda: dummy(True)), ("half monkey", mirrored)):
        uv = build()
        cs = [("unwrap_mirrored", "all", dict(orient_world=w), {}, {}) for w in (True, False)] if name == "half monkey" else cases_for(uv)
        if len(ARG) > 2:
            cs = [c for c in cs if c[0] in ARG[2].split(",")]
        r = compare(uv, cs, circle)
        for x in r:
            x["mesh"] = name
        rows += r
        print(f"{name}: {sum(x['match'] for x in r)} of {len(r)} match, {len({x['tool'] for x in r})} tools", flush=True)
    ok = {t: [x for x in rows if x["tool"] == t] for t in sorted({x["tool"] for x in rows})}
    left = [x for x in rows if not x["match"]]
    out = {"blender": bpy.app.version_string, "original": "Mio3 UV 2.2.0", "tools": len(ok), "tools_in_port": len(registry()), "cases": len(rows), "match": len(rows) - len(left),
           "not_matched_original_varies_itself": sum(x["original_varies"] for x in left), "not_matched": sum(not x["original_varies"] for x in left), "port_varies": sum(x["port_varies"] for x in rows), "rows": rows}
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}))
    if len(ARG) > 1 and ARG[1] != "-":
        with open(ARG[1], "w", encoding="utf8") as f:
            json.dump(out, f, indent=1, default=str)
    sys.exit(1 if out["not_matched"] or out["port_varies"] else 0)


if __name__ == "__main__":
    main()
