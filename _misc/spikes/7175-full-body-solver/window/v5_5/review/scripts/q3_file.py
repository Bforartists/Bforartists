"""Q3 (fixes C, D): revert / open, register twice, unregister, meta-rig visibility after undo and after save while active, plus blind cases:
Save As then Revert, open another file then the first one again, saved file opened fresh (hidden flags, pins property), dirty flag after a save while active.
bforartists -b <copy of rigify> --python q3_file.py -- <code dir> <out dir> <other blend> <stage: main|savedcheck> [saved file]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]
CODE, OUT, OTHER, STAGE = A[0], A[1], A[2], A[3]
os.makedirs(OUT, exist_ok=True); res = dict(stage=STAGE)
def arm_hidden(): return {o.name: bool(o.hide_get()) for o in bpy.data.objects if o.type == 'ARMATURE'}
def hidkeys(): return sorted(o.name for o in bpy.data.objects if o.get("_puppet_hid"))
def handlers(PW): return dict(undo=sum(1 for f in bpy.app.handlers.undo_post if getattr(f, "__name__", "") == "_after_undo"), redo=sum(1 for f in bpy.app.handlers.redo_post if getattr(f, "__name__", "") == "_after_undo"),
                              load=sum(1 for f in bpy.app.handlers.load_post if getattr(f, "__name__", "") == "_load_post"), save=sum(1 for f in bpy.app.handlers.save_pre if getattr(f, "__name__", "") == "_save_pre"),
                              dg=sum(1 for f in bpy.app.handlers.depsgraph_update_post if getattr(f, "__name__", "") == "_depsgraph"), timer=bpy.app.timers.is_registered(PW._watch), ready=PW.CORE.ready)

if STAGE == "savedcheck":
    res["file"] = bpy.data.filepath; res["armatures_hidden"] = arm_hidden(); res["hid_keys"] = hidkeys()
    res["pins_props"] = {o.name: len(o["_puppet_pins_v55"]) for o in bpy.data.objects if o.get("_puppet_pins_v55") is not None}
    json.dump(res, open(os.path.join(OUT, "q3_savedcheck.json"), "w"), indent=1); print(json.dumps(res)); bpy.ops.wm.quit_blender(); raise SystemExit

import r5
G = r5.init(CODE, "rigify", OUT, register=True); C, R, S, J, PW = G["C"], G["R"], G["S"], G["J"], G["PW"]
TOOL = [True]; PW.puppet_tool_now = lambda: TOOL[0]
bpy.ops.ed.undo_push(message="Puppet ready")
MAPF = G["MAP"]; TMP = os.environ.get("TEMP", OUT); FILE0 = bpy.data.filepath
res["register_1"] = handlers(PW)
# --- register twice / unregister / register again
PW.register(MAPF, TMP); res["register_2"] = handlers(PW)
PW.unregister(); res["after_unregister"] = handlers(PW)
PW.register(MAPF, TMP); R = C.R; S = R.S; r5.G.update(C=C, R=R, S=S); R.reset_pose("fk"); R.vl.update(); C.init_snap = C.snap_all(); C.save_pins(); bpy.ops.ed.undo_push(message="Puppet ready 2"); res["register_3"] = handlers(PW)
# --- meta-rig: hidden while active, undo with the tool left, undo with the tool active
PW.tool_sync(); res["active_hidden"] = arm_hidden(); res["active_hidkeys"] = hidkeys()
r5.drag(J["hand_R"], r5.vec("up", 0.1), n=6); bpy.ops.ed.undo_push(message="drag A")
TOOL[0] = False; PW.tool_sync(); res["left_tool"] = arm_hidden()
bpy.ops.ed.undo(); PW.tool_sync(); res["left_tool_then_undo"] = arm_hidden(); res["left_tool_then_undo_hidkeys"] = hidkeys()
bpy.ops.ed.redo(); PW.tool_sync(); res["left_tool_then_redo"] = arm_hidden()
TOOL[0] = True; PW.tool_sync(); res["back_in_tool"] = arm_hidden()
bpy.ops.ed.undo(); bpy.ops.ed.undo(); PW.tool_sync(); res["active_then_2_undo"] = arm_hidden()
bpy.ops.ed.redo(); bpy.ops.ed.redo(); PW.tool_sync()
# --- save while active: what is written, is the session dirty afterwards, is it hidden again
C.toggle(J["foot_L"], "PIN_LOC"); C.toggle(J["foot_R"], "PIN_LOC"); bpy.ops.ed.undo_push(message="pins")
fp = os.path.join(OUT, "q3_saved_active.blend"); bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
res["after_save_copy_session"] = dict(hidden=arm_hidden(), hidkeys=hidkeys(), dirty=bpy.data.is_dirty); PW.tool_sync(); res["after_save_copy_tick"] = dict(hidden=arm_hidden(), dirty=bpy.data.is_dirty)
bpy.ops.wm.save_mainfile(); res["after_plain_save"] = dict(hidden=arm_hidden(), dirty=bpy.data.is_dirty); PW.tool_sync(); res["after_plain_save_tick"] = dict(hidden=arm_hidden(), dirty=bpy.data.is_dirty)
# --- revert (same file): handlers, pins from the file, undo follows
bpy.ops.wm.revert_mainfile(); R.rebind(); res["after_revert"] = dict(handlers(PW), pins=sorted(C.pins), hidden=arm_hidden(), hidkeys=hidkeys())
PW.tool_sync(); C.toggle(J["hand_L"], "PIN_LOC"); bpy.ops.ed.undo_push(message="pin hand")
r5.drag(J["hand_L"], r5.vec("fwd", 0.12), n=6); bpy.ops.ed.undo_push(message="drag hand")
bpy.ops.ed.undo(); R.rebind(); P = r5.rigP_world(); st = C.pins.get(J["hand_L"])
res["revert_then_drag_undo_pin_vs_rig_mm"] = float(np.linalg.norm(R.to_world(st["loc"]) - P[S.idx[J["hand_L"]]]) * 1e3) if st else None
# --- blind: Save As to a new path, then Revert
fp2 = os.path.join(OUT, "q3_saveas.blend"); bpy.ops.wm.save_as_mainfile(filepath=fp2); res["saveas_path"] = bpy.data.filepath
bpy.ops.wm.revert_mainfile(); res["saveas_then_revert"] = dict(handlers(PW), filepath=bpy.data.filepath, core_filepath=C.filepath)
# --- open another file, then the first one again
bpy.ops.wm.open_mainfile(filepath=OTHER); res["other_file"] = dict(handlers(PW), hidden=arm_hidden(), hidkeys=hidkeys())
PW.tool_sync(); res["other_file_tick"] = dict(hidden=arm_hidden())
bpy.ops.wm.open_mainfile(filepath=fp2); res["back_to_first"] = dict(handlers(PW), hidden=arm_hidden(), note="ready False means the tool stays off in the first file until the launcher is run again")
try:
    PW.register(MAPF, TMP); res["register_after_reopen"] = handlers(PW)
except Exception as e: res["register_after_reopen"] = repr(e)
json.dump(res, open(os.path.join(OUT, "q3_main.json"), "w"), indent=1, default=str); print(json.dumps(res, indent=1, default=str))
bpy.ops.wm.quit_blender()
