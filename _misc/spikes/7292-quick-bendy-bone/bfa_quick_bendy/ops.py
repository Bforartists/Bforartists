# SPDX-License-Identifier: GPL-2.0-or-later
"""Quick Bendy Bone (#7292), the operators.

Purpose
    Three operators: `armature.bfa_quick_bendy_bone` (convert a chain, or grow one unit),
    `armature.bfa_quick_bendy_remove` and `armature.bfa_quick_bendy_edit` (segments and ease of all selected bendy
    bones, redo panel). They only hold the options, check the context and call rig.py, which does the work
    following the plan made by recipe.py.

How it connects
    ui.py draws the menu entries and the sidebar section and sets the same settings through rig.set_settings().
    Each operator is one undo step (REGISTER + UNDO).

Where the operator ends, and why
    The operator writes more than edit bones: constraints (pose), vertex groups (mesh data), shapes and collections.
    An undo step pushed in Edit Mode is an armature-edit step that only stores edit bones, so it could not take back the
    pose channels and vertex groups. The operators therefore END IN POSE MODE: the step is then a full memfile step that
    restores everything, and Pose Mode is where the animator wants to be next (pull the controls). A native C++ operator
    in Edit Mode would only touch edit bones plus data it can restore itself.

Undo and scripts (the crash of round 1, explained)
    Round 1 recorded Bforartists crashing on Ctrl+Z after the operator. The cause was not this code: the test script
    called the operator (and undo) through bpy.ops with the default undo=False, so the change was never pushed to the
    undo history. Blender's memfile undo then restores part of the data and reuses the rest, and the dependency graph
    meets bones and pose channels (or a scene and a freed collection) that disagree. A tiny operator with no add-on code
    does the same, in plain Blender too (bug report material, not ours). Called as the interface calls it (one
    undo push), convert / Ctrl+Z / Ctrl+Shift+Z / redo panel ran without a crash in every window run, here and in review.
    Rule for scripts and tests: pass undo=True: bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, ...).

Selection rules
    Convert: Edit Mode takes the edit-bone selection (a bone is selected when flagged or both ends are, Blender's own
    rule); Pose Mode takes the POSE selection (a separate selection in Blender 5), read before the mode switch.
    Remove: a unit goes when its bendy bone is selected or both its controls are; one control alone removes nothing.

Limits
    The mode switches happen inside one call, so the operator cannot be split into smaller undo steps.
"""
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty

from . import recipe, rig


def _poll(context):
    ob = context.object
    return ob is not None and ob.type == 'ARMATURE' and ob.mode in {'EDIT', 'POSE'}


class ARMATURE_OT_bfa_quick_bendy_bone(bpy.types.Operator):
    """Turn the selected chain into bendy bones with head and tail controls, or grow one unit from the active bone"""
    bl_idname = "armature.bfa_quick_bendy_bone"
    bl_label = "Quick Bendy Bone"
    bl_options = {'REGISTER', 'UNDO'}

    action: EnumProperty(
        name="Action",
        items=[('AUTO', "Automatic", "Convert the selected chain; with no chain, or when a control or bendy bone is active, grow a unit from the active bone"),
               ('CONVERT', "Convert Chain", "Turn the selected chain of bones into bendy bones (Edit Mode)"),
               ('GROW', "Grow Unit", "Add one new unit at the active bone")],
        default='AUTO',
        # review patch: not remembered between calls. The Armature menu entry "Quick Bendy Bone" and the Edit Mode sidebar button
        # do not set Action, so Blender filled in the last used value: after one Grow, the entry grew again instead of converting
        # the selected chain (straight6: 9 bones > 12, the chain stayed plain), and the redo panel then showed the Grow options.
        options={'SKIP_SAVE'})
    units: EnumProperty(
        name="Units",
        items=[('ALL', "One", "One bendy bone for the whole chain"),
               ('PER_BONE', "Per Bone", "One bendy bone for each selected bone"),
               ('COUNT', "Number", "The chain is split evenly into the given number of bendy bones")],
        default='ALL')
    unit_count: IntProperty(name="Unit Count", default=3, min=1, max=64,
                            description="Number of bendy bones the chain is split into")
    segments_mode: EnumProperty(
        name="Segments",
        items=[('AUTO', "Auto", "From the unit's length and the thickness of the chain (or the segment length)"),
               ('FIXED', "Number", "The same number of segments for every unit")],
        default='AUTO')
    segments: IntProperty(name="Segment Count", default=8, min=2, max=32)
    segment_length: FloatProperty(name="Segment Length", default=0.0, min=0.0, soft_max=1.0, unit='LENGTH',
                                  description="Auto segments: wanted segment length, 0 takes the thickness of the chain")
    ease_in: FloatProperty(name="Ease In", default=1.0, min=0.0, max=2.0,
                           description="B-Bone ease at the head of each unit (with Follow Chain Curve: scales the fitted value)")
    ease_out: FloatProperty(name="Ease Out", default=1.0, min=0.0, max=2.0,
                            description="B-Bone ease at the tail of each unit (with Follow Chain Curve: scales the fitted value)")
    handle_type: EnumProperty(
        name="Handle Type",
        items=[('TANGENT', "Tangent", "The direction of the control is the direction of the curve"),
               ('ABSOLUTE', "Absolute", "The position of the control is the handle"),
               ('AUTOMATIC', "Automatic", "The neighbouring bones are the handles")],
        default='TANGENT')
    controls: BoolProperty(name="Controls", default=True, description="Make a head and tail control for each unit (shared by neighbours)")
    control_length: FloatProperty(name="Control Length", default=0.15, min=0.01, max=1.0, subtype='FACTOR',
                                  description="Length of a control as a fraction of the unit")
    stretch: BoolProperty(name="Stretch", default=True, description="Stretch To on each bendy bone, aimed at its tail control")
    keep_volume: BoolProperty(name="Keep Volume", default=False, description="Stretch To keeps the volume (thins the bone when it stretches)")
    keep_weights: BoolProperty(name="Keep Weights", default=True,
                               description="Merge the vertex groups of the old bones into the new bendy bones so the mesh still deforms")
    fit_curve: BoolProperty(name="Follow Chain Curve", default=True,
                            description="Set the ease of each unit so its curve in rest pose follows the old chain (a curved chain "
                                        "with few units otherwise shows a bendy bone that cuts the bend)")
    grow_from: EnumProperty(name="Grow From", items=[('TAIL', "Tail", ""), ('HEAD', "Head", "")], default='TAIL')
    grow_length: FloatProperty(name="Unit Length", default=0.0, min=0.0, unit='LENGTH',
                               description="Length of a grown unit, 0 takes the length of the active bone")
    # review patch: what execute really did ('CONVERT' or 'GROW'), for the redo panel. The operator ends in Pose Mode, so
    # the panel cannot tell from the mode: it showed the Grow options (no Units, no Keep Weights) after every Convert.
    done_action: StringProperty(default="", options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return _poll(context)

    def _params(self):
        return recipe.Params(
            units=self.units, unit_count=self.unit_count, segments_mode=self.segments_mode, segments=self.segments,
            segment_length=self.segment_length, ease_in=self.ease_in, ease_out=self.ease_out,
            handle_type=self.handle_type, controls=self.controls, control_length=self.control_length,
            stretch=self.stretch, keep_volume=self.keep_volume, keep_weights=self.keep_weights,
            fit_curve=self.fit_curve)

    def _report(self, kind, msg):
        # review patch: collect, report after the summary line (see _flush_reports)
        self._msgs.append((kind, msg))

    def _flush_reports(self, summary):
        # review patch: the status bar shows only the LAST report of an operator. The summary ("1 chain(s) became ...") came
        # after the warnings, so a warning such as "Keys ... are lost" was only visible in the Info editor. Summary first,
        # then the messages of rig.py, warnings and errors last.
        if summary:
            self.report({'INFO'}, summary)
        order = {'INFO': 0, 'WARNING': 1, 'ERROR': 2}
        for kind, msg in sorted(self._msgs, key=lambda km: order.get(km[0], 1)):
            self.report({kind}, msg)
        self._msgs = []

    def execute(self, context):
        ob = context.object
        start = ob.mode
        p = self._params()
        self._msgs = []
        action = self.action
        if start == 'POSE' and action != 'CONVERT':
            action = 'GROW'
        if action == 'AUTO':
            arm = ob.data
            sel = rig.get_selected_bones(context)
            act = arm.edit_bones.active
            if not sel:
                action = 'GROW'
            elif act is not None and any(rig.is_control(arm, n) or rig.is_bendy(arm.edit_bones[n]) for n in sel):
                action = 'GROW'          # a control or a bendy bone is selected: that is a finished unit, grow from the active bone
            else:
                action = 'CONVERT'
        if action == 'CONVERT':
            pose_sel = None
            if start == 'POSE':
                pose_sel = rig.get_selected_bones(context)       # read BEFORE the mode switch: the pose selection, not the edit-bone flags
                bpy.ops.object.mode_set(mode='EDIT')
            plans = rig.convert(ob, p, self._report, sel_names=pose_sel)
            if not plans:
                bpy.ops.object.mode_set(mode=start)
                self._flush_reports(None)
                return {'CANCELLED'}
            nu = sum(len(pl.units) for pl in plans)
            self._flush_reports("%d chain(s) became %d bendy bone(s)" % (len(plans), nu))
        else:
            if start == 'POSE':
                bpy.ops.object.mode_set(mode='EDIT')
            plan = rig.grow(ob, p, self._report, from_head=(self.grow_from == 'HEAD'), length=self.grow_length)
            if plan is None:
                bpy.ops.object.mode_set(mode=start)
                self._flush_reports(None)
                return {'CANCELLED'}
            self._flush_reports("Added bendy bone %s" % plan.units[0].name)
        self.done_action = 'GROW' if action == 'GROW' else 'CONVERT'
        bpy.ops.object.mode_set(mode='POSE')       # see the module header: the undo step must be a memfile step
        return {'FINISHED'}

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        if self.done_action:
            grow = self.done_action == 'GROW'           # review patch: the redo panel shows what was done
        else:
            grow = self.action == 'GROW' or (context.object and context.object.mode == 'POSE')
            if self.action == 'AUTO' and context.object and context.object.mode == 'EDIT' and not rig.get_selected_bones(context):
                grow = True
        if grow:
            layout.prop(self, "grow_from")
            layout.prop(self, "grow_length")
        else:
            layout.prop(self, "units")
            if self.units == 'COUNT':
                layout.prop(self, "unit_count")
        layout.prop(self, "segments_mode")
        if self.segments_mode == 'FIXED':
            layout.prop(self, "segments")
        else:
            layout.prop(self, "segment_length")
        layout.prop(self, "handle_type")
        layout.prop(self, "ease_in")
        layout.prop(self, "ease_out")
        if not grow:
            sub0 = layout.column()
            sub0.active = self.controls and self.handle_type == 'TANGENT'
            sub0.prop(self, "fit_curve")
        layout.separator()
        layout.prop(self, "controls")
        sub = layout.column()
        sub.active = self.controls
        sub.prop(self, "control_length")
        sub.prop(self, "stretch")
        sub2 = sub.column()
        sub2.active = self.stretch
        sub2.prop(self, "keep_volume")
        if not grow:
            layout.prop(self, "keep_weights")


class ARMATURE_OT_bfa_quick_bendy_remove(bpy.types.Operator):
    """Turn selected bendy bones (or units whose two controls are both selected) back into plain bones; remove their controls and constraints when nothing else uses them"""
    bl_idname = "armature.bfa_quick_bendy_remove"
    bl_label = "Remove Quick Bendy Bone"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _poll(context)

    def execute(self, context):
        ob = context.object
        start = ob.mode
        names = rig.get_selected_bones(context)
        n = rig.remove(ob, names, lambda k, m: self.report({k}, m))
        if not n:
            bpy.ops.object.mode_set(mode=start)
            return {'CANCELLED'}
        bpy.ops.object.mode_set(mode='POSE')       # see the module header: the undo step must be a memfile step
        self.report({'INFO'}, "%d bendy bone(s) turned back into plain bones" % n)
        return {'FINISHED'}


class ARMATURE_OT_bfa_quick_bendy_edit(bpy.types.Operator):
    """Change segments and ease of all selected bendy bones at once"""
    bl_idname = "armature.bfa_quick_bendy_edit"
    bl_label = "Bendy Settings"
    bl_options = {'REGISTER', 'UNDO'}

    segments: IntProperty(name="Segments", default=8, min=2, max=32)
    ease_in: FloatProperty(name="Ease In", default=1.0, min=0.0, max=2.0)
    ease_out: FloatProperty(name="Ease Out", default=1.0, min=0.0, max=2.0)

    @classmethod
    def poll(cls, context):
        return _poll(context)

    def execute(self, context):
        ob = context.object
        n = rig.set_settings(ob, rig.get_selected_bones(context), self.segments, self.ease_in, self.ease_out)
        if not n:
            self.report({'WARNING'}, "No bendy bone is selected")
            return {'CANCELLED'}
        return {'FINISHED'}


classes = (ARMATURE_OT_bfa_quick_bendy_bone, ARMATURE_OT_bfa_quick_bendy_remove, ARMATURE_OT_bfa_quick_bendy_edit)
