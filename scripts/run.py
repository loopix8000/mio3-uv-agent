# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs inside Blender. Normally started by uv.py; see `python uv.py --help`."""
import argparse
import json
import os
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy
import uvkit


def parser():
    p = argparse.ArgumentParser(prog="uv.py", description="UV editing for Blender meshes without any add-on or window.")
    p.add_argument("--object", help="mesh object name (default: the mesh with the most faces)")
    p.add_argument("--uv-map", help="UV map name (default: the active one, made if missing)")
    p.add_argument("--recipe", help="JSON file: a list of steps, or {settings, steps}")
    p.add_argument("--do", action="append", default=[], metavar="JSON", help='one step, e.g. \'{"tool":"orient_world","select":"all"}\'. Repeatable, runs after --recipe')
    p.add_argument("--script", metavar="FILE", help="Python file run after the steps, with `uv`, `uvkit`, `bpy` and `np` ready")
    p.add_argument("--near", action="append", default=[], metavar="X,Y,Z", help="print the vertices nearest to a world point. Repeatable")
    p.add_argument("--islands", action="store_true", help="print the island table")
    p.add_argument("--check", action="store_true", help="print the measurements (after the steps)")
    p.add_argument("--size", type=int, default=4096, help="texture size the check speaks in")
    p.add_argument("--preview", help="PNG with the UV sheet and the model")
    p.add_argument("--views", default="front,back", help="front,back,left,right,top,bottom")
    p.add_argument("--report", help="JSON file with the step log and the measurements")
    p.add_argument("--save", help="where to write the .blend. The input file is only replaced with --in-place")
    p.add_argument("--in-place", action="store_true", help="save over the input .blend")
    p.add_argument("--tools", action="store_true", help="list the tools")
    p.add_argument("--describe", metavar="TOOL", help="options of one tool")
    p.add_argument("--trace", action="store_true", help="show the full error")
    p.add_argument("--objects", action="store_true", help="list the mesh objects")
    return p


def main(argv):
    a = parser().parse_args(argv)
    show = lambda x: print(json.dumps(x, ensure_ascii=False, default=str), flush=True)
    if a.tools:
        for t in uvkit.tools():
            print(f"{t:24s}{uvkit.describe(t)['what'].strip().splitlines()[0]}")
        return
    if a.describe:
        d = uvkit.describe(a.describe)
        print(d["tool"], "-", d["what"])
        for k, v in d["options"].items():
            print(f"  {k} = {v['default']!r}" + "".join(f"  {q}: {v[q]}" for q in ("choices", "min", "max", "note") if v.get(q) not in (None, [], "")))
        return
    meshes = [o for o in bpy.context.view_layer.objects if o.type == "MESH"]
    if a.objects:
        for o in meshes:
            show({"name": o.name, "faces": len(o.data.polygons), "uv_maps": [u.name for u in o.data.uv_layers], "seams": sum(e.use_seam for e in o.data.edges), "modifiers": [m.type for m in o.modifiers], "hidden": not o.visible_get(), "users_of_mesh": o.data.users})
        if not (a.recipe or a.do or a.script or a.near or a.islands or a.check or a.preview or a.report or a.save or a.in_place):
            return
    if a.object:
        o = bpy.data.objects.get(a.object)
        if o is None:
            sys.exit(f"no object '{a.object}'. Meshes: {[m.name for m in meshes]}")
    else:
        o = max((m for m in meshes if m.visible_get()), key=lambda m: len(m.data.polygons), default=None)
        if o is None:
            sys.exit("no visible mesh in this file")
        print(f"object: {o.name}", flush=True)
    src = bpy.data.filepath
    if a.save and src and os.path.abspath(a.save) == os.path.abspath(src) and not a.in_place:
        sys.exit("--save names the input file. Use --in-place if replacing it is intended")
    uv = uvkit.UV(o, a.uv_map)
    steps = []
    if a.recipe:
        with open(a.recipe, encoding="utf8") as f:
            r = json.load(f)
        if isinstance(r, dict):
            unknown = set(r.get("settings", {})) - set(uv.settings)
            if unknown:
                sys.exit(f"unknown settings {sorted(unknown)}; use {sorted(uv.settings)}")
            uv.settings.update(r.get("settings", {}))
            r = r["steps"]
        steps += r
    steps += [json.loads(s) for s in a.do]
    try:
        log = uv.steps(steps)
    except Exception as e:
        if a.trace:
            raise
        sys.exit(f"stopped: {e}")
    if a.script:
        with open(a.script, encoding="utf8") as f:
            exec(compile(f.read(), a.script, "exec"), {"uv": uv, "uvkit": uvkit, "bpy": bpy, "np": numpy, "__name__": "__main__"})
    uv.leave()
    for v in a.near:
        for r in uv.near([float(x) for x in v.split(",")]):
            show(r)
    if a.islands:
        for r in uv.islands():
            show(r)
    out = {"object": o.name, "steps": log}
    if a.check or a.report:
        out["check"] = uv.check(a.size)
        if a.check:
            show(out["check"])
    if a.preview:
        print("preview:", uv.preview(os.path.abspath(a.preview), [v for v in a.views.split(",") if v]))
    if a.report:
        with open(a.report, "w", encoding="utf8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1, default=str)
    dst = os.path.abspath(a.save) if a.save else (src if a.in_place and src else None)
    if dst:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=dst, copy=True) if dst != src else bpy.ops.wm.save_mainfile()
        print("saved:", dst)
    elif steps or a.script:
        print("nothing saved (no --save): the steps ran on a copy in memory")
    if any(not r["ok"] for r in log):
        print("note: some steps changed nothing; look at the messages above")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
