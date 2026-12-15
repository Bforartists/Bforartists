"""Review 2: which handle length does Blender really use for a TANGENT-handle bendy bone? recipe.fit_ease assumes
0.390464 x chord x ease for every unit. Blender (armature.cc, BKE_pchan_bbone_handles_compute) uses
chord x ease x cubic_tangent_factor_circle(t0, t1) / 0.75, which equals 0.390464 only when the two end tangents are 90 degrees apart
(1/3 for parallel tangents, 2/3 for opposite ones). Here: convert one unit with ease 1.0 (fit off) on several chains, read the drawn rest
curve (32 segments) and measure its distance to the cubic of each model (mm, max over the drawn points).
Run with QB_DIR=...  Writes results/r2_bbone_model_<tag>.json"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r2common import *
qb = load_addon()
sys.path.insert(0, HERE)
import importlib.util
spec = importlib.util.spec_from_file_location("r2fit", os.path.join(HERE, "r2_fit.py"))
SH = {}
src = open(os.path.join(HERE, "r2_fit.py")).read()
ns = {}
exec(src.split("SHAPES = {")[0].split("qb = load_addon()")[1].replace("BASE = dict(", "_B = dict("), dict(globals(), **ns), ns)  # arc()
exec("SHAPES = {" + src.split("SHAPES = {")[1].split("\n}\n")[0] + "\n}", dict(globals(), **ns), ns)
SHAPES = ns["SHAPES"]


def circle_factor(t0, t1):
    d = max(-1.0, min(1.0, t0.dot(t1)))
    if d > 1 - 1e-5:
        return 0.25 / 0.75
    if d < -1 + 1e-5:
        return 0.5 / 0.75
    a = math.acos(d) / 2
    return ((1 - math.cos(a)) / (math.sin(a) * 2)) / math.sin(a) / 0.75


def bez(p0, h0, h1, p1, n=400):
    t = np.linspace(0, 1, n)[:, None]
    return ((1 - t) ** 3) * p0 + 3 * ((1 - t) ** 2) * t * h0 + 3 * (1 - t) * (t ** 2) * h1 + (t ** 3) * p1


out = []
for shape in ("quarter_arc", "half_circle", "L_corner", "helix", "s12"):
    if shape == "s12":
        arm = open_fix("s12"); names = [b.name for b in arm.data.bones]
    else:
        arm, tube, names = build_chain_rig(SHAPES[shape](), radius=0.06, rings=90)
    select_edit(arm, set(names), names[-1]); push()
    op(action='CONVERT', units='ALL', segments_mode='FIXED', segments=32, ease_in=1.0, ease_out=1.0, handle_type='TANGENT', controls=True,
       stretch=True, keep_weights=True, fit_curve=False)
    to_mode(arm, 'POSE')
    for ease in (1.0, 1.5):
        b = [b for b in arm.data.bones if b.bbone_segments > 1][0]
        b.bbone_easein = b.bbone_easeout = ease
        bpy.context.view_layer.update()
        pb = arm.pose.bones[b.name]
        pts = np.array([list((pb.matrix @ pb.bbone_segment_matrix(i, rest=False)).translation) for i in range(b.bbone_segments + 1)])
        p0, p1 = Vector(b.head_local), Vector(b.tail_local)
        t0 = b.bbone_custom_handle_start.y_axis.normalized() if hasattr(b.bbone_custom_handle_start, "y_axis") else None
        t0 = (b.bbone_custom_handle_start.matrix_local.to_3x3() @ Vector((0, 1, 0))).normalized()
        t1 = (b.bbone_custom_handle_end.matrix_local.to_3x3() @ Vector((0, 1, 0))).normalized()
        chord = (p1 - p0).length
        row = dict(shape=shape, ease=ease, tangent_angle_deg=math.degrees(math.acos(max(-1, min(1, t0.dot(t1))))))
        for label, k in (("model_0.390464", 0.390464), ("model_circle_factor", circle_factor(t0, t1))):
            C = bez(np.array(p0), np.array(p0 + t0 * k * chord * ease), np.array(p1 - t1 * k * chord * ease), np.array(p1))
            d = np.sqrt(((pts[:, None, :] - C[None]) ** 2).sum(2)).min(1)
            row[label + "_max_mm"] = float(d.max() * 1000)
            row[label + "_factor"] = k
        out.append(row)
        print(row)
save("r2_bbone_model", out)
