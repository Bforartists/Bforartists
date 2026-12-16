"""Probe: is the window crash on undo reproducible headless? convert (with undo push), undo, then update the dependency graph. Argument: variant."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
variant = args()[0]
bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "s12.blend"))
bpy.ops.ed.undo_push(message="init")
arm = bpy.data.objects["Rig"]
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='EDIT')
select_edit(arm, {b.name for b in arm.data.edit_bones}); bpy.ops.ed.undo_push(message="select")
bpy.context.view_layer.update()
if variant == "stay_object":
    pass
r = bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, action='CONVERT', units='COUNT', unit_count=3)
print("converted", r, arm.mode)
bpy.context.view_layer.update()       # evaluate once with the new bones, like the window does when it redraws
bpy.ops.ed.undo()
print("undone; now updating the depsgraph")
bpy.context.view_layer.update()
bpy.context.evaluated_depsgraph_get()
arm = bpy.data.objects["Rig"]
print("SURVIVED", arm.mode, len(arm.data.bones))
