# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2025 Mio (Mio3 UV 2.2.0, https://github.com/mio3io/mio3_uv)
# Modified 2026-12-23 for mio3-uv-agent: runs without add-on registration or a UV editor (see NOTICE.md).
from .. import host
import bpy
from bpy.props import FloatProperty
from ..classes import Mio3UVOperator


class UV_OT_mio3_merge(Mio3UVOperator):
    bl_idname = "uv.mio3_merge"
    bl_label = "Merge"
    bl_description = "Selected UV vertices that are within a radius of each other are welded together"
    bl_options = {"REGISTER", "UNDO"}

    threshold: FloatProperty(
        name="Threshold",
        default=0.0001,
        min=0.0,
        step=0.01,
        precision=4
    )

    def execute(self, context):
        self.start_time()
        host.uvops.remove_doubles(threshold=self.threshold)
        self.end_time()
        return {"FINISHED"}
