"""NEGATIVE CONTROL (review of #7292): a one-file attempt at the crash, on the factory scene. It did NOT crash (plain Blender
5.4 alpha daily, one window run: Ctrl+Z gave 1 bone and no extra collection, Ctrl+Shift+Z survived).
The reproduction that DOES crash (Bforartists 0f4690e8647c and Blender daily 4fbd8b2332fd) needs the test file s12.blend
(armature with a bound mesh) and the undo steps that win_driver.py pushes before the call:
    run_win.ps1 -Scenario "npop-min:obj,collonly:POSE:POSE" -Reps 1      (operator of min_ops.py, no add-on)
i.e. select the rig (undo push), Pose Mode (push), select all (push), active bone (push), then the operator of min_ops.py with
flags obj,collonly called through bpy.ops WITHOUT undo push, then real Ctrl+Z, then real Ctrl+Shift+Z: crash in
read_undo_tag_all_noundo_ids -> scene_foreach_id -> collection_foreach_id. Making this one file is left open.

Run: blender --factory-startup --enable-event-simulate --python repro_unpushed_undo_crash.py"""
import bpy

class REPRO_OT_add_bone_and_collection(bpy.types.Operator):
    bl_idname = "armature.repro_add_bone_and_collection"
    bl_label = "Repro Add Bone And Collection"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        ob = context.object
        bpy.ops.object.mode_set(mode='EDIT')
        eb = ob.data.edit_bones.new("Extra")
        eb.head, eb.tail = (0.0, 0.0, 1.0), (0.0, 0.0, 1.5)
        bpy.ops.object.mode_set(mode='OBJECT')
        context.scene.collection.children.link(bpy.data.collections.new("Extra Collection"))
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.object.mode_set(mode='POSE')
        return {'FINISHED'}


bpy.utils.register_class(REPRO_OT_add_bone_and_collection)


def ctx():
    win = bpy.context.window_manager.windows[0]
    area = [a for a in win.screen.areas if a.type == 'VIEW_3D'][0]
    region = [r for r in area.regions if r.type == 'WINDOW'][0]
    return win, area, region


def key(k, shift=False):
    win, area, region = ctx()
    x, y = region.x + region.width // 2, region.y + region.height // 2
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    win.event_simulate(type=k, value='PRESS', x=x, y=y, ctrl=True, shift=shift)
    win.event_simulate(type=k, value='RELEASE', x=x, y=y, ctrl=True, shift=shift)


def steps():
    win, area, region = ctx()
    key('ESC')                                  # close the splash
    yield 0.5
    with bpy.context.temp_override(window=win, area=area, region=region):
        bpy.ops.object.armature_add('EXEC_DEFAULT', True)
        bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='POSE')
    yield 0.5
    with bpy.context.temp_override(window=win, area=area, region=region):
        bpy.ops.armature.repro_add_bone_and_collection()          # default: no undo push
    print("bones after the operator:", len(bpy.context.object.data.bones), flush=True)
    yield 0.8
    key('Z')
    yield 1.0
    print("bones after Ctrl+Z:", len(bpy.context.object.data.bones), "collections:", [c.name for c in bpy.data.collections], flush=True)
    key('Z', shift=True)
    yield 1.0
    print("survived Ctrl+Shift+Z", flush=True)
    bpy.ops.wm.quit_blender()


gen = steps()


def tick():
    try:
        return next(gen)
    except StopIteration:
        return None


bpy.app.timers.register(tick, first_interval=1.5)
