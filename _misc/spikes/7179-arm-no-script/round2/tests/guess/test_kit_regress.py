# #7179: did the changes for foreign rigs make our own kit rig worse? Same poses with the previous operators and the
# new ones on the built arm (read only, never saved). Usage: -- <out.json>
import bpy, sys, os, json, math
from mathutils import Matrix, Vector
d = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [d, os.path.join(d, "tmp", "orig_ops")]
import bfa_rig_ops, bfa_rig_ops_orig
out = sys.argv[-1]
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and "bfa_rig_version" in o.data)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='POSE')
saved = {p.name: p.matrix_basis.copy() for p in rig.pose.bones}
deforms = [b.name for b in rig.data.bones if b.use_deform]
res = {}
for label, ops in (("before", bfa_rig_ops_orig), ("after", bfa_rig_ops)):
    D = ops.Desc(rig)
    part = next(c for c in D.part_by_id.values() if "bfa_rig_switch_bone" in c)
    sw, path, fk_val, ik_val = ops.switch_info(D, part)
    ctl = {(b.get("bfa_rig_mode"), b.get("bfa_rig_joint"), b.get("bfa_rig_role", "joint")): b.name for b in D.controls(part)}
    fk = {k[1]: v for k, v in ctl.items() if k[0] == "fk"}
    ik = next(v for k, v in ctl.items() if k[0] == "ik" and k[2] == "joint")

    def reset(value):
        for n, m in saved.items():
            rig.pose.bones[n].matrix_basis = m
        ops.write_path(sw, path, value)
        ops.upd(rig)

    def turn(name, axis, deg):
        p = rig.pose.bones[name]
        M = p.matrix.copy()
        h = M.translation.copy()
        ops.set_matrix(rig, p, Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h) @ M)

    def state(value):
        ops.write_path(sw, path, value)
        ops.upd(rig)
        return {n: (rig.pose.bones[n].head.copy(), rig.pose.bones[n].tail.copy()) for n in deforms}

    def miss(a, b):
        return round(max(max((a[n][0] - b[n][0]).length, (a[n][1] - b[n][1]).length) for n in a) * 1000, 3)

    rows = {}
    for name, up, low in (("bend", ((0, 0, 1), 0), 40), ("swung", ((0, 1, 0), 35), 70), ("out", ((0, 0, 1), -30), 30)):
        reset(fk_val)
        turn(fk["shoulder"], Vector(up[0]), up[1])
        turn(fk["elbow"], Vector((0, 0, 1)), -low)
        want = state(fk_val)
        ops.do_snap_fk_to_ik(bpy.context, D, part)
        rows["fk_to_ik_" + name] = miss(want, state(ik_val))
        reset(ik_val)
        p = rig.pose.bones[ik]
        M = p.matrix.copy()
        M.translation += Vector((-0.12, -0.08 if up[1] >= 0 else 0.08, 0.05 * up[1] / 35))
        ops.set_matrix(rig, p, M)
        want = state(ik_val)
        ops.do_snap_ik_to_fk(bpy.context, D, part)
        rows["ik_to_fk_" + name] = miss(want, state(fk_val))
    res[label] = rows
    print("KIT", label, rows)
json.dump(res, open(out, "w"), indent=1)
