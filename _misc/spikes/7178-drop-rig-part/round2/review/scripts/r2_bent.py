"""R2: bends. The left arm of a body is posed in memory (vertex positions blended between rigid rotations about the shoulder and the
elbow, weights from the position along the arm; never saved), then the tube finder runs with the review camera. The reference joints
are posed with the same rotations.  -- <subject>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
import tube

subject = args()[0]
NAMES = {"biped_light": "BIPED Light", "biped_heavy": "BIPED Heavy", "body_female_stylized": "GEO-body_female_stylized", "body_male_stylized": "GEO-body_male_stylized"}
body = bpy.data.objects[NAMES[subject]]
for o in bpy.data.objects:
    if o.type == 'MESH' and o is not body:
        o.hide_viewport = True           # clothes and eyes would not follow the pose
refs = json.load(open(os.path.join(RV, "tmp", "refs_%s.json" % subject)))
L = {k: Vector(v) for k, v in refs["L"].items() if v}
tipref = L.get("finger_tip", L["hand_bone_tail"])
S, E, Wr = L["shoulder"], L["elbow"], L["wrist"]
axis = (Wr - S).normalized()
rest = [v.co.copy() for v in body.data.vertices]
tposed = abs(axis.z) < 0.3


def smooth(x, a, b):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def weights(p):
    """(shoulder weight, elbow weight) for a rest vertex (mesh local)"""
    d_arm = seg_dist(p, S - axis * 0.03, tipref)
    ws = we = 0.0
    if p.x > S.x - (0.03 if tposed else 0.0) and d_arm < (0.09 if tposed else 0.065):
        ws = smooth((p - S).dot(axis), -0.02, 0.04)
    if p.x > E.x - 0.02 and seg_dist(p, E - axis * 0.03, tipref) < (0.08 if tposed else 0.06):
        we = smooth((p - E).dot(axis), -0.03, 0.03)
    return ws, we


W = [weights(p) for p in rest]
FWD = Vector((0, -1, 0))      # the character faces -Y


def rot_to(a, b):
    return a.normalized().rotation_difference(b.normalized()).to_matrix()


def pose(sh_down_deg, el_deg, el_dir):
    """shoulder: turn the arm down by sh_down_deg (about the forward axis); elbow: turn the forearm by el_deg toward el_dir"""
    up_axis = axis.copy()
    if sh_down_deg:
        Rs = Matrix.Rotation(math.radians(sh_down_deg), 3, Vector((0, 1, 0)) if axis.x > 0 else Vector((0, -1, 0)))
    else:
        Rs = Matrix.Identity(3)
    E1 = S + Rs @ (E - S)
    a1 = (Rs @ axis).normalized()
    perp = (el_dir - a1 * el_dir.dot(a1)).normalized()
    fore = (a1 * math.cos(math.radians(el_deg)) + perp * math.sin(math.radians(el_deg))).normalized()
    Re = rot_to(a1, fore)
    J = dict(shoulder=S.copy(), elbow=E1.copy())
    J["wrist"] = E1 + Re @ (Rs @ (Wr - E))
    J["tip"] = E1 + Re @ (Rs @ (tipref - E))
    for v, p, (ws, we) in zip(body.data.vertices, rest, W):
        p1 = p.lerp(S + Rs @ (p - S), ws)
        p2 = p1.lerp(E1 + Re @ (p1 - E1), we)
        v.co = p2
    body.data.update()
    bpy.context.view_layer.update()
    return J


POSES = [("straight", 0, 0, FWD), ("el45_fwd", 0, 45, FWD), ("el90_fwd", 0, 90, FWD), ("el60_up", 0, 60, Vector((0, 0, 1))),
         ("sh45_el30_fwd", 45, 30, FWD), ("sh60_el60_fwd", 60, 60, FWD)]
if not tposed:
    POSES = [("straight", 0, 0, FWD), ("el45_fwd", 0, 45, FWD), ("el90_fwd", 0, 90, FWD)]
VIEWS = [("front", 0, 0), ("top", 0, 89.9), ("turn30", 30, 0), ("high_front", 0, 30), ("back34_arm", 135, 0)]
M = body.matrix_world
rng = random.Random(7)
rows = []
for pname, shd, eld, eldir in POSES:
    Jl = pose(shd, eld, eldir)
    Jw = {k: M @ v for k, v in Jl.items()}
    dg = bpy.context.evaluated_depsgraph_get()
    poly = [Jw["shoulder"], Jw["elbow"], Jw["wrist"], Jw["tip"]]
    target = M @ Vector((0, 0, 0.9))
    for vname, az, el in VIEWS:
        for mode in ("ortho", "persp"):
            cam = PixCam(target, az, el, mode, 5.0)
            for aim, p in (("upper_mid", (Jw["shoulder"] + Jw["elbow"]) / 2), ("elbow", Jw["elbow"]), ("forearm_mid", (Jw["elbow"] + Jw["wrist"]) / 2)):
                for k in range(7):
                    px = cam.px_of(p) if k == 0 else jitter_px(cam, p, rng)
                    o, d = cam.ray_px(*px)
                    r = tube.find_tube(dg, o, d, target=None, part="arm")
                    row = dict(pose=pname, view=vname, mode=mode, aim=aim, ok=r["ok"], reason=r["reason"], ms=r["ms"])
                    if r["ok"]:
                        jn = [q for _n, q, _s in r["joints"]]
                        row.update(e_sh=(jn[0] - Jw["shoulder"]).length * 1000, e_el=(jn[1] - Jw["elbow"]).length * 1000, e_wr=(jn[-2] - Jw["wrist"]).length * 1000,
                                   line_med=statistics.median(poly_dist(q, poly) * 1000 for q in r["points"]),
                                   bends=[round(b["angle_deg"], 1) for b in r["bends"]],
                                   root_ok=(jn[0] - Jw["shoulder"]).length < (jn[0] - Jw["tip"]).length)
                        row["right_limb"] = row["line_med"] < 40.0
                    rows.append(row)
    # summary per pose
    ok = [r for r in rows if r["pose"] == pname and r["ok"]]
    good = [r for r in ok if r["right_limb"]]
    n = sum(1 for r in rows if r["pose"] == pname)
    print("R2 %-14s found %3d/%3d right %3d root_ok %3d bend found %3d  median sh/el/wr %s" % (pname, len(ok), n, len(good), sum(r["root_ok"] for r in good),
          sum(1 for r in good if r["bends"]), [round(med([r[k] for r in good]) or -1) for k in ("e_sh", "e_el", "e_wr")]))
    for vname, _a, _e in VIEWS:
        g = [r for r in good if r["view"] == vname]
        print("     %-11s right %3d  bend %3d  sh/el/wr %s" % (vname, len(g), sum(1 for r in g if r["bends"]), [round(med([r[k] for r in g]) or -1) for k in ("e_sh", "e_el", "e_wr")]))
write_json("r2_bent_%s.json" % subject, dict(subject=subject, rows=rows, method="left arm posed in memory by blended rigid rotations; reference joints posed alike"))
