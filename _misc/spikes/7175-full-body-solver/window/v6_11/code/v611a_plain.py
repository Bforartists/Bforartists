"""v611a_plain.py - V611 (A1, R-S2): make an automap rig a PLAIN skeleton when it really is a control-rig duplicate.
Why: the test rigs mixamo_male / mixamo_light carry the Mixamo add-on control rig: 52 of 65 deform bones copy a Ctrl_* bone at full influence (COPY_TRANSFORMS). The automap map names the deform bones themselves as the controls, so the tool
wrote channels that the constraints replace: the body never followed ("the rig could not follow the solver", 131 mm for a hips drag). In the working copy we mute exactly that pattern and nothing else.
R-S2 (review): what is muted, as narrow as the situation: a COPY_TRANSFORMS (or all-axes COPY_ROTATION) constraint on a DEFORM bone, influence >= 0.999 (it replaces the bone), enabled, REPLACE mix, whose target is this armature and whose subtarget is ANOTHER bone that is
NOT a deform bone (a control). Never muted: partial influence (twist bones that copy half a rotation), Child Of (props that follow a hand), Armature constraints, IK, limits, copies of a deform bone, anything on a non-deform bone.
Bookkeeping: what was muted is written to the custom property arm["bfa_puppet_muted"] (JSON list of [bone, constraint]) on the working copy, so it can be restored: restore_deform_constraints(arm) (also run by a save_pre handler,
with the mute put back by save_post, so a saved file never holds our mute). mute_deform_constraints(arm) returns (count, message): the message is for the HUD (window_setup shows it with CORE.say). The mute happens inside prepare(), before its
"Puppet ready" undo push, so Ctrl+Z past that step brings the rig back as it was loaded."""
import json
import bpy
from bpy.app.handlers import persistent

PROP = "bfa_puppet_muted"


def _is_duplicate(arm, pb, c):
    """a deform bone that is fully replaced by a copy of another bone's transform that is a control (not a deform bone) of the same armature"""
    if c.mute or not getattr(c, "enabled", True) or c.type not in ('COPY_TRANSFORMS', 'COPY_ROTATION') or c.influence < 0.999: return False
    if c.type == 'COPY_ROTATION' and not (c.use_x and c.use_y and c.use_z): return False   # a copy of some axes only is a partial replacement: left alone
    if getattr(c, "target", None) != arm or not c.subtarget or c.subtarget == pb.name: return False
    if getattr(c, "mix_mode", 'REPLACE') != 'REPLACE': return False
    tb = arm.data.bones.get(c.subtarget)
    return tb is not None and not tb.use_deform


def mute_deform_constraints(arm):
    """mute the control-rig duplicates (see the module doc); returns (count, message). message is "" when nothing was muted"""
    done = json.loads(arm.get(PROP, "[]")); n = 0
    for pb in arm.pose.bones:
        if not pb.bone.use_deform: continue
        for c in pb.constraints:
            if _is_duplicate(arm, pb, c): c.mute = True; done.append([pb.name, c.name]); n += 1
    if n:
        arm[PROP] = json.dumps(done); _install_handlers()
        return n, "Control rig: %d deform bones followed a control bone; those %d constraints are muted while Puppet Pose works (restored on save and when the tool is left)" % (n, n)
    return 0, ""


def _set_mute(arm, value):
    n = 0
    for bn, cn in json.loads(arm.get(PROP, "[]")):
        pb = arm.pose.bones.get(bn); c = pb.constraints.get(cn) if pb else None
        if c is not None and c.mute != value: c.mute = value; n += 1
    return n


def restore_deform_constraints(arm):
    """un-mute what mute_deform_constraints muted and forget it; returns how many were restored"""
    if PROP not in arm: return 0
    n = _set_mute(arm, False); del arm[PROP]; return n


@persistent
def _save_pre(*a):
    for ob in bpy.data.objects:
        if ob.type == 'ARMATURE' and PROP in ob: _set_mute(ob, False)   # a saved file never holds our mute


@persistent
def _save_post(*a):
    for ob in bpy.data.objects:
        if ob.type == 'ARMATURE' and PROP in ob: _set_mute(ob, True)    # the tool goes on working


def _install_handlers():
    if _save_pre not in bpy.app.handlers.save_pre: bpy.app.handlers.save_pre.append(_save_pre)
    if _save_post not in bpy.app.handlers.save_post: bpy.app.handlers.save_post.append(_save_post)
