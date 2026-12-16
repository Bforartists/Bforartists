# SPDX-License-Identifier: GPL-2.0-or-later
"""Review: compares results/h9_pose_bfa.json with results/h9_pose_blender.json (bone matrices: translation mm, axis angle deg; vertices mm) and writes results/h9_compare.json.
Plain Python, no Blender."""
import json, math, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = json.load(open(os.path.join(R, "results", "h9_pose_bfa.json")))
B = json.load(open(os.path.join(R, "results", "h9_pose_blender.json")))
out = dict(programs=[A["program"], B["program"]], poses={})
for pose in A:
    if pose == "program":
        continue
    mm = deg = vmm = 0.0
    for n, ma in A[pose]["bones"].items():
        mb = B[pose]["bones"][n]
        mm = max(mm, math.dist([ma[i][3] for i in range(3)], [mb[i][3] for i in range(3)]) * 1000)
        for col in range(3):
            u = [ma[i][col] for i in range(3)]; v = [mb[i][col] for i in range(3)]
            nu, nv = math.hypot(*u), math.hypot(*v)
            c = max(-1.0, min(1.0, sum(x * y for x, y in zip(u, v)) / max(nu * nv, 1e-12)))
            deg = max(deg, math.degrees(math.acos(c)))
    for p, q in zip(A[pose]["verts"], B[pose]["verts"]):
        vmm = max(vmm, math.dist(p, q) * 1000)
    moved = max(math.dist(p, q) for p, q in zip(A[pose]["verts"], A["rest"]["verts"])) * 1000
    out["poses"][pose] = dict(bone_mm=round(mm, 5), bone_deg=round(deg, 5), verts_mm=round(vmm, 5), verts_moved_by_pose_mm=round(moved, 2), bones=len(A[pose]["bones"]))
json.dump(out, open(os.path.join(R, "results", "h9_compare.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
