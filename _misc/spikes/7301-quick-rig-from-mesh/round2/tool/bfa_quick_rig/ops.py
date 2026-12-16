# SPDX-License-Identifier: GPL-2.0-or-later
"""ops.py - the two operators of Quick Rig from Mesh (#7301).

Purpose
    object.bfa_quick_rig_from_mesh   select mesh objects, one click: armature with chains, weights, Armature modifier.
                                     One undo step, all options in the redo panel.
    object.bfa_quick_rig_remove      takes the rig of the selected meshes away again (armature, modifier, vertex groups
                                     named after its bones, and the bone shape object of Quick Bendy Bone when nothing else
                                     uses it; nothing else: build.remove_rig).
Connection: pipeline.analyse (data only) -> build.create_armature -> build.bind_* ; ui.py draws the menus.

Rules the operator keeps
    * Nothing is changed before the analysis has finished: a failure leaves the scene as it was.
    * A mesh that already has a Quick Rig, or a vertex group named like one of the new bones, is not touched: the
      operator reports and does nothing ("a second run replaces nothing by surprise"). Remove first.
    * The analysis uses the evaluated meshes (what you see); the weights go into the original vertices.
"""
import time
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty

from . import pipeline, build

SHAPES = [('AUTO', "Auto", "Look at the mesh and pick: separate rigid parts, an open cloth-like mesh, a fat blob or limbs"),
          ('LIMBS', "Limbs and Sheets", "Mesh contraction: tubes, trees, flat parts, several objects"),
          ('BLOB', "Blob", "Voxel thinning: fat shapes with thick side lobes (a rubber duck), open cloth-like meshes"),
          ('PIECES', "Separate Pieces", "One bone per separate part, joints where the parts touch (lamps, chairs, robot arms)")]
ROOTS = [('LOWEST', "Lowest Point", "The root sits on the ground: things stand on it"),
         ('THICKEST', "Thickest Point", "The root sits where the shape is thickest"),
         ('CURSOR', "3D Cursor", "The root sits at the 3D cursor")]
WEIGHTS = [('SMOOTH', "Smooth", "Own weights from the distance to the bones; work on loose parts and open meshes"),
           ('AUTO', "Automatic", "Blender's automatic weights; falls back to Smooth when they fail"),
           ('RIGID', "Rigid Pieces", "Every separate piece follows one bone (lamps, robots)"),
           ('NONE', "None", "No weights: only the armature")]



def _meshes(context):
    return [o for o in context.selected_objects if o.type == 'MESH']


class OBJECT_OT_bfa_quick_rig_from_mesh(bpy.types.Operator):
    """Make a posable rig from the selected mesh objects"""
    bl_idname = "object.bfa_quick_rig_from_mesh"
    bl_label = "Quick Rig from Mesh"
    bl_options = {'REGISTER', 'UNDO'}

    shape: EnumProperty(name="Shape", items=SHAPES, default='AUTO')
    detail: FloatProperty(name="Detail", description="How small a limb still gets a chain", default=0.6, min=0.0, max=1.0)
    # Review patch: Auto sets a bone COUNT per limb from its length (chains.chain_bone_count); the factor is one bone per that many
    # mean radii of the limb. Default 12: 975 bones on the 28 test shapes against 792 for Auto, so unticking Auto does not jump much.
    bone_length_auto: BoolProperty(name="Auto Bone Length", description="Each limb gets a bone count from its length: a twig 2 or 3, a tentacle about 6",
                                   default=True)
    bone_length: FloatProperty(name="Bone Length", description="Length of one bone in thicknesses of its limb (larger = fewer bones)",
                               default=12.0, min=1.0, max=40.0)
    max_bones: IntProperty(name="Max Bones", description="Safety limit for the number of bones", default=400, min=8, max=5000)
    straighten: FloatProperty(name="Straighten", description="Nearly straight runs become one bone (tolerance in local radii)",
                              default=1.0, min=0.0, max=3.0)   # review patch: 0.5 -> 1.0 (pipeline.STRAIGHTEN_DEFAULT; the chain stays inside the limb)
    root: EnumProperty(name="Root", items=ROOTS, default='LOWEST')
    weights: EnumProperty(name="Weights", items=WEIGHTS, default='AUTO')   # better than Smooth in the median on the 28 shapes (FINDINGS R3); falls back to Smooth where bone heat fails
    symmetry: BoolProperty(name="Symmetry", description="A mirror symmetric shape (about X) gets a symmetric rig with .L and .R names",
                           default=True)
    # Round 2, point 8: the armature is drawn in front of the mesh by default (the bones lie inside the mesh and would not be seen); an option, so it can be switched off
    in_front: BoolProperty(name="In Front", description="Draw the bones in front of the mesh", default=True)

    @classmethod
    def poll(cls, context):
        # Not "a mesh is selected": the redo panel checks the poll in the state AFTER the operator (the armature is selected then, the
        # meshes are not), and refuses to repeat when it fails. (Found in the live window: the first version's redo panel did nothing.)
        return context.mode == 'OBJECT' and len(context.selected_objects) > 0

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        layout.prop(self, "shape")
        layout.prop(self, "detail", slider=True)
        layout.prop(self, "bone_length_auto")
        sub = layout.column()
        sub.active = not self.bone_length_auto
        sub.prop(self, "bone_length")
        layout.prop(self, "max_bones")
        layout.prop(self, "straighten")
        layout.prop(self, "root")
        layout.prop(self, "weights")
        layout.prop(self, "symmetry")
        layout.prop(self, "in_front")

    def execute(self, context):
        meshes = _meshes(context)
        if not meshes:
            self.report({'ERROR'}, "Select one or more mesh objects")
            return {'CANCELLED'}
        for ob in meshes:
            if build.rig_of(ob) is not None:
                self.report({'ERROR'}, "%s already has a Quick Rig. Remove it first." % ob.name)
                return {'CANCELLED'}
        opts = pipeline.Options(shape=self.shape, detail=self.detail, bone_length=0.0 if self.bone_length_auto else self.bone_length,
                                max_bones=self.max_bones, straighten=self.straighten, root=self.root, symmetry=self.symmetry)
        t0 = time.perf_counter()
        try:
            res = pipeline.analyse(meshes, opts, cursor=tuple(context.scene.cursor.location))
        except Exception as e:                       # nothing was created yet
            self.report({'ERROR'}, "Quick Rig failed: %s" % e)
            return {'CANCELLED'}
        if not res.bones:
            self.report({'ERROR'}, "No centre line found in the selected meshes")
            return {'CANCELLED'}
        names = {b['name'] for b in res.bones}
        for ob in meshes:
            clash = sorted(names & {g.name for g in ob.vertex_groups})
            if clash and self.weights != 'NONE':
                self.report({'ERROR'}, "%s has vertex groups named like the new bones (%s). Nothing was changed." % (ob.name, clash[0]))
                return {'CANCELLED'}
        first = meshes[0]
        coll = first.users_collection[0] if first.users_collection else context.scene.collection
        arm = build.create_armature(context, res.bones, first.name + " Rig", coll, self.in_front)
        t_arm = time.perf_counter()
        w = self.weights
        if res.info.get('method') == 'PIECES' and w in ('AUTO', 'RIGID'):
            # Round 2, point 5: an assembly of separate parts: every part follows its own bone with weight 1 (Automatic weights would blend the parts)
            build.bind_pieces(meshes, arm, res.bones, res.vertex_bone)
        elif w == 'AUTO':
            failed = build.bind_automatic(context, meshes, arm, res.bones)
            if failed:
                build.bind_smooth(failed, arm, res.bones)
                self.report({'WARNING'}, "Automatic weights failed on %d object(s); Smooth weights used there" % len(failed))
        elif w == 'SMOOTH':
            build.bind_smooth(meshes, arm, res.bones)
        elif w == 'RIGID':
            build.bind_rigid(meshes, arm, res.bones)
        for o in context.selected_objects:
            o.select_set(False)
        arm.select_set(True)
        context.view_layer.objects.active = arm
        self.report({'INFO'}, "Quick Rig: %d bones, %.1f s" % (len(res.bones), time.perf_counter() - t0))
        return {'FINISHED'}


class OBJECT_OT_bfa_quick_rig_remove(bpy.types.Operator):
    """Remove the Quick Rig of the selected meshes: armature, modifier and the vertex groups named after its bones"""
    bl_idname = "object.bfa_quick_rig_remove"
    bl_label = "Remove Quick Rig"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if context.mode != 'OBJECT':
            return False
        return any(o.type == 'MESH' and build.rig_of(o) for o in _targets(context))

    def execute(self, context):
        n = 0
        for ob in [o for o in _targets(context) if o.type == 'MESH']:
            r = build.remove_rig(ob)
            if r:
                n += 1
        if not n:
            self.report({'WARNING'}, "No Quick Rig on the selected meshes")
            return {'CANCELLED'}
        return {'FINISHED'}


def _targets(context):
    """selected meshes, plus the meshes that use a selected armature."""
    out = list(_meshes(context))
    arms = [o for o in context.selected_objects if o.type == 'ARMATURE']
    if arms:
        for o in bpy.data.objects:
            if o.type == 'MESH' and o not in out and any(m.type == 'ARMATURE' and m.object in arms for m in o.modifiers):
                out.append(o)
    return out


classes = (OBJECT_OT_bfa_quick_rig_from_mesh, OBJECT_OT_bfa_quick_rig_remove)
