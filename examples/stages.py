#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure what each part of a recipe adds: Blender alone, turned upright, everything.

    python examples/stages.py figure.blend recipes/figure.json

Plain Python, it starts Blender through scripts/uv.py three times. Nothing is saved.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SEAMS = ("mark_seam", "clear_seam", "open_tubes", "seam", "seam_boundary")
model, recipe = sys.argv[1:3]
with open(recipe, encoding="utf8") as f:
    steps = json.load(f)
steps = steps["steps"] if isinstance(steps, dict) else steps
seams = [s for s in steps if s["tool"] in SEAMS]
stages = {
    "Blender only": seams + [{"tool": "blender_unwrap"}, {"tool": "average_scale"}, {"tool": "pack"}],
    "Turned upright": [s for s in steps if s["tool"] != "relax_seam"],
    "Whole recipe": steps,
}
for name, st in stages.items():
    with tempfile.TemporaryDirectory() as d:
        r, rep = os.path.join(d, "r.json"), os.path.join(d, "c.json")
        with open(r, "w", encoding="utf8") as f:
            json.dump(st, f)
        p = subprocess.run([sys.executable, os.path.join(HERE, "..", "scripts", "uv.py"), model, "--recipe", r, "--report", rep], capture_output=True, text=True, encoding="utf-8")
        if p.returncode:
            sys.exit(p.stdout + p.stderr)
        with open(rep, encoding="utf8") as f:
            c = json.load(f)["check"]
    d = c["px_per_unit"]
    print(f"\n{name}: angle stretch {c['stretch_mean']}, density {100 * d['5%'] / d['50%']:.0f}..{100 * d['95%'] / d['50%']:.0f}% of the middle, overlap {c['overlap_px']} px, filled {c['coverage_percent']}%, mirror error {c.get('mirror_error_px', {}).get('mirrored_around_U_0.5')} px")
    for s in c.get("cut_bank_offset_px", []):
        print(f"  island {s['island']}: seam offset mean {s['mean']}, max {s['max']} px as it lies; {s['if_turned'][0]}, {s['if_turned'][1]} px at the best angle")
