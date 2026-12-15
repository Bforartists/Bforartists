# SPDX-License-Identifier: GPL-3.0-or-later
# Start-up of the #7325 live windows: Mantis enabled from the private repo folder (this process only), live helpers imported.
# The kit (bridge copy of bfa_rigging) is registered by the scripts that need it (with_kit=True).
import sys, os
sys.dont_write_bytecode = True      # Blender ignores PYTHONDONTWRITEBYTECODE: keep caches out of the add-on folders
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(W, "code")); sys.path.insert(0, os.path.join(W, "bridge"))
os.environ.setdefault("MANTIS_WORK", W.replace("\\", "/"))
import live_lib as L
import bpy
import mantis_boot


def boot(with_kit=False, builder=None):
    mantis_boot.enable(verbose=False)
    L.log("Mantis enabled; online access:", bpy.app.online_access, "| core", bpy.app.version_string)
    if with_kit:
        import bfa_rigging
        L.log("kit from", os.path.dirname(bfa_rigging.__file__))
        if "bforartists" in bpy.app.binary_path.lower():
            bfa_rigging.register()
        else:
            from bfa_rigging import drop, ops
            drop.register(); ops.register()
        if builder:
            bpy.context.window_manager.bfa_rig_builder = builder
    L.log("BOOT backend=", __import__("gpu").platform.backend_type_get(), "file", bpy.data.filepath)
