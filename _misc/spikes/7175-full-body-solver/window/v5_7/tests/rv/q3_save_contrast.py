"""R55 (item 6): (a) does a Save leave the session marked unsaved (bpy.data.is_dirty) with the tool active; (b) Save As then Revert keeps the tool on.
bforartists -b <copy> --python q3_save.py -- <code dir> <kind> <out dir> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import r5
A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
G = r5.init(CODE, KIND, OUT, register=True); C, R, PW = G["C"], G["R"], G["PW"]
import os as _o
if _o.environ.get("NO_SAVE_POST"): bpy.app.handlers.save_post.remove(PW._save_post)
TOOL = [True]; PW.puppet_tool_now = lambda: TOOL[0]
res = dict(kind=KIND)
bpy.context.view_layer.objects.active = R.ob
if R.ob.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
bpy.ops.wm.save_mainfile(); res["dirty_after_plain_save_tool_not_synced"] = bpy.data.is_dirty
PW.tool_sync(); res["hidden_by_tool"] = [o.name for o in bpy.data.objects if o.get(PW.HID_KEY)]; res["dirty_after_tool_hides"] = bpy.data.is_dirty
bpy.ops.wm.save_mainfile(); res["dirty_right_after_save_with_tool_active"] = bpy.data.is_dirty
PW.tool_sync(); res["dirty_after_next_tick_rehide"] = bpy.data.is_dirty; res["hidden_again"] = [o.name for o in bpy.data.objects if o.get(PW.HID_KEY)]
# is it the hide_set or the property that marks the file dirty?
bpy.ops.wm.save_mainfile(); PW.tool_sync()
res["dirty_after_save_and_tick_no_change"] = bpy.data.is_dirty
# Save As, then Revert
p2 = os.path.join(os.environ.get("TEMP", OUT), "saveas_copy.blend"); bpy.ops.wm.save_as_mainfile(filepath=p2)
res["core_path_after_save_as_is_new_file"] = os.path.normcase(C.filepath) == os.path.normcase(bpy.data.filepath)
bpy.ops.wm.revert_mainfile()
res["tool_still_ready_after_save_as_then_revert"] = bool(PW.CORE.ready)
print(TAG, json.dumps(res, default=str), flush=True)
r5.dumpj("q3_save_contrast_%s_%s.json" % (KIND, TAG), res)
bpy.ops.wm.quit_blender()
