# SPDX-License-Identifier: GPL-2.0-or-later
# does a global undo step taken in object mode work headless, and what does the current operator path leave
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "t_tool.py")).read().split("@section")[0])
FLAT_CASE[0] = True
T = open_case("simple", "flat_image")
rig = new_armature()
tool.activate(bpy.context); tool.sync(force=True)
print("RES push", bpy.ops.ed.undo_push(message="start"))
add(T, "spine"); add(T, "arm.L")
A.ADJ["replace_parents"] = True
print("RES apply", bpy.ops.bfa_rig.adjust_apply(parents='REPLACE'))
def state_():
    o = bpy.context.view_layer.objects.active
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    print("RES state mode", bpy.context.mode, "colls", [len(A.asset_colls(r)) for r in rigs], "bones", [len(r.data.edit_bones) if r.mode == 'EDIT' else len(r.data.bones) for r in rigs],
          "parented", sum(1 for o in bpy.data.objects if o.type == 'MESH' and o.parent_type == 'BONE'))
state_()
def resume():
    tool._resume()
print("RES undo", bpy.ops.ed.undo()); resume(); state_(); bpy.context.view_layer.update()
r = bpy.context.edit_object
print("RES groups", [len(o.vertex_groups) for o in bpy.data.objects if o.type == 'MESH'][:5])
with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):
    print("RES redo poll", bpy.ops.ed.redo.poll())
    if bpy.ops.ed.redo.poll():
        print(bpy.ops.ed.redo()); resume(); state_(); bpy.context.view_layer.update()
    print("RES undo2", bpy.ops.ed.undo()); resume(); state_(); bpy.context.view_layer.update()
    print("RES undo3", bpy.ops.ed.undo()); resume(); state_(); bpy.context.view_layer.update()
