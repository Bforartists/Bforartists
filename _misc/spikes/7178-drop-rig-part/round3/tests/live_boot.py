# SPDX-License-Identifier: GPL-2.0-or-later
"""Start-up of a live test window: enables the add-on from the work folder. Imported by the live test scripts."""
import sys, os
sys.dont_write_bytecode = True      # Blender ignores PYTHONDONTWRITEBYTECODE: keep caches out of the add-on folder
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import live_lib as L
import bpy
import bfa_rigging
bfa_rigging.register()
L.log("BOOT backend=", __import__("gpu").platform.backend_type_get(), "blender", bpy.app.version_string, "file", bpy.data.filepath)
