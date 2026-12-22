# SPDX-License-Identifier: GPL-3.0-or-later
"""uvkit: UV tools for scripts and agents. Import inside Blender (headless or a live session).

    import uvkit
    uv = uvkit.UV(bpy.data.objects["Body"])
    uv.run("orient_world", select={"islands": [3, 4]}, axis="Z")
    print(uv.check())
"""
from .session import UV, tools, describe
