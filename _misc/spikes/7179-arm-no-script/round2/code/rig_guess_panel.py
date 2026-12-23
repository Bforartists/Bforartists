"""The confirm step for a guessed rig description, as a panel in the Rig sidebar tab. #7179, research prototype.

One row per limb found: a "Use" checkbox, left of its label. Nothing is written into the rig until Confirm is pressed.
Limbs that cannot be switched are listed with the sentence that says why.

It must never: write the description without Confirm, hide a refused limb, or change the pose. Not yet seen in a window.
"""
import json

import bpy
from bpy.props import BoolProperty, CollectionProperty, IntProperty, StringProperty

import rig_guess

_PROPOSAL = {}      # armature name -> the last proposal (session only, nothing is stored in the file before Confirm)


class BFA_RIG_PG_limb(bpy.types.PropertyGroup):
    use: BoolProperty(name="Use", default=True)
    index: IntProperty()
    title: StringProperty()
    detail: StringProperty()
    warning: StringProperty()
    usable: BoolProperty()
    rig: StringProperty()       # REVIEW 7179: which armature the row was guessed on


def rows_of(context):
    """REVIEW 7179: the rows of the active armature only; Confirm used to write the rows of the rig guessed last"""
    return [r for r in context.window_manager.bfa_rig_limbs if context.object and r.rig == context.object.name]


def limb_title(limb):
    side = "" if limb["side"] == "middle" else limb["side"].capitalize() + " "
    place = limb.get("place", "") + " " if limb.get("place") else ""
    return (side + place + limb["kind"].split(" (")[0]).capitalize()


class BFA_RIG_OT_guess(bpy.types.Operator):
    bl_idname = "bfa_rig.guess"
    bl_label = "Guess IK/FK Setup"
    bl_description = "Look at how this rig is built and propose which controls are FK, IK and the switch"

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.object.type == 'ARMATURE'

    def execute(self, context):
        rig = context.object
        res = rig_guess.guess(rig)
        _PROPOSAL[rig.name] = res
        rows = context.window_manager.bfa_rig_limbs
        rows.clear()
        for n, limb in enumerate(res["limbs"]):
            if limb["kind"].startswith("small"):
                continue
            row = rows.add()
            row.rig = rig.name
            row.index, row.title, row.usable = n, limb_title(limb), limb["status"] == "guessed"
            row.use = row.usable and limb["confidence"] >= 0.5
            if row.usable:
                sure = "sure" if limb["confidence"] >= 0.85 else "fairly sure" if limb["confidence"] >= 0.6 else "not sure"
                row.detail = "IK: %s, switch: %s (%s)" % (limb["ik_control"], limb["switch_prop"], sure)
                if limb.get("shares_switch"):
                    row.warning = "Its switch also moves the %s, which would jump" % limb["shares_switch"]
                elif len(limb["solver_chain"]) > 2:
                    row.warning = "Its IK has %d bones, so it may bend differently from FK" % len(limb["solver_chain"])
                elif (limb.get("self_check_pct") or 0) > 0.5:
                    row.warning = "A test snap is off by %.1f%% of the limb's length" % limb["self_check_pct"]
            else:
                row.detail = limb["message"]
        self.report({'INFO'}, res["messages"][0])
        return {'FINISHED'}


class BFA_RIG_OT_guess_confirm(bpy.types.Operator):
    bl_idname = "bfa_rig.guess_confirm"
    bl_label = "Confirm"
    bl_description = "Store the ticked limbs in the rig, so the IK/FK buttons work on them"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.object.name in _PROPOSAL and any(r.use and r.usable for r in rows_of(context))

    def execute(self, context):
        rig = context.object
        use = {r.index for r in rows_of(context) if r.use and r.usable}
        if rig_guess.names_missing(rig, _PROPOSAL[rig.name], use):
            self.report({'ERROR'}, "Bones were renamed or removed since the guess. Please guess again")
            return {'CANCELLED'}
        parts = rig_guess.write_description(rig, _PROPOSAL[rig.name], use)
        self.report({'INFO'}, "Stored %d limb(s) in the rig" % len(parts))
        return {'FINISHED'}


class VIEW3D_PT_bfa_rig_guess(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rig"
    bl_label = "Set Up IK/FK"

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.object.type == 'ARMATURE' and "bfa_rig_version" not in context.object.data

    def draw(self, context):
        lay = self.layout
        lay.operator("bfa_rig.guess", icon='VIEWZOOM')
        res = _PROPOSAL.get(context.object.name)
        if not res or not rows_of(context):
            return
        lay.label(text=res["messages"][0])
        for row in rows_of(context):
            box = lay.box()
            if row.usable:
                box.prop(row, "use", text=row.title)
            else:
                box.label(text=row.title)
            box.label(text=row.detail)
            if row.warning:
                box.label(text=row.warning, icon='ERROR')
        lay.operator("bfa_rig.guess_confirm", icon='CHECKMARK')


CLASSES = (BFA_RIG_PG_limb, BFA_RIG_OT_guess, BFA_RIG_OT_guess_confirm, VIEW3D_PT_bfa_rig_guess)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.bfa_rig_limbs = CollectionProperty(type=BFA_RIG_PG_limb)


def unregister():
    del bpy.types.WindowManager.bfa_rig_limbs
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
