# SPDX-License-Identifier: GPL-3.0-or-later
import bpy
import bmesh
import numpy as np
from . import data
from .mio3 import registry, host

ALIAS = {"axis_uv": "symmetry_uv_axis", "axis_3d": "symmetry_3d_axis"}
EXTRA = ("mark_seam", "clear_seam", "open_tubes", "blender_unwrap", "average_scale", "pack", "pack_mirror", "relax_seam", "move", "scale")


def tools():
    return sorted(registry()) + sorted(EXTRA)


def describe(name):
    """Options of a Mio3 tool: {option: {type, default, choices, min, max, note}}."""
    if name in EXTRA:
        import inspect
        from . import extra
        f = extra.TOOLS[name]
        return {"tool": name, "what": (f.__doc__ or name.replace("_", " ")).strip(), "options": {k: {"default": p.default} for k, p in inspect.signature(f).parameters.items() if k not in ("uv", "select", "kw")}}
    if name not in registry():
        raise ValueError(f"no tool '{name}'. Tools: {tools()}")
    c = registry()[name]
    out = {}
    for k, (kind, kw) in c.props().items():
        d = {"type": kind.replace("Property", ""), "default": kw.get("default")}
        if kind == "EnumProperty":
            try:
                ids = c.enum_ids(kw)
            except Exception:
                ids = []
            d["choices"] = [a for a, _ in ids]
            if ids and not isinstance(d["default"], str):
                d["default"] = next((a for a, n in ids if n == (d["default"] or 0)), ids[0][0])
        for m in ("min", "max"):
            if m in kw:
                d[m] = kw[m]
        note = kw.get("description") or kw.get("name")
        if note:
            d["note"] = note
        out[k] = d
    what = getattr(c, "bl_description", "") or c.bl_label
    return {"tool": name, "label": c.bl_label, "what": c.bl_label + " UVs or islands" if what.startswith("[") else what, "options": out}


class UV:
    def __init__(self, obj, uv_map=None):
        if obj is None or obj.type != "MESH":
            raise ValueError("a mesh object is needed")
        self.obj = obj
        self.settings = dict(host.SETTINGS)
        self._before = None          # what enter() has to put back
        self._picked = False          # has a step selected something that the next one may use
        self.leave()
        m = obj.data
        if m.users > 1:
            print(f"note: mesh '{m.name}' is shared by {m.users} objects, all of them change")
        if uv_map:
            layer = m.uv_layers.get(uv_map) or m.uv_layers.new(name=uv_map, do_init=False)
        else:
            layer = m.uv_layers.active or m.uv_layers.new(name="UVMap", do_init=False)
        m.uv_layers.active = layer
        self.uv_map = layer.name

    # ---- modes -------------------------------------------------------------
    def enter(self):
        vl = bpy.context.view_layer
        ts = bpy.context.scene.tool_settings
        if self.obj.mode != "EDIT":
            hidden = np.empty(len(self.obj.data.polygons), bool)
            self.obj.data.polygons.foreach_get("hide", hidden)
            self._before = dict(active=vl.objects.active, objects=[o for o in vl.objects if o.select_get()], hidden=np.flatnonzero(hidden), off=self.obj.hide_get(),
                                tools=(ts.use_uv_select_sync, ts.uv_select_mode, ts.mesh_select_mode[:]))
            if vl.objects.active and vl.objects.active.mode != "OBJECT":
                bpy.ops.object.mode_set(mode="OBJECT")
            for o in vl.objects:
                o.select_set(False)
            self.obj.hide_set(False)
            self.obj.select_set(True)
            vl.objects.active = self.obj
            bpy.ops.object.mode_set(mode="EDIT")
        if ts.use_uv_select_sync:          # assigning it, even the same value, makes Blender rebuild the UV selection
            ts.use_uv_select_sync = False
        return bmesh.from_edit_mesh(self.obj.data)

    def leave(self):
        """Back to object mode, which writes the edits into the mesh. Do this before saving.
        Hidden faces, selected objects and the selection settings go back to what they were."""
        b, self._before = self._before, None
        if self.obj.mode != "OBJECT":
            if b is not None and len(b["hidden"]):
                bm = bmesh.from_edit_mesh(self.obj.data)
                bm.faces.ensure_lookup_table()
                for i in b["hidden"]:
                    bm.faces[i].hide_set(True)
                bmesh.update_edit_mesh(self.obj.data)
            bpy.context.view_layer.objects.active = self.obj
            bpy.ops.object.mode_set(mode="OBJECT")
        if b is not None:
            vl, ts = bpy.context.view_layer, bpy.context.scene.tool_settings
            ts.use_uv_select_sync, ts.uv_select_mode, ts.mesh_select_mode = b["tools"]
            for o in vl.objects:
                o.select_set(o in b["objects"])
            vl.objects.active = b["active"]
            self.obj.hide_set(b["off"])
        self._picked = False

    # ---- arrays ------------------------------------------------------------
    def get(self):
        """UV per face corner, shape (corners, 2). Safe in edit mode: the selection is not touched."""
        if self.obj.mode == "EDIT":
            bm = bmesh.from_edit_mesh(self.obj.data)
            L = bm.loops.layers.uv[self.uv_map]
            return np.array([l[L].uv[:] for f in bm.faces for l in f.loops], float)
        a = np.empty(len(self.obj.data.loops) * 2, "f")
        self.obj.data.uv_layers[self.uv_map].data.foreach_get("uv", a)
        return a.reshape(-1, 2).astype(float)

    def seams(self):
        if self.obj.mode == "EDIT":
            return np.array([e.seam for e in bmesh.from_edit_mesh(self.obj.data).edges], bool)
        a = np.empty(len(self.obj.data.edges), bool)
        self.obj.data.edges.foreach_get("use_seam", a)
        return a

    def put(self, uv):
        self.leave()
        self.obj.data.uv_layers[self.uv_map].data.foreach_set("uv", np.asarray(uv, "f").ravel())
        self.obj.data.update()

    def mesh(self):
        """Arrays of the current state. In edit mode they come from a throwaway copy, so the selection survives."""
        if self.obj.mode != "EDIT":
            return data.Mesh(self.obj.data, self.obj.matrix_world, self.uv_map)
        tmp = bpy.data.meshes.new("uvkit_tmp")
        try:
            bmesh.from_edit_mesh(self.obj.data).to_mesh(tmp)
            return data.Mesh(tmp, self.obj.matrix_world, self.uv_map)
        finally:
            bpy.data.meshes.remove(tmp)

    def islands(self):
        """One dict per island. The id stays the same while seams and UV splits stay the same."""
        return self.mesh().island_table()

    def near(self, point, n=5):
        """The n vertices nearest to a world point, with the way they face and how many edges meet there."""
        M = self.mesh()
        d = np.linalg.norm(M.co - np.asarray(point, float)[:3], axis=1)
        return [{"vertex": int(i), "at": M.co[i].round(4).tolist(), "facing": M.frames()[2][i].round(2).tolist(), "edges": int((M.ev == i).sum()), "distance": round(float(d[i]), 4)} for i in np.argsort(d)[:n]]

    # ---- selection ---------------------------------------------------------
    def resolve(self, spec, M=None):
        """Selection spec -> (face mask, element kind, elements). See references/selection.md."""
        M = M or self.mesh()
        nf = len(M.fs)
        if spec in (None, "all"):
            return np.ones(nf, bool), None, None
        if not isinstance(spec, dict):
            spec = {"islands": [spec] if isinstance(spec, int) else list(spec)}
        known = {"islands", "match", "box", "facing", "faces", "verts", "edges", "seams", "group", "material", "attribute", "invert"}
        if set(spec) - known:
            raise ValueError(f"unknown selection keys {sorted(set(spec) - known)}; use {sorted(known)}")
        mask = np.ones(nf, bool)
        if "islands" in spec and spec["islands"] != "all":
            ids = np.atleast_1d(spec["islands"])
            bad = [int(i) for i in ids if i < 0 or i >= M.n_islands]
            if bad:
                raise ValueError(f"no island {bad}; there are {M.n_islands} (0..{M.n_islands - 1})")
            mask &= np.isin(M.isl, ids)
        if "match" in spec:
            mask &= np.isin(M.isl, M.match(spec["match"]))
        if "material" in spec:
            names = [s.name if s else "" for s in self.obj.data.materials]
            mask &= M.mat == names.index(spec["material"])
        if "invert" in spec and spec["invert"]:
            mask = ~mask
        if "box" in spec or "facing" in spec:
            c, fnrm, _ = M.frames()
            f = np.zeros(nf, bool)
            f[np.asarray(spec["faces"], int) if "faces" in spec else slice(None)] = True
            for k, (lo, hi) in spec.get("box", {}).items():
                f &= (c[:, "xyz".index(k)] >= (-np.inf if lo is None else lo)) & (c[:, "xyz".index(k)] <= (np.inf if hi is None else hi))
            if "facing" in spec:
                d = np.asarray(spec["facing"], float)
                f &= fnrm @ (d[:3] / np.linalg.norm(d[:3])) > np.cos(np.radians(d[3] if len(d) > 3 else 60))
            if not (f & mask).any():
                raise ValueError("no face lies in that box or faces that way")
            spec = dict(spec, faces=np.flatnonzero(f))
        kind = next((k for k in ("faces", "verts", "edges", "seams", "group", "attribute") if k in spec), None)
        el = None
        if kind == "faces":
            f = np.zeros(nf, bool)
            f[np.asarray(spec["faces"], int)] = True
            el = f & mask
        elif kind == "verts":
            el = set(int(v) for v in spec["verts"])
        elif kind == "group":
            g = self.obj.vertex_groups[spec["group"]].index
            el, kind = {v.index for v in self.obj.data.vertices if any(x.group == g and x.weight > 0 for x in v.groups)}, "verts"
        elif kind == "edges":
            el = {tuple(sorted(map(int, e))) for e in spec["edges"]}
        elif kind == "attribute":
            at = self.obj.data.attributes[spec["attribute"]]
            hit = [i for i, d in enumerate(at.data) if d.value]
            el, kind = ({tuple(sorted(self.obj.data.edges[i].vertices)) for i in hit}, "edges") if at.domain == "EDGE" else (set(hit), "verts")
        elif kind == "seams":
            el, kind = M.seam_edges(spec["seams"], mask), "edges"
        return mask, kind, el

    def select(self, spec="all", mesh=False):
        """mesh=True selects in the 3D view sense: only the named faces, as seam and projection tools expect."""
        mask, kind, el = self.resolve(spec)
        if mesh and kind == "faces":
            mask, kind, el = el, None, None
        bm = self.enter()
        bm.faces.ensure_lookup_table()
        L = bm.loops.layers.uv[self.uv_map]
        ts = bpy.context.scene.tool_settings
        ts.uv_select_mode = {"edges": "EDGE", "verts": "VERTEX"}.get(kind, "FACE")
        ts.mesh_select_mode = (False, False, True)
        for f in bm.faces:
            on = bool(mask[f.index])
            f.hide_set(False)
            f.select_set(on)
            full = on and (kind is None or (kind == "faces" and bool(el[f.index])))
            f.uv_select = full
            for l in f.loops:
                l.uv_select_vert = l.uv_select_edge = full
        if kind in ("edges", "verts", "faces"):
            key = lambda l: (l.vert.index, round(l[L].uv.x, 6), round(l[L].uv.y, 6))
            pts = set()
            act = [f for f in bm.faces if mask[f.index]]
            for f in act:
                for l in f.loops:
                    if kind == "edges" and tuple(sorted(v.index for v in l.edge.verts)) in el:
                        l.uv_select_edge = True
                        pts.add(key(l))
                        pts.add(key(l.link_loop_next))
                    elif (kind == "verts" and l.vert.index in el) or (kind == "faces" and l.uv_select_vert):
                        pts.add(key(l))
            for f in act:
                for l in f.loops:
                    if key(l) in pts:
                        l.uv_select_vert = True
            if kind == "verts":
                for f in act:
                    for l in f.loops:
                        l.uv_select_edge = l.uv_select_vert and l.link_loop_next.uv_select_vert
        bmesh.update_edit_mesh(self.obj.data)
        self._picked = True
        return int(mask.sum())

    def selected(self):
        """What a select_* tool picked: faces, islands, vertices."""
        bm = self.enter()
        fs = [f.index for f in bm.faces if f.select and f.uv_select]
        vs = sorted({l.vert.index for f in bm.faces if f.select for l in f.loops if l.uv_select_vert})
        ff = np.array(sorted({f.index for f in bm.faces if f.select and any(l.uv_select_vert for l in f.loops)}), int)
        M = self.mesh()
        return {"faces": fs, "verts": vs, "islands": sorted({int(i) for i in M.isl[ff]})}

    # ---- run ---------------------------------------------------------------
    def run(self, tool, select=None, cursor=(0.0, 0.0), pivot="BOUNDING_BOX_CENTER", view="FRONT", **opt):
        """Run one tool. Without `select` it uses the selection of the step before, or everything if there is none."""
        in3d = tool in ("seam", "seam_boundary", "unwrap_project")
        if tool in EXTRA:
            from . import extra
            return extra.run(self, tool, select, **opt)
        R = registry()
        if tool not in R:
            raise ValueError(f"no tool '{tool}'. Tools: {tools()}")
        st = dict(self.settings)
        props = R[tool].props()
        for k in list(opt):
            s = ALIAS.get(k, k)
            if k not in props and s in st:
                st[s] = opt.pop(k)
        if select is None and not self._picked:
            select = "all"
        if select is not None:
            self.select(select, mesh=in3d)
        self.enter()
        before, seams = self.get(), self.seams()
        ctx = host.context([self.obj], st, cursor, pivot, view, "VIEW_3D" if in3d else "IMAGE_EDITOR")
        host.CURRENT["ctx"] = ctx
        t = R[tool](ctx, **opt)
        res = t.go(ctx)
        s = ctx.scene.mio3uv
        out = {"tool": tool, "ok": res == {"FINISHED"}, "messages": [m for _, m in t.messages]}
        if tool == "texel_density_get":
            out["texel_density"] = s.texel_density
        if tool == "texel_density_coverage":
            out["coverage_percent"] = s.texel_density_percent
        if tool.startswith("select_"):
            out["selected"] = self.selected()
        out["moved_corners"] = int((np.abs(self.get() - before).max(1) > 1e-7).sum())
        out["seams_changed"] = int((self.seams() != seams).sum())
        return out

    def steps(self, items):
        log = []
        for n, it in enumerate(items):
            it = dict(it)
            name = it.pop("tool")
            it.pop("note", None)
            try:
                r = self.run(name, **it)
            except Exception as e:
                raise RuntimeError(f"step {n + 1} ({name}): {e}") from e
            log.append(r)
            print(f"[{n + 1}] {name}: {'ok' if r['ok'] else 'NOTHING DONE'} " + ", ".join(f"{k}={v}" for k, v in r.items() if k not in ("tool", "ok", "selected") and v not in ([], 0)), flush=True)
        return log

    def check(self, size=4096, raster=2048):
        """Numbers about the whole layout, for a texture `size` pixels wide."""
        from . import check
        return check.report(self.mesh(), size, raster)

    def preview(self, path, views=("front", "back"), **kw):
        """PNG: the UV sheet and the model side by side, islands in the same colour and number."""
        from . import preview
        return preview.save(self.mesh(), path, views, **kw)
