# Weights Test (issue #7356): the test characters, built on the fly from the bench's case code.
# Must never: open (and so replace) the artist's file, run a script of a rig file, or save anything.
import json
import os

import bpy

from . import common as C

COLLECTION = "Weights Test Character"
CLOTHES = ("hair", "shirt", "shoes", "trousers", "shell")


def listed():
    with open(os.path.join(C.HERE, "test_cases.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _ids():
    out = set()
    for name in dir(bpy.data):
        value = getattr(bpy.data, name)
        if isinstance(value, bpy.types.bpy_prop_collection):
            out.update(i for i in value if isinstance(i, bpy.types.ID))
    return out


def _load(name):
    """The bench's case data. Its own loader opens the rig file; here the objects are appended instead,
    read, and removed again, so the artist's scene stays open and untouched."""
    b = C.bench()
    skeleton, cases = b["skeleton"], b["cases"]
    before = _ids()

    def open_rig(subject):
        with bpy.data.libraries.load(skeleton.rig_path(subject), link=False) as (source, target):
            target.objects = [n for n in source.objects if n.startswith(("RIG ", "RGF "))]
        objs = [o for o in target.objects if o]
        for o in objs:
            bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.update()
        rig = next(o for o in objs if o.type == 'ARMATURE' and o.name.startswith('RIG '))
        meshes = sorted((o for o in objs if o.type == 'MESH' and o.name.startswith('RGF ')), key=lambda o: o.name)
        return rig, meshes

    original = skeleton.open_rig
    skeleton.open_rig = open_rig
    try:
        return cases.load(name)
    finally:
        skeleton.open_rig = original
        bpy.data.batch_remove(list(_ids() - before))


def remove_current():
    col = bpy.data.collections.get(COLLECTION)
    if col:
        data = {o.data for o in col.objects if o.data}
        bpy.data.batch_remove(list(col.objects))
        bpy.data.batch_remove([d for d in data if d.users == 0])
        bpy.data.collections.remove(col)


def build(context, name):
    """Add the case to the scene in its own collection, replacing the previous test character."""
    from . import compare, controls, view, weigh
    compare.remove_all()
    view.normal_shading(context)
    controls.forget_session()
    case = _load(name)
    remove_current()
    context.view_layer.update()          # removed objects stay in the layer as None until this
    for o in context.view_layer.objects:
        o.select_set(False)
    arm = C.bench()["skeleton"].build_armature(case["bones"], "Test Rig")
    col = bpy.data.collections.new(COLLECTION)
    context.scene.collection.children.link(col)
    for other in list(arm.users_collection):
        other.objects.unlink(arm)
    col.objects.link(arm)
    arm.show_in_front = True
    for bone in arm.data.bones:          # radii as on a new bone: the rings are not measured yet
        bone.head_radius = bone.tail_radius = 0.1
        bone.envelope_distance = 0.0          # or a large pale shell hides the rings
    meshes = []
    for piece in case["pieces"]:
        me = bpy.data.meshes.new(piece.name)
        me.from_pydata(piece.co.tolist(), [], piece.faces)
        me.update()
        ob = bpy.data.objects.new(piece.name, me)
        col.objects.link(ob)
        ob.wtest_clothing = piece.name.lower().startswith(CLOTHES)
        meshes.append(ob)
    context.view_layer.update()
    C.select_only(context, meshes + [arm], meshes[0])
    context.scene.wtest_arm = arm
    weigh.run(context, C.reference(), meshes, arm)          # so that posing does something at once
    C.last["result"] = ["This test character starts with today's automatic weights."]
    C.last.pop("times", None)
    C.last.pop("error", None)
    C.last["case_note"] = case["note"]
    return arm, meshes


def frame(context):
    """Look at the selection from the front, also for a character of 2 cm or one 100 m away."""
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type != 'VIEW_3D':
                continue
            region = next(r for r in area.regions if r.type == 'WINDOW')
            space = area.spaces.active
            meshes = [o for o in context.selected_objects if o.type == 'MESH']
            size = max((max(o.dimensions) for o in meshes), default=1.0)
            space.clip_start = min(0.1, size * 0.01)
            space.clip_end = 2000.0
            with context.temp_override(window=window, area=area, region=region):
                bpy.ops.view3d.view_axis(type='FRONT')
                bpy.ops.view3d.view_selected()


class WTEST_OT_case(bpy.types.Operator):
    bl_idname = "wtest.case"
    bl_label = "Open Test Character"
    bl_description = ("Add a prepared character with a plain deform skeleton to the scene, replacing the previous "
                      "test character. Your own objects stay")
    bl_options = {'REGISTER', 'UNDO'}

    case: bpy.props.StringProperty()

    def execute(self, context):
        active = context.view_layer.objects.active
        if active and active.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        try:
            build(context, self.case)
        except FileNotFoundError as error:
            self.report({'ERROR'}, "Test file not found: %s" % error)
            return {'CANCELLED'}
        frame(context)
        return {'FINISHED'}


class WTEST_MT_cases(bpy.types.Menu):
    bl_label = "Test Characters"

    def draw(self, context):
        for item in listed():
            self.layout.operator("wtest.case", text=item["label"], icon='ARMATURE_DATA').case = item["case"]


def register():
    bpy.utils.register_class(WTEST_OT_case)
    bpy.utils.register_class(WTEST_MT_cases)


def unregister():
    bpy.utils.unregister_class(WTEST_MT_cases)
    bpy.utils.unregister_class(WTEST_OT_case)
