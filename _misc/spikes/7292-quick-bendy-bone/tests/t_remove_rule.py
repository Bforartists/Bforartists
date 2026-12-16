"""Round 2, review defect 6: which units does Remove take away? The rule: a unit goes when its bendy bone is selected or BOTH of its
controls are selected; one control alone removes nothing (a shared control belongs to two units: removing both was a surprise).
s12 converted to 3 units (controls c0 c1 c2 c3, units u1 u2 u3), then each case from a fresh copy, in Edit Mode and in Pose Mode:
  c1 alone -> nothing (cancelled)          c3 alone -> nothing          u2 -> u2 only           c0+c1 -> u1 only
  c1+c2 -> u2 only                         c1+c2+c3 -> u2 and u3 (two units, both explicit)     c0+c3 -> nothing (not neighbours: not one unit)
  everything selected -> all three.
Checks: units left, controls left (the shared control stays while a unit still uses it), Stretch To count, rest displacement of the mesh.
All operator calls pass undo=True. Run: run_bfa.sh - tests/t_remove_rule.py     Writes results/t_remove_rule.json"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
out = []
BASE = dict(units='COUNT', unit_count=3, segments_mode='FIXED', segments=8, segment_length=0.0, ease_in=1.0, ease_out=1.0, handle_type='TANGENT',
            controls=True, control_length=0.15, stretch=True, keep_volume=False, keep_weights=True, action='CONVERT', fit_curve=True)


def structure(arm):
    """bendy bones sorted along the chain, controls sorted along the chain"""
    to_mode(arm, 'OBJECT')
    bendy = sorted([b for b in arm.data.bones if b.use_deform and b.bbone_segments > 1], key=lambda b: b.head_local.z)
    ctrl = sorted([b for b in arm.data.bones if not b.use_deform and "ctrl" in b.name], key=lambda b: b.head_local.z)
    return [b.name for b in bendy], [b.name for b in ctrl]


def run(label, pick, mode, expect_units_left):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "s12.blend"))
    arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
    V0 = orig_verts(tube)
    convert(arm, **BASE)
    u, c = structure(arm)
    names = pick(u, c)
    to_mode(arm, mode)
    if mode == 'EDIT':
        select_edit(arm, set(names), active=names[0] if names else None)
    else:
        for pb in arm.pose.bones:
            pb.select = pb.name in names
        if names:
            arm.data.bones.active = arm.data.bones[names[0]]
    try:
        r = str(bpy.ops.armature.bfa_quick_bendy_remove('EXEC_DEFAULT', True))
    except RuntimeError as e:
        r = "RuntimeError: " + str(e).strip()[:120]
    u2, c2 = structure(arm)
    cons = sum(len(pb.constraints) for pb in arm.pose.bones)
    rest = float(np.abs(eval_verts(tube) - V0).max())
    plain = [b.name for b in arm.data.bones if b.name not in u2 and b.name not in c2]
    ok = (len(u2) == expect_units_left) and (len(c2) == (expect_units_left + 1 if expect_units_left else 0)) and cons == expect_units_left and rest < 1e-5
    # when the left units are not neighbours the controls kept are the ones they use: count them exactly instead
    used = set()
    for b in arm.data.bones:
        for h in (b.bbone_custom_handle_start, b.bbone_custom_handle_end):
            if h is not None:
                used.add(h.name)
    ok = ok or (len(u2) == expect_units_left and set(c2) == used and cons == expect_units_left and rest < 1e-5)
    row = dict(label=label, mode=mode, selected=names, result=r, units_before=len(u), units_after=len(u2), controls_before=len(c), controls_after=len(c2),
               plain_bones_after=len(plain), stretch_to_after=cons, rest_disp_m=rest, expected_units_left=expect_units_left, ok=bool(ok))
    out.append(row)
    print(label, mode, {k: v for k, v in row.items() if k not in ('label', 'mode')})


CASES = [("c1 (shared control) alone", lambda u, c: [c[1]], 3), ("c3 (end control) alone", lambda u, c: [c[3]], 3),
         ("u2 (bendy bone)", lambda u, c: [u[1]], 2), ("c0+c1 (both controls of u1)", lambda u, c: [c[0], c[1]], 2),
         ("c1+c2 (both controls of u2)", lambda u, c: [c[1], c[2]], 2), ("c1+c2+c3 (u2 and u3 explicit)", lambda u, c: [c[1], c[2], c[3]], 1),
         ("c0+c3 (not one unit)", lambda u, c: [c[0], c[3]], 3), ("nothing selected", lambda u, c: [], 3),
         ("everything", lambda u, c: u + c, 0)]
for mode in ('EDIT', 'POSE'):
    for label, pick, left in CASES:
        run(label, pick, mode, left)
out.append(dict(all_ok=all(r.get('ok', True) for r in out)))
print("ALL OK", out[-1]['all_ok'])
save_json("t_remove_rule.json", out)
