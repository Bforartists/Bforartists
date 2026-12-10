"""Why does a quaternion body-control spin 0 -> 400 deg still change other frames in v4.1? Print the curve value and length at frame 11 before the drag,
the key the tool writes at 11, and the mesh/legs change at other frames when only the key at 11 is replaced by the pre-drag curve value (a control: the same key without the drag)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv4 import *
legs = [S.idx[j] for ln in ("leg_L", "leg_R") for j in R.limbs[ln]["joints"]]


def spin_q(c, a1, a21):
    pb = PB[c]
    for f, a in ((1, a1), (21, a21)):
        r = math.radians(a); pb.rotation_quaternion = Quaternion((math.cos(r / 2), 0.0, 0.0, math.sin(r / 2))); pb.keyframe_insert("rotation_quaternion", frame=f, group=c)
    R.vl.update()


def curve(c, f):
    v = {}
    for fc in R._fcurves():
        if fc.data_path == 'pose.bones["%s"].rotation_quaternion' % c: v[fc.array_index] = fc.evaluate(f)
    return [v[i] for i in range(4)]


def keyvals(c):
    out = {}
    for fc in R._fcurves():
        if fc.data_path == 'pose.bones["%s"].rotation_quaternion' % c:
            for kp in fc.keyframe_points: out.setdefault(int(round(kp.co.x)), {})[fc.array_index] = round(kp.co.y, 4)
    return {f: [v[i] for i in range(4)] for f, v in sorted(out.items())}


def sample():
    o = []
    for f in range(1, 22): sc.frame_set(f); o.append((R.joint_world()[0].copy(), rt.mesh_points(R).copy()))
    return o


res = {}
for a21 in (400.0, 300.0, 200.0, 100.0):
    zero(); spin_q(TR, 0, a21); written = [it[0] for it in R.plan("keep")]
    for f in (1, 21): sc.frame_set(f); R.vl.update(); R.key_controls(written, f, switch_props=False)
    sc.frame_set(11); R.vl.update(); base = sample(); cv = curve(TR, 11); sc.frame_set(11)
    d = drag("hand", n=10, keep_state=True); sess = d["_sess"]; R.key_controls(sess.controls, 11, switch_props=False)
    after = sample(); k = keyvals(TR)
    m = max(rt.maxd(b[1], a[1]) for i, (b, a) in enumerate(zip(base, after), 1) if i != 11)
    lg = max(float(np.linalg.norm(a[0][legs] - b[0][legs], axis=1).max() * 1e3) for i, (b, a) in enumerate(zip(base, after), 1) if i != 11)
    r = dict(spin_deg=a21, curve_at_11_before=[round(x, 4) for x in cv], curve_length_at_11=float(np.linalg.norm(cv)), keys_after=k, other_frames_mesh_max=m, other_frames_legs_max=lg)
    res["spin_to_%d" % a21] = r
    log("SPIN 0->%3d deg: curve at 11 before %s (length %.3f); keys after %s; other frames mesh %.1f legs %.1f" % (a21, r["curve_at_11_before"], r["curve_length_at_11"], k, m, lg))
zero(); dump("diag_bodyspin.json", res)
