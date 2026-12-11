# SPDX-License-Identifier: GPL-2.0-or-later
"""Start-up of a live test window: enables the add-on from the work folder. Imported by the live test scripts."""
import sys, os
sys.dont_write_bytecode = True      # Blender ignores PYTHONDONTWRITEBYTECODE: keep caches out of the add-on folder
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import live_lib as L
import bpy
if os.environ.get("BFA_RIG_BASE"):          # round 4: run the same test against round 3's add-on (a copy in baseline_v3) to reproduce a problem before the fix
    sys.path.insert(0, os.environ["BFA_RIG_BASE"])
    L.log("BASELINE add-on from", os.environ["BFA_RIG_BASE"])
import bfa_rigging
L.log("add-on loaded from", os.path.dirname(bfa_rigging.__file__))
bfa_rigging.register()
L.log("BOOT backend=", __import__("gpu").platform.backend_type_get(), "blender", bpy.app.version_string, "file", bpy.data.filepath)
