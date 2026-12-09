"""Why does Reconnect Rig change the pose? Switch values set (not keyed) to IK, IK action keyed; press at a frame;
look at the switch drivers and constraint values afterwards.  usage: reconnect_diag.py <frame> <keyed|set> <out>"""
import bpy, json, math, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv import *
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rebuild_keys.py")).read())

A = args(); f = int(A[0]); keyed = A[1] == "keyed"; out = A[2]
R = {"addon": enable_addon()}
rig = rig_obj(); pb = rig.pose.bones
key_all(rig, keyed, ik_only=True)
before = record(rig)


def drv_state():
    s = {}
    for fc in rig.animation_data.drivers:
        if "influence" in fc.data_path:
            try:
                val = rig.path_resolve(fc.data_path)
            except Exception:
                val = "unresolved"
            s[fc.data_path] = (fc.driver.is_valid, round(val, 3) if isinstance(val, float) else val)
    return s


bpy.context.scene.frame_set(f); upd()
st0 = {(p.name, c.name): (getattr(c, "pole_angle", None), c.inverse_matrix.copy() if c.type == "CHILD_OF" else None) for p in pb for c in p.constraints}
R["drivers_before"] = {k: v for k, v in list(drv_state().items())[:3]}
activate(rig); bpy.ops.mr.reconnect_rig(); bpy.ops.object.mode_set(mode="OBJECT")
st = drv_state(); R["drivers_invalid_after"] = sum(1 for v in st.values() if not v[0]); R["drivers_after_sample"] = dict(list(st.items())[:3])
after = record(rig)
R["deform_change"] = rdiff(before, after)
# Child Of and pole angle: put back the build-time values by re-running the inverse at rest? first: just re-validate drivers
for fc in rig.animation_data.drivers:
    fc.driver.is_valid = True
rig.update_tag(); upd()
R["deform_change_after_revalidating_drivers"] = rdiff(before, record(rig))
changed = []
for p in pb:
    for c in p.constraints:
        k = (p.name, c.name)
        if k not in st0:
            changed.append(("new", k)); continue
        pa, inv = st0[k]
        if pa is not None and abs(pa - c.pole_angle) > 1e-6:
            changed.append(("pole_angle", k, round(math.degrees(pa), 3), round(math.degrees(c.pole_angle), 3)))
        if inv is not None and max(abs(inv[i][j] - c.inverse_matrix[i][j]) for i in range(4) for j in range(4)) > 1e-6:
            changed.append(("childof_inverse", k, round((inv.translation - c.inverse_matrix.translation).length * 1000, 2)))
R["constraint_changes"] = changed
for p in pb:
    for c in p.constraints:
        k = (p.name, c.name)
        if k in st0:
            pa, inv = st0[k]
            if pa is not None: c.pole_angle = pa
            if inv is not None: c.inverse_matrix = inv
rig.update_tag(); upd()
R["deform_change_after_restoring_pole_angles_and_childof_inverses"] = rdiff(before, record(rig))
dump(R, out); print("DIAG", json.dumps(R, default=str)[:1500])
