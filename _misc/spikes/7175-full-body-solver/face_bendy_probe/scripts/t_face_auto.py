"""Rigify human + face, the kit's automatic map (deform bones only). bforartists -b rig.blend --python t_face_auto.py -- <outdir>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, json, time, traceback
import fb, bm
from fb import C
OUT = sys.argv[sys.argv.index("--") + 1]; os.makedirs(OUT, exist_ok=True)
arm = bpy.data.objects["RIGIFY HUMAN FACE"]; meshes = [o for o in bpy.data.objects if o.type == 'MESH']; head = bpy.data.objects["M head"]
m = fb.make_map(arm=arm, meshes=[o.name for o in meshes], subject="rigify_auto"); R = fb.start(m, "face_auto"); S = R.S
RES = dict(n_joints=S.N, n_roots=sum(1 for p in S.parent if p < 0), n_written_controls=len(m["fk"]), n_constraint_bones=len(R._cbones))
import check_map; ov = check_map.override_scan(R); RES["override_scan_replaced"] = len(ov); RES["override_scan_total_written"] = len(m["fk"])
RES["root_choice"] = m["size"]["root"]; RES["translate"] = m.get("translate"); RES["mesh_follow_n"] = len(m["mesh_follow"])
def snapch():
    return {p.name: (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler)) for p in R.pb}
def changed_channels(a, b, thr=1e-6):
    out = []
    for k in a:
        d = max(max(abs(x - y) for x, y in zip(a[k][i], b[k][i])) for i in range(3))
        if d > thr: out.append(k)
    return out
fb.CAPS.update(settle=40, polish=10)
def J(n): return S.idx[n]
def jn_of(bone):
    return bone + ".tip" if (bone + ".tip") in S.idx else bone
def case(name, jn, off, pins=(), n=12):
    try:
        fb.reset(); bpy.context.view_layer.update()
        for p in pins: C.toggle(p, "PIN_LOC", C.get_pose()[0])
        ch0 = snapch(); me0 = bm.evaluated_mesh(head)
        r = fb.drag_joint(jn, off, n=n); ch1 = snapch(); me1 = bm.evaluated_mesh(head)
        j = J(jn); P0 = r["state0"]["P"]; P1 = r["state1"]["P"]; mv = np.linalg.norm(P1 - P0, axis=1) * 1e3
        vi = int(np.argmin(np.linalg.norm(me0 - P0[j], axis=1))); tgt = P0[j] + np.asarray(off)
        chs = changed_channels(ch0, ch1)
        out = dict(joint=jn, asked_mm=round(float(np.linalg.norm(off) * 1e3), 1), joint_moved_mm=round(float(mv[j]), 2), miss_mm=round(float(np.linalg.norm(P1[j] - tgt) * 1e3), 2),
                   solver_miss_mm=round(r["solver_miss_mm"], 2), n_joints_moved_gt1mm=int((mv > 1).sum()), n_joints_moved_gt0_1mm=int((mv > 0.1).sum()), top_moved=sorted([(S.names[i], round(float(mv[i]), 1)) for i in range(S.N) if mv[i] > 1 and i != j], key=lambda x: -x[1])[:6],
                   mesh_vertex_nearest_joint_moved_mm=round(float(np.linalg.norm(me1[vi] - me0[vi]) * 1e3), 2), mesh_max_moved_mm=round(float(np.linalg.norm(me1 - me0, axis=1).max() * 1e3), 2),
                   channels_written=len(chs), channels_written_sample=chs[:8], step_ms_med=round(r["step_ms_med"], 1), step_ms_p95=round(r["step_ms_p95"], 1), step_ms_max=round(r["step_ms_max"], 1),
                   pins={p: round(float(np.linalg.norm(P1[J(p)] - P0[J(p)]) * 1e3), 2) for p in pins})
        RES[name] = out; print(name, json.dumps(out)[:600], flush=True)
    except Exception as e:
        traceback.print_exc(); RES[name] = dict(error=repr(e), tb=traceback.format_exc()[-500:]); print(name, "ERROR", repr(e), flush=True)
case("jaw_open", jn_of("DEF-jaw"), (0, 0.01, -0.03))
case("tongue_tip_out", jn_of("DEF-tongue.002"), (0, -0.02, 0))
case("lip_corner_L_out", jn_of("DEF-lip.T.L.001"), (0.02, 0, 0))
case("lip_upper_L_up", jn_of("DEF-lip.T.L"), (0, 0, 0.01))
case("brow_L_up", jn_of("DEF-brow.T.L.003"), (0, 0, 0.015))
case("ear_L_out", jn_of("DEF-ear.L.004"), (0.03, 0, 0))
case("head_tip_up_pin_chest", jn_of("DEF-spine.006"), (0, -0.05, 0.03))
case("hand_L_up", jn_of("DEF-hand.L"), (0, 0, 0.2))
case("foot_L_fwd", jn_of("DEF-foot.L"), (0, -0.15, 0.1))
RES["eye_joint"] = [n for n in S.names if "eye" in n]
case("jaw_open_pin_lipcorner", jn_of("DEF-jaw"), (0, 0.01, -0.03), pins=(jn_of("DEF-lip.T.L.001"),))
# pin slip + neighbours
fb.jd(os.path.join(OUT, "face_auto.json"), RES); print("DONE")
