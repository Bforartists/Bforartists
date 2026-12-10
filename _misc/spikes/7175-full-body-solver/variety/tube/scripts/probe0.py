import sys, os, json
CODE = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/code")
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/")
for p_ in (V + "scripts", CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy, numpy as np
import puppet as pp, plain5
import solve_puppet as SP
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
m = plain5.auto_map(arm, meshes, "x"); mp = os.environ["TEMP"] + "/m.json"; json.dump(m, open(mp, "w"))
R = pp.Rig(mp, os.environ["TEMP"]); S = R.S
print("N", S.N, "height", R.height, "K", R.K, "scale", R.scale)
st = SP.derive_stages(S, R.up, None)
print("stages", {k: ([S.names[i] for i in v] if isinstance(v, (list, set)) else S.names[v]) for k, v in st.items()})
sol = R.make_solver("puppet")
print("limb_chains", sol.limb_chains)
pose = R.read_pose()[0]
print("mass", np.round(R.joint_masses(), 3))
tip = S.idx[S.names[-1]]
dj = [i for i in range(S.N) if S.is_end[i]][0]
print("dragged", S.names[dj], pose.P[dj])
sess = pp.DragSession(R, sol, "fk", pinned=[]).press(pose.copy(), dj, pin_specs=[dict(joint=S.names[0], kind="loc")], locks=[], authored=False)
tgt = pose.P[dj] + np.array([0, 0.5, 0.2])
for k in range(10):
    sess.step(pose.P[dj] + (tgt - pose.P[dj]) * (k + 1) / 10)
P1, D1 = R.joint_world()
print("miss", np.linalg.norm(P1[dj] - tgt) * 1e3, "pending", sess.pending, "tight", sess.is_tight)
print(np.round(P1, 3))
