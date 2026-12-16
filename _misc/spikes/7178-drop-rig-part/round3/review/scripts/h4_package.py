# SPDX-License-Identifier: GPL-2.0-or-later
"""Review headless H4: package checks. GPU modules at import, register/unregister twice (direct and through addon_utils), the shelf
wrap restore, the object shelf's asset_poll with a part, the pose library shelf wrapped or not depending on the enable order."""
import sys as _s; _s.dont_write_bytecode = True  # Blender ignores PYTHONDONTWRITEBYTECODE: never write caches into the add-on folder
import bpy, sys, os, json, importlib
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.dirname(R)
sys.path.insert(0, os.environ.get("REVIEW_ADDON_ROOT") or W)
out = {}
gpu_before = {m for m in sys.modules if m == "gpu" or m.startswith("gpu.") or m.startswith("gpu_extras")}
import bfa_rigging
gpu_after = {m for m in sys.modules if m == "gpu" or m.startswith("gpu.") or m.startswith("gpu_extras")}
out["gpu_modules_imported_by_the_package"] = sorted(gpu_after - gpu_before)
import addon_utils
out["pose_library_enabled_at_start"] = addon_utils.check("pose_library")
OBJ = bpy.types.VIEW3D_AST_object


def ident():
    pl = getattr(bpy.types, "VIEW3D_AST_pose_library", None)
    return dict(obj_poll=OBJ.__dict__["poll"].__func__.__qualname__, obj_asset_poll=OBJ.__dict__["asset_poll"].__func__.__qualname__,
                pose_poll=(pl.__dict__["poll"].__func__.__qualname__ if pl is not None and "poll" in pl.__dict__ else None))


class Tag:
    def __init__(self, n): self.name = n


class Meta:
    def __init__(self, tags): self.tags = [Tag(t) for t in tags]


class FakeAsset:
    def __init__(self, tags, id_type="OBJECT"): self.metadata = Meta(tags); self.id_type = id_type


out["original"] = ident()
cycles = []
for k in range(2):
    bfa_rigging.register()
    reg = ident()
    wm = bpy.context.window_manager
    part, plain = FakeAsset(["bfa_rig_part"]), FakeAsset([])
    reg["object_shelf_accepts_part"] = OBJ.asset_poll(part)
    reg["object_shelf_accepts_plain_object"] = OBJ.asset_poll(plain)
    wm.bfa_rig_kit = True
    reg["object_poll_kit_on"] = OBJ.poll(bpy.context)
    wm.bfa_rig_kit = False
    reg["object_poll_kit_off"] = OBJ.poll(bpy.context)
    reg["libraries"] = [l.name for l in bpy.context.preferences.filepaths.asset_libraries]
    bfa_rigging.unregister()
    un = ident()
    un["libraries"] = [l.name for l in bpy.context.preferences.filepaths.asset_libraries]
    un["kit_prop_left"] = hasattr(bpy.types.WindowManager, "bfa_rig_kit")
    cycles.append(dict(registered=reg, unregistered=un))
out["direct_cycles"] = cycles
# through addon_utils (the way Preferences enables an add-on), twice
au = []
for k in range(2):
    m = addon_utils.enable("bfa_rigging", default_set=False, persistent=False)
    a = dict(enabled=m is not None, wrapped=ident())
    addon_utils.disable("bfa_rigging", default_set=False)
    a["after_disable"] = ident()
    au.append(a)
out["addon_utils_cycles"] = au
# enable order: our add-on first, then the pose library (disable it first if it is on)
if addon_utils.check("pose_library")[1]:
    addon_utils.disable("pose_library", default_set=False)
bfa_rigging.register()
addon_utils.enable("pose_library", default_set=False)
out["pose_library_enabled_after_ours"] = ident()
bfa_rigging.unregister()
addon_utils.disable("pose_library", default_set=False)
out["after_both_off"] = ident()
json.dump(out, open(os.path.join(R, "results", "h4_package.json"), "w"), indent=1, default=str)
print("H4", json.dumps(out, indent=1, default=str))
