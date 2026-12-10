"""reviewer probe: hinge set-up of the Mixamo map in the kit (bend0, flex sign, axis, limits), rest bends, and the direction a positive bend moves the limb end."""
import sys, os, math
CODE = os.environ["PUPPET_CODE"]
for p in (CODE + "/solver", CODE): sys.path.insert(0, p)
import numpy as np, puppet as pp
mp = sys.argv[sys.argv.index("--") + 1]
R = pp.Rig(mp, os.environ["TEMP"]); S = R.S
print("fwd", np.round(R.fwd, 3), "up", np.round(R.up, 3), "K", R.K)
lat = np.cross(R.up, R.fwd)
for n in ("farm_L", "farm_R", "shin_L", "shin_R"):
    j = S.idx[n]; a = int(S.parent[j]); ax_w = S.Q[j] @ S.hinge_axis_loc[j]
    c = [k for k in range(S.N) if S.parent[k] == j and not S.is_end[k]][0]
    print(n, "bend0_deg %.2f" % math.degrees(S.bend0[j]), "flex_sign", S.flex_sign[j], "hlo/hhi_deg %.1f %.1f" % (math.degrees(S.hlo[j]), math.degrees(S.hhi[j])),
          "axis_world fwd/lat/up", np.round([ax_w @ R.fwd, ax_w @ lat, ax_w @ R.up], 3))
    for sg in (+1, -1):
        rv = np.zeros((S.N, 3)); rv[j] = S.hinge_axis_loc[j] * math.radians(20) * sg * S.flex_sign[j]
        P = S.fk(S.P0[0], rv)[0]; d = P[c] - S.P0[c]
        print("   %s20deg flex: child moves fwd %.0f lat %.0f up %.0f mm (mid joint dir from root-end line: fwd %.0f up %.0f lat %.0f)" % ("+" if sg > 0 else "-", d @ R.fwd * 1e3, d @ lat * 1e3, d @ R.up * 1e3,
              *(lambda q: (q @ R.fwd * 1e3, q @ R.up * 1e3, q @ lat * 1e3))((P[j] - P[a]) - ((P[j] - P[a]) @ (P[c] - P[a])) / np.linalg.norm(P[c] - P[a]) ** 2 * (P[c] - P[a]))))
# rest offsets of the mid joints from the root-end line (mm)
for r, m, e in (("uarm_L", "farm_L", "hand_L"), ("uarm_R", "farm_R", "hand_R"), ("thigh_L", "shin_L", "foot_L"), ("thigh_R", "shin_R", "foot_R")):
    P = S.P0; a, b, c = P[S.idx[r]], P[S.idx[m]], P[S.idx[e]]; d = (c - a) / np.linalg.norm(c - a); q = (b - a) - ((b - a) @ d) * d
    print("rest", m, "offset from line fwd %.1f up %.1f lat %.1f mm" % (q @ R.fwd * 1e3, q @ R.up * 1e3, q @ lat * 1e3))
print("stages", {k: (sorted(S.names[i] for i in v) if isinstance(v, (list, set)) else S.names[v]) for k, v in SP.derive_stages(S, R.up).items()} if (SP := __import__("solve_puppet")) else None)
print("masses", {S.names[i]: round(float(x), 3) for i, x in enumerate(R.joint_masses())})
print("limits box", {S.names[i]: (np.round(S.lo[i], 2).tolist(), np.round(S.hi[i], 2).tolist()) for i in S.dof_joints if not S.is_hinge[i]})
