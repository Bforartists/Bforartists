"""v5.5 tests C, D, E (headless): open another file -> tool off and nothing unhidden by name; save while active -> file written visible, hidden again after; revert + undo -> pins follow;
default pins (launch key default_pins) on the quadruped. bforartists -b --factory-startup <rigify.blend> --python t_misc.py -- <code dir> <out dir> <quadruped.blend> <quadruped map.json>"""
import sys, os, json, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import rv_common as RC
A = sys.argv[sys.argv.index("--") + 1:]
CODE, OUT, QBLEND, QMAP = A[:4]
G = RC.init(CODE, "rigify", OUT); C, R, S, J, PW = G["C"], G["R"], G["S"], G["J"], G["PW"]
PW.register(G["MAP"], os.environ["TEMP"]); R = C.R; S = R.S; G["R"] = R; G["S"] = S
R.reset_pose("fk"); R.vl.update(); C.init_snap = C.snap_all(); C.save_pins(); bpy.ops.ed.undo_push(message="ready")
TOOL = [True]; PW.puppet_tool_now = lambda: TOOL[0]
res = {}
def hid(): return {o.name: bool(o.hide_get()) for o in bpy.data.objects if o.type == 'ARMATURE'}
PW.tool_sync(); res["tool_active"] = hid()
# save while active
tmp = os.path.join(OUT, "t_misc_saved.blend"); bpy.ops.wm.save_as_mainfile(filepath=tmp, copy=True)
res["right_after_save_state_in_session"] = hid(); PW.tool_sync(); res["after_next_timer_tick"] = hid()
sp = [sp.overlay.show_bones for sp in PW._spaces()]; res["overlay_show_bones_after_tick"] = sp
# what the saved file holds
bpy.ops.wm.open_mainfile(filepath=tmp); res["saved_file_armatures_hidden"] = hid(); res["core_ready_after_open_same_path_other_file"] = bool(C.ready)
# open another file: tool switches itself off, nothing hidden/unhidden by name
shutil.copy(QBLEND, os.path.join(OUT, "t_misc_quad.blend")); other = os.path.join(OUT, "t_misc_quad.blend")
# set up again on the rigify file then open the quadruped file
bpy.ops.wm.open_mainfile(filepath=os.path.join(os.path.dirname(OUT), "rigs", "rigify__biped_light.blend"))
G = RC.init(CODE, "rigify", OUT); C, R, S, J, PW = G["C"], G["R"], G["S"], G["J"], G["PW"]
PW.register(G["MAP"], os.environ["TEMP"]); R = C.R; S = R.S; G["R"] = R; G["S"] = S; PW.puppet_tool_now = lambda: True
PW.tool_sync(); names_before = hid()
bpy.ops.wm.open_mainfile(filepath=other)
res["open_other_file"] = dict(core_ready=bool(C.ready), armatures_hidden=hid(), flagged=[o.name for o in bpy.data.objects if o.get(PW.HID_KEY)], timer_runs_without_error=None)
try: PW._watch(); res["open_other_file"]["timer_runs_without_error"] = True
except Exception as e: res["open_other_file"]["timer_runs_without_error"] = repr(e)
# default pins on the quadruped
bpy.ops.wm.open_mainfile(filepath=QBLEND)
PW.unregister(); PW.register(QMAP, os.environ["TEMP"]); C = PW.CORE; R = C.R
res["quad_pins_before"] = sorted(C.pins); res["quad_default_pins_applied"] = C.apply_default_pins(); res["quad_map_default_parts"] = R.map["pins"]["default"]
res["register_twice_ok"] = True
try: PW.register(QMAP, os.environ["TEMP"]); PW.register(QMAP, os.environ["TEMP"])
except Exception as e: res["register_twice_ok"] = repr(e)
res["handler_counts"] = {n: sum(1 for f in l if getattr(f, "__module__", "") == "puppet_window") for n, l in (("undo_post", bpy.app.handlers.undo_post), ("redo_post", bpy.app.handlers.redo_post), ("save_pre", bpy.app.handlers.save_pre), ("load_post", bpy.app.handlers.load_post), ("frame_change_post", bpy.app.handlers.frame_change_post), ("depsgraph_update_post", bpy.app.handlers.depsgraph_update_post))}
PW.unregister(); res["timer_after_unregister"] = bpy.app.timers.is_registered(PW._watch); res["handler_counts_after_unregister"] = sum(1 for l in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post, bpy.app.handlers.save_pre, bpy.app.handlers.load_post, bpy.app.handlers.frame_change_post, bpy.app.handlers.depsgraph_update_post) for f in l if getattr(f, "__module__", "") == "puppet_window")
print("TMISC", json.dumps(res, default=str)); RC.dumpj("misc.json", res); bpy.ops.wm.quit_blender()
