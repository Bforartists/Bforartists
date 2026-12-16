# SPDX-License-Identifier: GPL-2.0-or-later
"""Review of #7324: start-up of a live test window. The add-on is imported from the builder's work folder (read only), or review/code_patched when CODE=patched."""
import sys, os
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
W = os.path.dirname(R)
sys.path.insert(0, HERE)
import live_lib as L
import bpy
sys.path.insert(0, os.path.join(R, "code_patched") if os.environ.get("CODE") == "patched" else W)
import bfa_rigging
L.log("add-on loaded from", os.path.dirname(bfa_rigging.__file__))
bfa_rigging.register()
L.log("BOOT backend=", __import__("gpu").platform.backend_type_get(), "blender", bpy.app.version_string, "file", bpy.data.filepath)
