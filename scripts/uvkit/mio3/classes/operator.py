# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2025 Mio (Mio3 UV 2.2.0, https://github.com/mio3io/mio3_uv)
# Modified 2026-12-23 for mio3-uv-agent: a plain Python base class instead of bpy.types.Operator (see NOTICE.md).
import types
import bpy
import bmesh


def _event():
    return types.SimpleNamespace(shift=False, ctrl=False, alt=False, type="NONE", value="PRESS")


class Mio3UVOperator:
    """Reads the bpy.props annotations of the original class and turns them into checked attributes."""

    @classmethod
    def props(cls):
        out = {}
        for c in reversed(cls.__mro__):
            for k, v in c.__dict__.get("__annotations__", {}).items():
                if hasattr(v, "keywords"):
                    out[k] = (v.function.__name__, dict(v.keywords))
        return out

    @classmethod
    def enum_ids(cls, kw, ctx=None):
        items = kw.get("items") or []
        if callable(items):
            items = items(types.SimpleNamespace(align_uv="X", axis_uv="X"), ctx)
        return [(i[0], i[4] if len(i) > 4 else n) for n, i in enumerate(items) if i]

    def __init__(self, ctx, **given):
        put = lambda k, v: object.__setattr__(self, k, v)
        put("_given", set())
        put("_phase", "init")
        put("messages", [])
        spec = self.props()
        for k in given:
            if k not in spec:
                raise ValueError(f"{self.bl_idname}: no option '{k}'. Options: {sorted(spec)}")
        for k, (kind, kw) in spec.items():
            v = given.get(k, kw.get("default"))
            if kind == "EnumProperty":
                ids = self._ids(kw, ctx)
                if not isinstance(v, str):
                    v = next((a for a, n in ids if n == v), ids[0][0]) if k not in given else v
                if v not in [a for a, _ in ids]:
                    raise ValueError(f"{self.bl_idname}: {k}={v!r} is not one of {[a for a, _ in ids]}")
            elif kind == "FloatProperty":
                v = min(max(float(v or 0.0), kw.get("min", float("-inf"))), kw.get("max", float("inf")))
            elif kind == "IntProperty":
                v = min(max(int(v or 0), kw.get("min", -(2**31))), kw.get("max", 2**31))
            elif kind == "BoolProperty":
                v = bool(v)
            put(k, v)
        put("_given", set(given))

    def _ids(self, kw, ctx):
        items = kw.get("items") or []
        if callable(items):
            items = items(self, ctx)          # menus such as sort.alignment depend on options set before them
        return [(i[0], i[4] if len(i) > 4 else n) for n, i in enumerate(items) if i]

    def __setattr__(self, k, v):
        # invoke() guesses some options from the UI state. Options the caller gave win over that guess.
        if self._phase == "invoke" and k in self._given:
            return
        object.__setattr__(self, k, v)

    def go(self, ctx):
        """Same path as pressing the button: invoke when the tool has one, else execute."""
        run = type(self).execute
        def execute(c):
            object.__setattr__(self, "_phase", "execute")
            return run(self, c)
        object.__setattr__(self, "execute", execute)
        if not hasattr(type(self), "invoke"):
            return execute(ctx)
        object.__setattr__(self, "_phase", "invoke")
        return self.invoke(ctx, _event())

    def report(self, kind, text):
        self.messages.append((sorted(kind)[0], text))

    def cancel_operator(self, context=None):
        return {"CANCELLED"}

    def start_time(self): pass
    def end_time(self): pass

    @staticmethod
    def is_valid_object(obj):
        return obj is not None and obj.type == "MESH" and obj.mode == "EDIT"

    @staticmethod
    def get_selected_objects(context):
        return [o for o in context.objects_in_mode if o.type == "MESH"]

    def check_selected_face_objects(self, objects):
        for obj in objects:
            if bpy.context.tool_settings.use_uv_select_sync:
                if obj.data.total_face_sel > 0:
                    return True
            elif self.check_selected_uv(bmesh.from_edit_mesh(obj.data)):
                return True
        return False

    def check_selected_uv(self, bm):
        return any(f.select and f.uv_select for f in bm.faces)
