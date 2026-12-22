#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Start Blender without a window and run uvkit on a file.

    python uv.py model.blend --islands --check --preview look.png
    python uv.py model.blend --recipe steps.json --save out.blend --check
    python uv.py model.fbx --do '{"tool": "blender_unwrap"}' --save out.blend
    python uv.py --tools            python uv.py --describe sort            python uv.py --blender   (where Blender is)

Blender 5.0 or later is found through $BLENDER_BIN, PATH or the usual install folders. It starts with factory settings
and a throwaway user folder, so the user's preferences and add-ons are neither used nor touched.
"""
import glob
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OPEN = {".obj": "wm.obj_import", ".ply": "wm.ply_import", ".stl": "wm.stl_import", ".fbx": "wm.fbx_import", ".glb": "import_scene.gltf", ".gltf": "import_scene.gltf"}


def find_blender():
    if os.environ.get("BLENDER_BIN"):
        return os.environ["BLENDER_BIN"]
    w = shutil.which("blender")
    if w:
        return w
    pf = [os.environ.get(k) for k in ("ProgramFiles", "ProgramFiles(x86)") if os.environ.get(k)]
    c = [g for p in pf for g in glob.glob(os.path.join(p, "Blender Foundation", "Blender *", "blender.exe")) + glob.glob(os.path.join(p, "Steam", "steamapps", "common", "Blender", "blender.exe"))]
    c += glob.glob("/Applications/Blender*.app/Contents/MacOS/Blender") + glob.glob(os.path.expanduser("~/.steam/steam/steamapps/common/Blender/blender"))
    if not c:
        sys.exit("Blender was not found. Set BLENDER_BIN to its path.")
    return sorted(c)[-1]


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        argv = ["--help"]
    if argv[0] == "--blender":
        return print(find_blender())
    src = None if argv[0].startswith("-") else argv.pop(0)
    cmd = [find_blender(), "-b"]
    ext = os.path.splitext(src)[1].lower() if src else ""
    if src and not os.path.isfile(src):
        sys.exit(f"no file {src}")
    if ext == ".blend":
        cmd.append(os.path.abspath(src))
    elif src and ext not in OPEN:
        sys.exit(f"cannot read {ext}; use .blend or one of {sorted(OPEN)}")
    cmd += ["--factory-startup", "--disable-autoexec", "--python-exit-code", "1"]
    if src and ext != ".blend":
        cmd += ["--python-expr", f"import bpy; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.{OPEN[ext]}(filepath={os.path.abspath(src)!r})"]
    cmd += ["--python", os.path.join(HERE, "run.py"), "--", *argv]
    with tempfile.TemporaryDirectory(prefix="uvkit_") as tmp:
        env = dict(os.environ, BLENDER_USER_RESOURCES=tmp, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
        p = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
        skip = ("Blender 5", "Blender quit", "Read blend", "Saved \"", "Info: Saved")
        for line in p.stdout:
            if line.strip() and not line.startswith(skip) and " | Read blend" not in line:
                sys.stdout.write(line)
                sys.stdout.flush()
        code = p.wait()
    if code:
        sys.exit(code)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1:])
