# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Posing a built rig: switch between IK and FK and snap one chain to the other without a jump, and change the space a
control follows without moving it.

  bfa_rig.snap_fk_to_ik    the FK controls take the pose the deform bones show now
  bfa_rig.snap_ik_to_fk    the IK hand and the pole take the pose of the FK controls
  bfa_rig.switch_ikfk      snap, then move the switch ("Switch to FK / IK (keep pose)")
  bfa_rig.switch_parent    change the follow property of a control and keep its visual pose ("Parent: ...")

The operators are in the tool shelf (tab Rig) and the Pose menu; the sidebar has the switch slider and the parent.
They show only for an armature the kit built, known by the rig description on its data.

No bone names are read, only the rig description: which controls belong to an asset (bfa_rig_part), their joint, deform
bone, index, mode, role, the switch bone and path of the asset, the follow bone and path of a control. Every write uses
the measured method: A = M_evaluated @ M_basis^-1, basis = A^-1 @ M_wanted, so a control that is itself constrained (the
hand with the parent switch) lands where it was asked.
"""
import math
import re

import bpy
from bpy.app.translations import contexts as i18n_contexts, pgettext_iface as iface_, pgettext_n as n_
from bpy.app.translations import pgettext_rpt as rpt_
from bpy.props import EnumProperty

from .session import KIT_CTX

LAST = {}          # numbers of the last operator run (residuals), read by the tests
# a larger change of the pose than this is a warning: the artist sees the limb move
POSE_KEPT_MM, POSE_KEPT_DEG = 1.0, 1.0
_ITEMS = []        # keeps the enum item strings alive (Blender needs the Python strings to stay referenced)


# ----------------------------------------------------------------------------------------------
# reading the description
# ----------------------------------------------------------------------------------------------
class Desc:
    """the description of one armature, with ids resolved to names"""

    def __init__(self, rig):
        self.rig, self.arm = rig, rig.data
        self.bone_by_id, self.part_by_id = {}, {}
        self.duplicates = set()     # ids held by more than one bone (Duplicate / Symmetrize copy the custom properties)
        for b in self.arm.bones:
            if "bfa_rig_id" in b:
                i = int(b["bfa_rig_id"])
                if i in self.bone_by_id:
                    self.duplicates.add(i)
                self.bone_by_id.setdefault(i, b.name)
        for c in self.arm.collections_all:
            if "bfa_rig_kind" in c and "bfa_rig_id" in c:
                self.part_by_id[int(c["bfa_rig_id"])] = c

    def bone(self, i):
        return self.rig.pose.bones[self.bone_by_id[int(i)]]

    def controls(self, part):
        pid = int(part["bfa_rig_id"])
        out = [b for b in self.arm.bones if "bfa_rig_part" in b and int(b["bfa_rig_part"]) == pid]
        return sorted(out, key=lambda b: int(b["bfa_rig_index"]))

    def part_of(self, bone):
        return self.part_by_id.get(int(bone["bfa_rig_part"])) if "bfa_rig_part" in bone else None


def active_rig(context):
    ob = context.object
    return ob if ob and ob.type == 'ARMATURE' and "bfa_rig_version" in ob.data else None


def active_part(context):
    """the part of the active bone; else the only part that has a switch"""
    rig = active_rig(context)
    if not rig:
        return None, None
    d = Desc(rig)
    if d.duplicates:                # a copied description would mix two limbs; refuse instead of guessing
        return d, None
    # the data's active bone, not context.active_pose_bone: a switch hides the bones of the mode it leaves, and the
    # context no longer reports a hidden bone. The buttons would grey out with no way back to the other mode.
    b = rig.data.bones.active
    part = d.part_of(b) if b else None
    if part is None or "bfa_rig_switch_bone" not in part:
        # also when the active bone belongs to an asset without a switch (the spine): posing the torso must not hide
        # the arm's buttons
        sw = [c for c in d.part_by_id.values() if "bfa_rig_switch_bone" in c]
        part = sw[0] if len(sw) == 1 else part
    return d, part


# ----------------------------------------------------------------------------------------------
# matrices and writing
# ----------------------------------------------------------------------------------------------
def upd(rig, tag=True):
    if tag:
        rig.update_tag()            # a custom property written from Python does not tag the object
    bpy.context.view_layer.update()


def visual(pb):
    """armature-space matrix as it is drawn (constraints included)"""
    return pb.matrix.copy()


def rest(rig, name):
    return rig.data.bones[name].matrix_local.copy()


def set_matrix(rig, pb, wanted):
    """measured method: no knowledge of the constraint stack on pb is needed"""
    upd(rig, False)
    basis = pb.matrix_basis.copy()
    A = pb.matrix @ basis.inverted_safe()
    pb.matrix_basis = A.inverted_safe() @ wanted
    upd(rig, False)
    return err(wanted, pb.matrix)


def err(a, b):
    mm = (a.translation - b.translation).length * 1000.0
    q = a.to_quaternion().rotation_difference(b.to_quaternion()).angle
    return mm, math.degrees(min(q, 2 * math.pi - q))


_KEY = re.compile(r'^\["(.*)"\]$')
_IDX = re.compile(r'^(\w+)\[(\d+)\]$')


def read_path(pb, path):
    m = _KEY.match(path)
    # path_resolve would give the identifier ("WORLD") for an enum property: read the stored number
    return pb[m.group(1)] if m else pb.path_resolve(path)


def write_path(pb, path, value):
    m = _KEY.match(path)
    if m:
        pb[m.group(1)] = value
        return
    m = _IDX.match(path)
    if m:
        getattr(pb, m.group(1))[int(m.group(2))] = value
    else:
        setattr(pb, path, value)


def key_channels(context, rig, pb, takes):
    """auto-key: the channels that were written, on the object's action (never on the data or the mesh)"""
    if not context.scene.tool_settings.use_keyframe_insert_auto:
        return []
    keyed = []
    chans = {"rot": ["rot"], "loc": ["location"], "both": ["location", "rot"]}.get(takes, [])
    for c in chans:
        if c == "rot":
            modes = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}
            c = modes.get(pb.rotation_mode, "rotation_euler")
        if pb.keyframe_insert(c, group=pb.name):
            keyed.append('pose.bones["%s"].%s' % (pb.name, c))
    return keyed


def key_property(context, rig, pb, path):
    full = 'pose.bones["%s"]%s' % (pb.name, path)
    if context.scene.tool_settings.use_keyframe_insert_auto and rig.keyframe_insert(full, group=pb.name):
        return [full]
    return []


# ----------------------------------------------------------------------------------------------
# the snaps
# ----------------------------------------------------------------------------------------------
def do_snap_fk_to_ik(context, d, part):
    """FK controls take the visual matrix of their joint's deform bone, parent first (bfa_rig_index order)"""
    rig = d.rig
    upd(rig)
    jobs = []
    for b in d.controls(part):
        if b.get("bfa_rig_mode") != "fk":
            continue
        df = d.bone(b["bfa_rig_deform"])
        wanted = visual(df) @ rest(rig, df.name).inverted_safe() @ rest(rig, b.name)
        jobs.append((rig.pose.bones[b.name], wanted, b))
    worst, keyed = [0.0, 0.0], []
    for pb, M, b in jobs:
        e = set_matrix(rig, pb, M)
        worst = [max(worst[0], e[0]), max(worst[1], e[1])]
        keyed += key_channels(context, rig, pb, b["bfa_rig_takes"])
    return worst, keyed


def do_snap_ik_to_fk(context, d, part):
    """IK controls take the pose that reproduces the FK pose; the pole goes to the FK elbow pushed out along the bend"""
    rig = d.rig
    upd(rig)
    ctl = d.controls(part)
    fk = {b["bfa_rig_joint"]: b for b in ctl if b.get("bfa_rig_mode") == "fk"}
    byindex = {int(b["bfa_rig_index"]): b for b in fk.values()}
    jobs, pole = [], None
    for b in ctl:
        if b.get("bfa_rig_mode") != "ik":
            continue
        if b.get("bfa_rig_role") == "pole":
            pole = b
            continue
        src = fk[b["bfa_rig_joint"]]
        via = d.bone(b["bfa_rig_ik_target"]).name if "bfa_rig_ik_target" in b else src.name
        wanted = visual(rig.pose.bones[src.name]) @ rest(rig, via).inverted_safe() @ rest(rig, b.name)
        jobs.append((rig.pose.bones[b.name], wanted, b))
    pole_job = None
    if pole is not None:
        mid = fk[pole["bfa_rig_joint"]]
        i = int(mid["bfa_rig_index"])
        P = {k: rig.pose.bones[byindex[k].name] for k in (i - 1, i, i + 1) if k in byindex}
        hip, knee, ank = (P[k].head.copy() for k in (i - 1, i, i + 1))     # armature space throughout
        ax = (ank - hip).normalized()
        k = (knee - hip) - ax * (knee - hip).dot(ax)
        rest_vec = rig.data.bones[pole.name].head_local - rig.data.bones[mid.name].head_local
        if k.length < 1e-6:        # straight limb: no bend to read, carry the rest direction along with the FK elbow
            k = (visual(P[i]) @ rest(rig, mid.name).inverted_safe()).to_3x3() @ rest_vec
        Mp = visual(rig.pose.bones[pole.name])
        Mp.translation = knee + k.normalized() * rest_vec.length
        pole_job = (rig.pose.bones[pole.name], Mp, pole)
    worst, keyed = [0.0, 0.0], []
    for pb, M, b in jobs + ([pole_job] if pole_job else []):
        e = set_matrix(rig, pb, M)
        worst = [max(worst[0], e[0]), max(worst[1], e[1])]
        keyed += key_channels(context, rig, pb, b["bfa_rig_takes"])
    return worst, keyed


def switch_info(d, part):
    pb = d.bone(part["bfa_rig_switch_bone"])
    fk, reset = float(part["bfa_rig_switch_fk"]), float(part.get("bfa_rig_switch_reset", 1.0))
    ik = reset if reset != fk else (1.0 if fk == 0.0 else 0.0)
    return pb, part["bfa_rig_switch_path"], fk, ik


# ----------------------------------------------------------------------------------------------
# operators
# ----------------------------------------------------------------------------------------------
def deform_pose(rig):
    """what the mesh follows: head, real tail and matrix of every deform bone, armature space, as drawn"""
    upd(rig, False)
    return {p.name: (p.head.copy(), p.tail.copy(), p.matrix.copy()) for p in rig.pose.bones if p.bone.use_deform}


def deform_residual(a, b):
    """largest head or tail distance (mm) and largest rotation difference (deg) of the deform bones"""
    mm = deg = 0.0
    for n in a:
        mm = max(mm, (a[n][0] - b[n][0]).length * 1000, (a[n][1] - b[n][1]).length * 1000)
        q = a[n][2].to_quaternion().rotation_difference(b[n][2].to_quaternion()).angle
        deg = max(deg, math.degrees(min(q, 2 * math.pi - q)))
    return mm, deg


def snap_and_measure(context, d, part, snap, to_mode):
    """run a snap and report how far the DEFORM bones (the result) are from the pose shown before, when the mode the
    snap prepares is switched on for a moment; the switch is put back afterwards"""
    before = deform_pose(d.rig)
    worst, keyed = snap(context, d, part)
    if "bfa_rig_switch_bone" not in part:
        return worst, keyed, {"control_residual_mm": worst[0], "control_residual_deg": worst[1]}
    pb, path, fk_val, ik_val = switch_info(d, part)
    old = read_path(pb, path)
    write_path(pb, path, fk_val if to_mode == 'FK' else ik_val)
    upd(d.rig)
    res = deform_residual(before, deform_pose(d.rig))
    write_path(pb, path, old)
    upd(d.rig)
    return list(res), keyed, {"control_residual_mm": worst[0], "control_residual_deg": worst[1]}


class _Base:
    @classmethod
    def poll(cls, context):
        _d, part = active_part(context)
        return part is not None and context.mode == 'POSE'

    def finish(self, context, name, worst, keyed, extra=None):
        LAST.clear()
        LAST.update({"op": name, "residual_mm": worst[0], "residual_deg": worst[1], "keyed": keyed, **(extra or {})})
        said = rpt_("%s: the pose is kept within %.2f mm and %.2f degrees") % (
            iface_(self.bl_label, i18n_contexts.operator_default), *worst)
        if keyed:
            said += rpt_(", keyed %d") % len(keyed)
        LAST["exact"] = worst[0] <= POSE_KEPT_MM and worst[1] <= POSE_KEPT_DEG
        if not LAST["exact"]:
            # an IK chain bends about one hinge only, and an FK chain cannot be pulled apart
            self.report({'WARNING'}, rpt_("The other chain cannot take this pose exactly: it is off by up to %.1f mm "
                                          "and %.1f degrees") % tuple(worst))
        else:
            self.report({'INFO'}, said)
        return {'FINISHED'}


class BFA_RIG_OT_snap_fk_to_ik(_Base, bpy.types.Operator):
    bl_idname = "bfa_rig.snap_fk_to_ik"
    bl_label = "Snap FK to IK"
    bl_description = "Move the FK controls so the FK pose matches the pose the limb shows now"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        d, part = active_part(context)
        worst, keyed, extra = snap_and_measure(context, d, part, do_snap_fk_to_ik, 'FK')
        return self.finish(context, "snap_fk_to_ik", worst, keyed, extra)


class BFA_RIG_OT_snap_ik_to_fk(_Base, bpy.types.Operator):
    bl_idname = "bfa_rig.snap_ik_to_fk"
    bl_label = "Snap IK to FK"
    bl_description = "Move the IK control and the pole so the IK pose matches the FK pose"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        d, part = active_part(context)
        worst, keyed, extra = snap_and_measure(context, d, part, do_snap_ik_to_fk, 'IK')
        return self.finish(context, "snap_ik_to_fk", worst, keyed, extra)


class BFA_RIG_OT_switch_ikfk(_Base, bpy.types.Operator):
    bl_idname = "bfa_rig.switch_ikfk"
    bl_label = "Switch IK/FK (keep pose)"
    bl_description = "Snap the controls of the mode you switch to, then switch. The pose does not jump"
    bl_options = {'REGISTER', 'UNDO'}
    mode: EnumProperty(name="Mode", items=[('IK', "IK", "Switch to IK"), ('FK', "FK", "Switch to FK")], default='FK')

    @classmethod
    def poll(cls, context):         # an asset without a switch (spine) has nothing to switch
        _d, part = active_part(context)
        return part is not None and "bfa_rig_switch_bone" in part and context.mode == 'POSE'

    def execute(self, context):
        d, part = active_part(context)
        pb, path, fk_val, ik_val = switch_info(d, part)
        if float(read_path(pb, path)) == (fk_val if self.mode == 'FK' else ik_val):
            # already in that mode: a snap from the hidden mode would move the arm
            return self.finish(context, "switch_ikfk_" + self.mode + "_already", [0.0, 0.0], [])
        snap = do_snap_fk_to_ik if self.mode == 'FK' else do_snap_ik_to_fk
        before = deform_pose(d.rig)
        ctl, keyed = snap(context, d, part)
        write_path(pb, path, fk_val if self.mode == 'FK' else ik_val)
        upd(d.rig)
        keyed += key_property(context, d.rig, pb, path)
        worst = list(deform_residual(before, deform_pose(d.rig)))      # the result, not the control
        extra = {"control_residual_mm": ctl[0], "control_residual_deg": ctl[1]}
        return self.finish(context, "switch_ikfk_" + self.mode, worst, keyed, extra)


def _space_items(self, context):
    """the spaces of the follow property of the active control: the enum choices, else the integers 0..max"""
    _ITEMS.clear()
    rig = active_rig(context)
    d, _part, b = follow_control(context) if rig else (None, None, None)
    if b is not None:
        pb, path = d.bone(b["bfa_rig_follow_bone"]), b["bfa_rig_follow_path"]
        m = _KEY.match(path)
        ui = pb.id_properties_ui(m.group(1)).as_dict() if m else {}
        if ui.get("items"):
            _ITEMS.extend((it[0], it[1], it[2], "", int(it[4])) for it in ui["items"])
        else:
            first, last = int(ui.get("min", 0)), int(ui.get("max", 1))
            _ITEMS.extend((str(i), iface_("Space %d") % i, "", "", i) for i in range(first, last + 1))
    return _ITEMS or [("0", "0", "", "", 0)]


def follow_control(context):
    """the active control that has a follow property, else the first such control of the active part"""
    d, part = active_part(context)
    if part is None:
        return None, None, None
    b = context.active_pose_bone.bone if context.active_pose_bone else None
    if b is None or "bfa_rig_follow_path" not in b:
        cand = [x for x in d.controls(part) if "bfa_rig_follow_path" in x]
        b = cand[0] if cand else None
    return d, part, b


class BFA_RIG_OT_switch_parent(bpy.types.Operator):
    bl_idname = "bfa_rig.switch_parent"
    bl_label = "Switch Parent (keep pose)"
    bl_description = "Change the space the control follows. The control keeps its place in the world"
    bl_options = {'REGISTER', 'UNDO'}
    # the context keeps "Space" from reading as a gap; the item names are a rig's own words or come translated
    space: EnumProperty(name="Space", items=_space_items, translation_context=KIT_CTX)

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE' and follow_control(context)[2] is not None

    def execute(self, context):
        d, _part, b = follow_control(context)
        rig = d.rig
        ctrl = rig.pose.bones[b.name]
        holder, path = d.bone(b["bfa_rig_follow_bone"]), b["bfa_rig_follow_path"]
        value = next((it[4] for it in _ITEMS if it[0] == self.space), 0)
        upd(rig)
        wanted = visual(ctrl)
        before = deform_pose(rig)
        write_path(holder, path, value)
        upd(rig)
        e = set_matrix(rig, ctrl, wanted)
        keyed = key_property(context, rig, holder, path)
        keyed += key_channels(context, rig, ctrl, b.get("bfa_rig_takes", "none"))
        worst = list(deform_residual(before, deform_pose(rig)))          # the result (deform bones), not the control
        extra = {"control_residual_mm": e[0], "control_residual_deg": e[1], "space": self.space}
        return _Base.finish(self, context, "switch_parent", worst, keyed, extra)


# ----------------------------------------------------------------------------------------------
# panels and menu
# ----------------------------------------------------------------------------------------------
def parent_text(context):
    """"Parent: <space>" of the control that has a follow property, or None"""
    d, _part, fb = follow_control(context)
    if fb is None:
        return None
    value = int(read_path(d.bone(fb["bfa_rig_follow_bone"]), fb["bfa_rig_follow_path"]))
    current = [it for it in _space_items(None, context) if it[4] == value]
    return iface_("Parent: %s") % (current[0][1] if current else "?")


def draw_parent(layout, context, text=None, icon='NONE'):
    layout.operator_menu_enum("bfa_rig.switch_parent", "space", text=text, translate=False, icon=icon)


# (operator, menu text, tool shelf text, icon, properties). The four icons differ: a narrow tool shelf shows only them
POSE_ENTRIES = (
    ("bfa_rig.switch_ikfk", n_("Switch to FK (keep pose)"), n_("To FK"), 'BONE_DATA', {"mode": 'FK'}),
    ("bfa_rig.switch_ikfk", n_("Switch to IK (keep pose)"), n_("To IK"), 'CON_KINEMATIC', {"mode": 'IK'}),
    None,
    ("bfa_rig.snap_fk_to_ik", n_("Snap FK to IK"), n_("FK to IK"), 'SNAP_ON', {}),
    ("bfa_rig.snap_ik_to_fk", n_("Snap IK to FK"), n_("IK to FK"), 'SNAP_VERTEX', {}),
)


def draw_menu(self, context):
    """the end of the Pose menu; nothing for an armature the kit did not build"""
    if context.mode != 'POSE' or active_rig(context) is None:
        return
    layout = self.layout
    layout.separator()
    for e in POSE_ENTRIES:
        if e is None:
            layout.separator()
            continue
        idname, text, _short, icon, kwargs = e
        op = layout.operator(idname, text=text, icon=icon)
        for k, v in kwargs.items():
            setattr(op, k, v)
    text = parent_text(context)
    if text is not None:          # a sub-menu: no icon
        layout.separator()
        draw_parent(layout, context, text=text)


class _Entry:
    """an entry of bl_ui's draw_entries"""
    poll = True

    def __init__(self, idname, text, icon, kwargs):
        self.entry = idname, text, icon, kwargs

    def draw(self, layout, *, as_icon):
        idname, text, icon, kwargs = self.entry
        op = layout.operator(idname, text="" if as_icon else text, icon=icon)
        for k, v in kwargs.items():
            setattr(op, k, v)


class _ParentEntry:
    poll = True

    def __init__(self, context, text):
        self.context, self.text = context, text

    def draw(self, layout, *, as_icon):
        draw_parent(layout, self.context, text="" if as_icon else self.text, icon='CON_ARMATURE')


class VIEW3D_PT_bfa_rig_tools_pose(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'TOOLS'
    bl_category = "Rig"
    bl_context = "posemode"
    bl_label = "Pose Rig"

    @classmethod
    def poll(cls, context):
        return bool(getattr(context.space_data, "show_toolshelf_tabs", False)) and active_rig(context) is not None

    def draw(self, context):
        from bl_ui.space_toolsystem_common import draw_entries, Separator
        items = [Separator if e is None else _Entry(e[0], e[2], e[3], e[4]) for e in POSE_ENTRIES]
        text = parent_text(context)
        if text is not None:
            items += [Separator, _ParentEntry(context, text)]
        draw_entries(self.layout, context, items)


class VIEW3D_PT_bfa_rig(bpy.types.Panel):
    """properties only: the operators are in the tool shelf and the Pose menu"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rig"
    bl_label = "Rig"

    @classmethod
    def poll(cls, context):
        return context.mode == 'POSE' and active_rig(context) is not None

    def draw(self, context):
        lay = self.layout
        d, part = active_part(context)
        if part is None:
            # say why when the description holds copied ids
            lay.label(text="Bones share description ids (copied bones?)" if d and d.duplicates
                      else "Select a bone of an armature asset")
            return
        if "bfa_rig_switch_bone" in part:
            pb, path, _fk, _ik = switch_info(d, part)
            lay.prop(pb, path, text="IK (1) / FK (0)", slider=True)         # the custom property itself
        text = parent_text(context)
        if text is not None:          # the space a control follows: a setting, shown with its value
            draw_parent(lay, context, text=text, icon='CON_ARMATURE')


CLASSES = (BFA_RIG_OT_snap_fk_to_ik, BFA_RIG_OT_snap_ik_to_fk, BFA_RIG_OT_switch_ikfk, BFA_RIG_OT_switch_parent,
           VIEW3D_PT_bfa_rig_tools_pose, VIEW3D_PT_bfa_rig)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.VIEW3D_MT_pose.append(draw_menu)


def unregister():
    bpy.types.VIEW3D_MT_pose.remove(draw_menu)
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
