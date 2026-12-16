# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live probe R8: why is the shelf empty after unregister / register? Refresh poll, refresh, library switch. -- <backend> <tag>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rlive as L
import bpy


def shelf_ctx():
    a = L.area3d(); r = L.region(a, 'ASSET_SHELF')
    return bpy.context.temp_override(window=L.win(), area=a, region=r)


def test():
    B = L.boot()
    wm = bpy.context.window_manager
    yield L.sleep(1.0)
    wm.bfa_rig_kit = True
    yield L.sleep(2.0)
    info = {}
    with shelf_ctx():
        sh = bpy.context.asset_shelf
        info["before_lib"] = getattr(sh, "asset_library_reference", None)
    B.unregister(); yield L.sleep(1.0)
    B.register(); yield L.sleep(1.0)
    wm.bfa_rig_kit = False; yield L.sleep(0.3); wm.bfa_rig_kit = True; yield L.sleep(2.0)
    L.shot("01_after_reregister")
    with shelf_ctx():
        sh = bpy.context.asset_shelf
        info["after_lib"] = getattr(sh, "asset_library_reference", None)
        info["shelf"] = sh.bl_idname if sh else None
        info["refresh_poll"] = bpy.ops.asset.library_refresh.poll()
        try:
            info["refresh"] = list(bpy.ops.asset.library_refresh())
        except Exception as ex:
            info["refresh"] = repr(ex)
    yield L.sleep(2.5)
    L.redraw(); yield L.sleep(0.5)
    L.shot("02_after_refresh")
    with shelf_ctx():
        sh = bpy.context.asset_shelf
        try:
            items = [i.identifier for i in sh.bl_rna.properties["asset_library_reference"].enum_items]
        except Exception as ex:
            items = repr(ex)
        info["lib_items"] = items
        try:
            sh.asset_library_reference = "Rig Kit Parts" if "Rig Kit Parts" in items else items[-1]
            info["switched_to"] = sh.asset_library_reference
        except Exception as ex:
            info["switch_error"] = repr(ex)
    yield L.sleep(2.5)
    L.redraw(); yield L.sleep(0.5)
    L.shot("03_after_library_switch")
    with shelf_ctx():
        sh = bpy.context.asset_shelf
        try:
            sh.asset_library_reference = "ALL"
        except Exception as ex:
            info["switch_back_error"] = repr(ex)
    yield L.sleep(2.5)
    L.redraw(); yield L.sleep(0.5)
    L.shot("04_back_to_all")
    L.note("info", info)


L.run(test)
