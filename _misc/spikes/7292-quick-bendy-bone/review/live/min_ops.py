"""Review of #7292: a MINIMAL operator with no add-on code, to isolate the Ctrl+Z crash.

It adds two bones at the tip of the chain and removes the old tip bone, switching modes inside execute the way the
Quick Bendy Bone add-on does. Flags pick which extra steps run (comma separated):
  obj    switch to Object Mode in the middle (Edit -> Object -> Edit), like rig.convert()
  con    a Stretch To constraint on a new bone (needs obj)
  shape  a custom shape object (a new mesh object in a new collection) on a new bone (needs obj)
  coll   a new bone collection with the new bones
  vg     a new vertex group with weights on the bound mesh (needs obj)
  nolink   a custom shape object in no collection (only the pose bone uses it) (needs obj)
  collonly a new empty collection linked to the scene, nothing else (needs obj)
  objlink  a custom shape object linked to the scene's master collection (needs obj)
  excl   the shape collection hidden and excluded from the view layers, as the add-on does (needs shape)
end_mode: the mode the operator ends in (START = the mode it started in).
Used by win_driver.py (window) and head_probe.py (headless)."""
import bpy
from bpy.props import EnumProperty, StringProperty
from mathutils import Vector


class ARMATURE_OT_review_min_bones(bpy.types.Operator):
    """Review probe: add two bones and remove one, switching modes inside execute"""
    bl_idname = "armature.review_min_bones"
    bl_label = "Review Min Bones"
    bl_options = {'REGISTER', 'UNDO'}

    flags: StringProperty(default="")
    end_mode: EnumProperty(items=[('START', "Start", ""), ('POSE', "Pose", ""), ('EDIT', "Edit", ""), ('OBJECT', "Object", "")],
                           default='START')

    @classmethod
    def poll(cls, context):
        ob = context.object
        return ob is not None and ob.type == 'ARMATURE' and ob.mode in {'EDIT', 'POSE'}

    def execute(self, context):
        fl = set(f for f in self.flags.split(",") if f)
        ob = context.object
        start = ob.mode
        if ob.mode != 'EDIT':
            bpy.ops.object.mode_set(mode='EDIT')
        arm = ob.data
        ebs = arm.edit_bones
        tips = [eb for eb in ebs if not eb.children]
        tip = tips[-1]
        base = tip.parent
        h, t = Vector(tip.head), Vector(tip.tail)
        d = t - h
        a = ebs.new("Probe.A")
        a.head, a.tail = h, h + d * 0.5
        a.parent = base
        b = ebs.new("Probe.B")
        b.head, b.tail = h + d * 0.5, t
        b.parent = a
        b.use_connect = True
        ebs.remove(tip)
        if "coll" in fl:
            c = arm.collections.get("Probe Coll") or arm.collections.new("Probe Coll")
            c.assign(ebs["Probe.A"])
            c.assign(ebs["Probe.B"])
        if "obj" in fl:
            bpy.ops.object.mode_set(mode='OBJECT')
            pb = ob.pose.bones["Probe.A"]
            if "con" in fl:
                con = pb.constraints.new('STRETCH_TO')
                con.target = ob
                con.subtarget = "Probe.B"
            if "shape" in fl:
                me = bpy.data.meshes.new("ProbeShape")
                me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 0, 1)], [(0, 1), (1, 2), (2, 0)], [])
                so = bpy.data.objects.new("ProbeShape", me)
                sc = bpy.data.collections.new("Probe Shapes")
                context.scene.collection.children.link(sc)
                sc.objects.link(so)
                pb.custom_shape = so
                if "excl" in fl:
                    # as rig.ensure_shape(): the shape collection hidden and excluded from every view layer
                    sc.hide_viewport = True
                    sc.hide_render = True
                    for vl in context.scene.view_layers:
                        for lc in vl.layer_collection.children:
                            if lc.collection == sc:
                                lc.exclude = True
            if "nolink" in fl:
                # a custom shape object that is in no collection: only the pose bone uses it
                me = bpy.data.meshes.new("ProbeShape")
                me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 0, 1)], [(0, 1), (1, 2), (2, 0)], [])
                pb.custom_shape = bpy.data.objects.new("ProbeShape", me)
            if "collonly" in fl:
                # only a new (empty) collection linked to the scene, no object
                context.scene.collection.children.link(bpy.data.collections.new("Probe Coll Only"))
            if "objlink" in fl:
                # a new object linked to the scene's own collection (no new collection)
                me = bpy.data.meshes.new("ProbeShape")
                me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 0, 1)], [(0, 1), (1, 2), (2, 0)], [])
                so = bpy.data.objects.new("ProbeShape", me)
                context.scene.collection.objects.link(so)
                pb.custom_shape = so
            if "vg" in fl:
                for m in bpy.data.objects:
                    if m.type == 'MESH' and any(md.type == 'ARMATURE' and md.object == ob for md in m.modifiers):
                        vg = m.vertex_groups.new(name="Probe.A")
                        vg.add([v.index for v in m.data.vertices][:20], 0.5, 'REPLACE')
            bpy.ops.object.mode_set(mode='EDIT')
        end = start if self.end_mode == 'START' else self.end_mode
        if ob.mode != end:
            bpy.ops.object.mode_set(mode=end)
        return {'FINISHED'}


class OBJECT_OT_review_min_coll(bpy.types.Operator):
    """Review probe: Object Mode only, no mode switch: link one new empty collection to the scene"""
    bl_idname = "object.review_min_coll"
    bl_label = "Review Min Coll"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        context.scene.collection.children.link(bpy.data.collections.new("Probe Coll Only"))
        return {'FINISHED'}


def register():
    bpy.utils.register_class(ARMATURE_OT_review_min_bones)
    bpy.utils.register_class(OBJECT_OT_review_min_coll)


def unregister():
    bpy.utils.unregister_class(OBJECT_OT_review_min_coll)
    bpy.utils.unregister_class(ARMATURE_OT_review_min_bones)
