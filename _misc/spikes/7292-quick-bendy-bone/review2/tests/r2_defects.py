"""Review 2: the first review's defects and the new selection / remove / remembered-option paths, measured with my own cases
(not the builder's tests). Every operator call is made the way the interface makes it (one undo push).
  A  remembered Action: Grow, then the Armature menu entry "Quick Bendy Bone" (which does not set Action) on a plain chain
  B  second explicit Convert on a converted chain (review 1 defect 4)
  C  Pose Mode Convert uses the pose selection (defect 5), also with a selected bone that is hidden / in a hidden bone collection
  D  remove rule (defect 6): one control, two controls, a bendy bone, three controls; Pose Mode
  E  Remove after a keyed Per Bone conversion: does the animation survive, is there a warning
  F  Grow from a plain bone, then Remove of the grown unit
  G  report order: which message is the LAST one (the one the status bar shows) for a keyed chain with Units: One
Run with QB_DIR=<folder holding bfa_quick_bendy>.  Writes results/r2_defects_<tag>.json"""
import os, sys, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r2common import *
qb = load_addon()
from bfa_quick_bendy import rig as qrig, ops as qops
out = {}
S6 = ["Tail.%03d" % i for i in range(1, 7)]
FULL = dict(units='PER_BONE', unit_count=3, segments_mode='AUTO', segments=8, segment_length=0.0, ease_in=1.0, ease_out=1.0,
            handle_type='TANGENT', controls=True, control_length=0.15, stretch=True, keep_volume=False, keep_weights=True, fit_curve=True)


def counts(arm):
    to_mode(arm, 'OBJECT')
    bb = [b.name for b in arm.data.bones if b.bbone_segments > 1]
    return dict(bones=len(arm.data.bones), bendy=len(bb), cons=sum(len(p.constraints) for p in arm.pose.bones), names=sorted(b.name for b in arm.data.bones))


# ---- A: remembered Action
arm = open_fix("straight6")
select_edit(arm, {"Tail.006"}, "Tail.006"); push()
rA1 = op(action='GROW', **FULL)
c1 = counts(arm)
select_edit(arm, set(S6), "Tail.006"); push()
rA2 = op(**FULL)                      # the menu entry / Edit Mode sidebar button: Action not set
c2 = counts(arm)
last_action = bpy.context.window_manager.operator_properties_last("armature.bfa_quick_bendy_bone").action
out["A_remembered_action"] = dict(grow=rA1, after_grow=dict(c1, names=None), entry_without_action=rA2, after_entry=dict(c2, names=None),
                                  converted=all(n not in c2["names"] for n in S6), last_action_stored=last_action)
print("A", out["A_remembered_action"])

# ---- B: second explicit Convert
arm = open_fix("straight6")
select_edit(arm, set(S6), "Tail.006"); push()
rB1 = op(action='CONVERT', **FULL); cB1 = counts(arm)
to_mode(arm, 'EDIT'); bpy.ops.armature.select_all(action='SELECT'); push()
rB2 = op(action='CONVERT', **FULL); cB2 = counts(arm)
out["B_second_convert"] = dict(first=rB1, after_first=dict(cB1, names=None), second=rB2, after_second=dict(cB2, names=None), unchanged=cB1 == cB2)
print("B", out["B_second_convert"])

# ---- C: Pose Mode Convert, pose selection
rows = []
for variant in ("plain", "hidden_bone", "hidden_collection"):
    arm = open_fix("straight6")
    select_edit(arm, set(S6))              # edit-bone flags: everything
    to_mode(arm, 'OBJECT')
    if variant == "hidden_bone":
        arm.data.bones["Tail.002"].hide = True
    if variant == "hidden_collection":
        c = arm.data.collections.new("Hidden")
        c.assign(arm.data.bones["Tail.002"])
        for cc in arm.data.collections_all:
            if cc != c:
                cc.assign(arm.data.bones["Tail.002"]) if False else None
        c.is_visible = False
        # a bone in at least one visible collection is visible: take it out of the others
        for cc in arm.data.collections_all:
            if cc != c and arm.data.bones["Tail.002"].name in [b.name for b in cc.bones]:
                cc.unassign(arm.data.bones["Tail.002"])
    sel = {"Tail.005", "Tail.006"} | ({"Tail.002"} if variant != "plain" else set())
    select_pose(arm, sel, "Tail.006")
    vis = [pb.name for pb in bpy.context.selected_pose_bones] if hasattr(bpy.context, "selected_pose_bones") and bpy.context.selected_pose_bones is not None else None
    push()
    r = op(action='CONVERT', **FULL)
    cc_ = counts(arm)
    rows.append(dict(variant=variant, pose_selected=sorted(sel), context_selected_pose_bones=vis, result=r,
                     converted=sorted(n for n in S6 if n not in cc_["names"]), bones_after=cc_["bones"]))
    print("C", rows[-1])
out["C_pose_selection"] = rows

# ---- D: remove rule (s12, 3 units)
rows = []
cases = [("c1", ["c1"]), ("c0+c1", ["c0", "c1"]), ("c1+c2", ["c1", "c2"]), ("u2", ["u2"]), ("c1+c2+c3", ["c1", "c2", "c3"]),
         ("u1+c2", ["u1", "c2"]), ("c0+c2", ["c0", "c2"])]
for mode in ('EDIT', 'POSE'):
    for label, pick in cases:
        arm = open_fix("s12")
        names = [b.name for b in arm.data.bones]
        select_edit(arm, set(names), names[-1]); push()
        op(action='CONVERT', **dict(FULL, units='COUNT', unit_count=3))
        to_mode(arm, 'OBJECT')
        ctrls = sorted([b for b in arm.data.bones if ".ctrl" in b.name], key=lambda b: b.head_local.z)
        units = sorted([b for b in arm.data.bones if b.bbone_segments > 1], key=lambda b: b.head_local.z)
        m = {"c%d" % i: b.name for i, b in enumerate(ctrls)}
        m.update({"u%d" % (i + 1): b.name for i, b in enumerate(units)})
        before = counts(arm)
        sel = {m[k] for k in pick}
        if mode == 'EDIT':
            select_edit(arm, sel)
        else:
            select_pose(arm, sel)
        push()
        r = op_remove()
        after = counts(arm)
        rows.append(dict(mode=mode, case=label, result=r, units_before=before["bendy"], units_after=after["bendy"],
                         removed=sorted(k for k, v in m.items() if k.startswith("u") and v not in after["names"])))
        print("D", rows[-1])
out["D_remove_rule"] = rows

# ---- E: Remove after a keyed Per Bone conversion
arm = open_fix("straight6")
to_mode(arm, 'POSE')
rnd = random.Random(3)
for f in (1, 20):
    for n in S6:
        pb = arm.pose.bones[n]; pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (rnd.uniform(-.3, .3), 0, rnd.uniform(-.3, .3)) if f == 20 else (0, 0, 0)
        pb.keyframe_insert('rotation_euler', frame=f)
ms = meshes(arm)
frame(20); V_before = eval_verts(ms)
frame(1)
select_edit(arm, set(S6), "Tail.006"); push()
op(action='CONVERT', **FULL)
frame(20); V_conv = eval_verts(ms)
to_mode(arm, 'POSE')
for pb in arm.pose.bones:
    pb.select = True
push()
rE = op_remove()
frame(20); V_rem = eval_verts(ms)
fcs = [fc.data_path for fc in fcurves(arm)]
out["E_remove_after_keys"] = dict(remove=rE, mesh_after_convert_vs_before_mm=float(np.linalg.norm(V_conv - V_before, axis=1).max() * 1000),
                                  mesh_after_remove_vs_before_mm=float(np.linalg.norm(V_rem - V_before, axis=1).max() * 1000),
                                  fcurves_after_remove=len(fcs), fcurves_on_existing_bones=len([p for p in fcs if p.split('"')[1] in arm.pose.bones]),
                                  bones_after=sorted(b.name for b in arm.data.bones))
print("E", out["E_remove_after_keys"])

# ---- F: Grow from a plain bone, then Remove the grown unit
arm = open_fix("straight6")
select_edit(arm, {"Tail.006"}, "Tail.006"); push()
rF1 = op(action='GROW', **FULL); cF1 = counts(arm)
rF2 = op_remove(); cF2 = counts(arm)            # right after Grow: only the new tail control is selected
grown = [b.name for b in arm.data.bones if b.bbone_segments > 1]
select_pose(arm, set(grown)); push()
rF3 = op_remove(); cF3 = counts(arm)
out["F_grow_then_remove"] = dict(grow=rF1, after_grow=dict(cF1, names=None), remove_right_after=rF2, after_that=dict(cF2, names=None),
                                 remove_grown_bendy=rF3, after_remove=cF3)
print("F", out["F_grow_then_remove"])

# ---- G: which message comes last (the status bar shows the last report of the operator)
arm = open_fix("straight6")
to_mode(arm, 'POSE')
for f in (1, 20):
    for n in S6:
        pb = arm.pose.bones[n]; pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0.2 if f == 20 else 0, 0, 0); pb.keyframe_insert('rotation_euler', frame=f)
select_edit(arm, set(S6), "Tail.006")
msgs = []
o = qops.ARMATURE_OT_bfa_quick_bendy_bone
fake = type("FakeOp", (), {})()
# run the operator's execute with a report collector: same code path as the interface, reports in order
props = dict(FULL, units='ALL', action='CONVERT', grow_from='TAIL', grow_length=0.0, done_action='')
for k, v in props.items():
    setattr(fake, k, v)
import types
fake.report = lambda kind, m: msgs.append((sorted(kind)[0], m))
for nm in ('_params', '_report', '_flush_reports'):
    if hasattr(o, nm):
        setattr(fake, nm, types.MethodType(getattr(o, nm), fake))
fake._msgs = []
r = o.execute(fake, bpy.context)
out["G_report_order"] = dict(result=str(r), messages=msgs, last=msgs[-1] if msgs else None)
print("G", out["G_report_order"])
save("r2_defects", out)
