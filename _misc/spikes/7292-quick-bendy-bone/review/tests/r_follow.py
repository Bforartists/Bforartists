"""Review of #7292: does the bound tube follow the bendy bones in the pose of the window picture (s12, 2 units, every control
but the first turned -25 deg about its own Y axis, the last control moved 0.25 along its Y)? Distance from every ring centre
of the evaluated tube to the evaluated B-Bone curves (segment joints from PoseBone.bbone_segment_matrix), in mm.
Args after "--": <orig|patched>. Writes review/results/r_follow_<which>.json."""
import os, sys, json, math
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); REV = os.path.dirname(HERE); WORK = os.path.dirname(REV)
sys.path.insert(0, os.path.join(WORK, "tests"))
from common import *
which = sys.argv[sys.argv.index("--") + 1]
sys.path.insert(0, WORK if which == "orig" else os.path.join(REV, "code_patched"))
import bfa_quick_bendy as qb
qb.register()
BASE = dict(units='COUNT', unit_count=2, segments_mode='AUTO', segments=8, segment_length=0.0, ease_in=1.0, ease_out=1.0, handle_type='TANGENT',
            controls=True, control_length=0.15, stretch=True, keep_volume=False, keep_weights=True, action='CONVERT', grow_from='TAIL', grow_length=0.0)
out = {}
for label, twist, pull in (("rest", 0.0, 0.0), ("twist -25 deg, pull 0.25", -25.0, 0.25), ("bend 30 deg about X, pull 0.25", None, 0.25)):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "s12.blend"))
    arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
    convert(arm, **BASE)
    to_mode(arm, 'POSE')
    ctrls = sorted([b.name for b in arm.data.bones if not b.use_deform], key=lambda n: arm.data.bones[n].head_local.z)
    for n in ctrls[1:]:
        pb = arm.pose.bones[n]; pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0.0, math.radians(twist), 0.0) if twist is not None else (math.radians(30.0), 0.0, 0.0)
    arm.pose.bones[ctrls[-1]].location = (0.0, pull, 0.0)
    bpy.context.view_layer.update()
    V = eval_verts(tube)
    C = ring_centres(V, tube["rings"], tube["sides"])
    # B-Bone curve points in world space
    pts = []
    for b in sorted([b for b in arm.data.bones if b.use_deform], key=lambda b: b.head_local.z):
        pb = arm.pose.bones[b.name]
        for i in range(b.bbone_segments + 1):
            m = pb.bbone_segment_matrix(i, rest=False)
            pts.append(arm.matrix_world @ (pb.matrix @ m).translation)
    P = np.array([list(p) for p in pts])

    def dist(c):
        best = 1e9
        for a, b in zip(P[:-1], P[1:]):
            ab = b - a; t = np.clip(np.dot(c - a, ab) / max(np.dot(ab, ab), 1e-12), 0, 1)
            best = min(best, float(np.linalg.norm(c - (a + t * ab))))
        return best
    d = np.array([dist(c) for c in C[2:-2]])                  # the end rings sit beyond the curve ends
    out[label] = dict(ring_centre_to_bbone_curve_mean_mm=float(d.mean() * 1000), max_mm=float(d.max() * 1000),
                      tube_radius_mm=100.0, curve_points=len(P))
    print(label, out[label], flush=True)
with open(os.path.join(REV, "results", "r_follow_%s.json" % which), "w") as fh:
    json.dump(out, fh, indent=1)
