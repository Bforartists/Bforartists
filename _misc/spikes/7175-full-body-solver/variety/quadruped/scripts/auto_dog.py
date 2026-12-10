"""What does the automatic map (plain5.auto_map, nothing typed in) make of the plain quadruped? usage: -- <out json> [map out]"""
import sys, os, json
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/code")).replace("\\", "/")
for p in (CODE + "/solver", CODE, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_3/code")):
    if p not in sys.path: sys.path.insert(0, p)
import bpy, numpy as np
import puppet as pp, plain5
import solve_puppet as SP
A = sys.argv[sys.argv.index("--") + 1:]
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
m = plain5.auto_map(arm, meshes, "dog_plain")
mp = A[1] if len(A) > 1 else A[0].replace(".json", "_map.json"); json.dump(m, open(mp, "w"), indent=1)
R = pp.Rig(mp, os.environ.get("TEMP", ".")); S = R.S
sol = R.make_solver("puppet")
st = sol.st
nm = lambda i: S.names[i]
out = dict(N=S.N, K=R.K, height=R.height, scale=R.scale, root=nm(0), names=S.names)
out["stage_g2"] = [nm(i) for i in st["g2"]]; out["stage_g3"] = [nm(i) for i in st["g3"]]; out["stage_g4"] = [nm(i) for i in st["g4"]]
out["trunk_set"] = sorted(nm(i) for i in st["trunk_set"]); out["top"] = nm(st["top"])
out["limb_chains"] = [(nm(r), nm(mm), nm(e), round(L, 3)) for r, mm, e, L in sol.limb_chains]
out["arm_roots"] = [nm(i) for i in sol.arm_roots]
mass = R.joint_masses(); out["mass"] = {nm(i): round(float(mass[i]), 4) for i in range(S.N)}
out["mass_by_part"] = {}
out["hinge"] = [nm(i) for i in range(S.N) if S.is_hinge[i]]
out["dof_joints"] = len(S.dof_joints)
json.dump(out, open(A[0], "w"), indent=1)
print("STAGES g4(root group)", out["stage_g4"], "g3(spine)", out["stage_g3"], "g2", out["stage_g2"], "top", out["top"])
print("TRUNK_SET", out["trunk_set"]); print("LIMBS", out["limb_chains"]); print("ARM_ROOTS", out["arm_roots"]); print("N", S.N, "height", R.height, "K", R.K, "scale", R.scale)
