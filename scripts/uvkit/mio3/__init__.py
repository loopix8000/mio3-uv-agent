# SPDX-License-Identifier: GPL-3.0-or-later
# Mio3 UV 2.2.0 tools as plain functions. See NOTICE.md.
import importlib
_R = {}
_MODS = "align align_edge align_seam body_preset circle distribute gridify merge mirror normalize offset orient pin rectify relax rotate seam select shuffle sort stack stitch straight stretch symmetrize symmetrize_snap texel unfoldify unwrap unwrap_mirrored unwrap_project".split()


def registry():
    """name -> tool class. Names are the original ones without the 'uv.mio3_' prefix."""
    if not _R:
        for m in _MODS:
            mod = importlib.import_module(f".operators.{m}", __package__)
            for c in vars(mod).values():
                if isinstance(c, type) and str(getattr(c, "bl_idname", "")).startswith("uv.mio3_"):
                    _R[c.bl_idname[8:]] = c
    return _R
