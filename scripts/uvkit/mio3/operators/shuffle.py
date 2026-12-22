# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2025 Mio (Mio3 UV 2.2.0, https://github.com/mio3io/mio3_uv)
# Modified 2026-12-23 for mio3-uv-agent: runs without add-on registration or a UV editor (see NOTICE.md).
import bpy
import random
from ..classes import Mio3UVOperator, UVIslandManager


class UV_OT_mio3_shuffle_island(Mio3UVOperator):
    bl_idname = "uv.mio3_shuffle_island"
    bl_label = "Shuffle"
    bl_description = "Shuffle Island"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        objects = self.get_selected_objects(context)

        use_uv_select_sync = context.tool_settings.use_uv_select_sync

        island_manager = UVIslandManager(objects, sync=use_uv_select_sync)

        islands = island_manager.islands
        selected_count = len(island_manager.islands)

        if selected_count == 2:
            island1 = islands[0]
            island2 = islands[1]
            island1_center = island1.center
            island2_center = island2.center
            island1.move(island2_center - island1_center)
            island2.move(island1_center - island2_center)
        elif selected_count > 2:
            original_centers = [island.center for island in islands]
            random.shuffle(original_centers)
            for island, new_center in zip(islands, original_centers):
                island.move(new_center - island.center)
        else:
            return {"CANCELLED"}

        island_manager.update_uvmeshes(True)

        return {"FINISHED"}
