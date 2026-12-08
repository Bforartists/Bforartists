# own extra check (not part of the kit): do keyed Euler curves jump between keys after puppet drags?
import sys, os, json, math
sys.path.insert(0, "<work>/engines/arp/code")
import bpy, numpy as np
import puppet as pp
A = sys.argv[sys.argv.index("--") + 1:]
R = pp.Rig(A[0], A[1]); S = R.S
sc = bpy.context.scene
out = {}
for mode in ("fk", "ik"):
    R.clear_animation(); R.reset_pose(None); R.set_mode(mode); sc.frame_set(1)
    slv = R.make_solver("press"); names = [it[0] for it in R.plan(mode)]
    seq = [("crouch", 1.0), ("reach", 1.0), ("twist", 1.0), ("step", 1.0), ("crouch", 0.5), ("reach", 0.5), ("twist", 0.5), ("reach", 1.0)]
    for i, (scn, size) in enumerate(seq):
        R.reset_pose(None); R.set_mode(mode)
        p = pp.solve_drag(R, slv, R.scenario(scn, size))[0]; R.fit(p, mode)
        for c in names: R.key_controls([c], 1 + 10 * i, switch_props=False)
    rows = []; flips = []
    for fc in R._fcurves():
        if "rotation_euler" in fc.data_path:
            v = [kp.co[1] for kp in fc.keyframe_points]
            d = [abs(math.degrees(v[k + 1] - v[k])) for k in range(len(v) - 1)]
            rows.append((fc.data_path, fc.array_index, max(d) if d else 0.0))
    big = [r for r in rows if r[2] > 150]
    out[mode] = dict(euler_curves=len(rows), max_step_deg=max([r[2] for r in rows] or [0]), curves_over_150_deg=big,
                     top5=sorted(rows, key=lambda r: -r[2])[:5])
    R.clear_animation(); R.reset_pose(None)
json.dump(out, open(A[2], "w"), indent=1)
