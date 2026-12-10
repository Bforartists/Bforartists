"""R6 file: save with the add-on on (Take over on, a fill in flight, a bake), reload WITH the add-on, then (phase 2, new process) open WITHOUT it.
phase 1: bforartists -b --factory-startup --python r6_file.py -- save
phase 2: bforartists -b --factory-startup <saved> --python r6_file.py -- plain"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
mode = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "save"
SAVED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tmp", "r6_saved.blend")
if mode == "plain":
    import bpy, json
    out = {}
    out["scenes"] = [s.name for s in bpy.data.scenes]
    wm = bpy.data.window_managers[0]
    out["wm_idprops"] = list(wm.keys())
    out["object_idprops"] = {o.name: list(o.keys()) for o in bpy.data.objects if o.keys()}
    out["scene_idprops"] = {s.name: list(s.keys()) for s in bpy.data.scenes if s.keys()}
    H = bpy.app.handlers
    out["handlers"] = {n: [getattr(f, "__name__", str(f)) for f in getattr(H, n)] for n in ("depsgraph_update_post", "frame_change_post", "save_pre", "load_post", "undo_post")}
    A = bpy.data.objects["ArmA"]
    out["baked_bone_paths"] = {pb.name: (pb.motion_path.frame_start, pb.motion_path.frame_end, len(pb.motion_path.points)) for pb in A.pose.bones if pb.motion_path}
    out["baked_object_paths"] = {o.name: len(o.motion_path.points) for o in bpy.data.objects if o.motion_path}
    out["overlay_show_motion_paths"] = {s.name: [sp.overlay.show_motion_paths for a in s.areas if a.type == 'VIEW_3D' for sp in a.spaces if sp.type == 'VIEW_3D'] for s in bpy.data.screens}
    out["users_scene_ArmA"] = len(A.users_scene)
    print("PLAIN", json.dumps(out))
    with open(os.path.join(os.path.dirname(SAVED), "..", "out", "r6_file_plain.json"), "w") as f:
        json.dump(out, f, indent=1)
    sys.exit(0)

from rcommon import *
import scene_dep
rep = Rep("r6_file")
S = scene_dep.build()
sc = bpy.context.scene
A = S["A"]
MV.register()
pg = bpy.context.window_manager.motion_view
RT = R.RT
RT.setup(R.CfgView(pg, RT), sc)
bpy.ops.object.mode_set(mode='POSE')
for pb in A.pose.bones:
    pb.select = pb.name in ("hand", "root")
pg.use_blender_settings = False; pg.path_type = 'RANGE'; pg.frame_start, pg.frame_end = 1, 40
pg.take_over = True
pg.enabled = True
rep("enabled: RT.active, inventory", dict(active=RT.active, inv=R.handler_inventory()))
spaces = [sp for s in bpy.data.screens for a in s.areas if a.type == 'VIEW_3D' for sp in a.spaces if sp.type == 'VIEW_3D']
rep("take over applied: show_motion_paths per 3D view space (file-wide)", [sp.overlay.show_motion_paths for sp in spaces])
RT.tick()
rep("after one tick: hidden scene alive? pending", dict(scenes=[s.name for s in bpy.data.scenes], pending=len(RT.cache.pending())))
# leave a fill in flight
RT.cache.fill_slice(0.0001)
rep("fill in flight: scenes", [s.name for s in bpy.data.scenes])
bpy.ops.motion_view.bake_blender()
rep("after bake: mode, scenes", dict(mode=A.mode, scenes=[s.name for s in bpy.data.scenes]))
RT.cache.fill_slice(0.0001)
bpy.ops.wm.save_as_mainfile(filepath=SAVED)
rep("after save: scenes in session, take over re-applied", dict(scenes=[s.name for s in bpy.data.scenes], show=[sp.overlay.show_motion_paths for sp in spaces], active=RT.active))
# reload WITH the add-on on
bpy.ops.wm.open_mainfile(filepath=SAVED)
pg2 = bpy.context.window_manager.motion_view
rep("reload with the add-on: property enabled / RT.active / inventory / scenes", dict(enabled=pg2.enabled, take_over=pg2.take_over, rt_active=RT.active, rt_cache=RT.cache is not None,
    inv=R.handler_inventory(), scenes=[s.name for s in bpy.data.scenes], same_wm=(pg2 == pg)))
# can the user switch on again cleanly?
pg2.enabled = False; pg2.enabled = True
RT.tick()
rep("toggle off/on after reload", dict(active=RT.active, specs=[s.label for s in RT.specs], inv=R.handler_inventory()))
pg2.enabled = False
MV.unregister()
rep("after unregister: inventory, scenes, wm attr", dict(inv=R.handler_inventory(), scenes=[s.name for s in bpy.data.scenes], has_attr=hasattr(bpy.types.WindowManager, "motion_view")))
rep.save()
