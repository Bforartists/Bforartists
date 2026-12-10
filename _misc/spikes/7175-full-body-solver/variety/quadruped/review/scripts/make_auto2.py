"""Reviewer: run auto_map2 (and the old plain5.auto_map for comparison) on the open plain rig, write the maps, load each with the frozen kit and print the structure the solver derives
(root, stages, trunk set, limb chains, hinges, limits, K, scale, default pins). usage: -- <subject tag> <out dir> [opt=k:v,...]"""
import sys, os, json
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/code")).replace("\\", "/")
HERE = os.path.dirname(os.path.abspath(__file__))
for p in (CODE + "/solver", CODE, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_3/code"), HERE):
    if p not in sys.path: sys.path.insert(0, p)
import bpy, numpy as np
import puppet as pp, plain5
import auto_map2 as AM
A = sys.argv[sys.argv.index("--") + 1:]
TAG, OUT = A[0], A[1]
opts = {}
for a in A[2:]:
    if a.startswith("opt="):
        for kv in a[4:].split(","):
            k, v = kv.split(":"); opts[k] = (v == "1") if v in ("0", "1") else float(v)
os.makedirs(OUT, exist_ok=True)
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
meshes = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)]
m2, G = AM.auto_map2(arm, meshes, TAG, opts)
p2 = os.path.join(OUT, "%s_auto2.json" % TAG); json.dump(m2, open(p2, "w"), indent=1)
m1 = plain5.auto_map(arm, [o.name for o in meshes], TAG)
p1 = os.path.join(OUT, "%s_auto1.json" % TAG); json.dump(m1, open(p1, "w"), indent=1)


def struct(mp):
    R = pp.Rig(mp, os.environ.get("TEMP", ".")); S = R.S; sol = R.make_solver("puppet"); st = sol.st; nm = lambda i: S.names[i]
    o = dict(N=S.N, dof=int(S.total_dof), K=R.K, height=round(R.height, 4), scale=round(R.scale, 4), root=nm(0), top=nm(st["top"]),
             g4=[nm(i) for i in st["g4"]], g3=[nm(i) for i in st["g3"]], g2=[nm(i) for i in st["g2"]], trunk=sorted(nm(i) for i in st["trunk_set"]),
             limbs=[(nm(r), nm(mm), nm(e), round(L, 3)) for r, mm, e, L in sol.limb_chains], arm_roots=[nm(i) for i in sol.arm_roots],
             hinge=[nm(i) for i in range(S.N) if S.is_hinge[i]], limited=[nm(i) for i in range(S.N) if (np.abs(S.lo[i]) < 3.0).any()],
             default_pins=R.map["pins"]["default"])
    # rest bend direction of every hinge (the side it may bend to): flex sign and range in degrees
    o["hinge_range_deg"] = {nm(i): [round(float(np.degrees(S.hlo[i])), 1), round(float(np.degrees(S.hhi[i])), 1), int(S.flex_sign[i])] for i in range(S.N) if S.is_hinge[i]}
    return o


out = dict(tag=TAG, guesses=G, auto2=struct(p2), auto1=struct(p1), auto2_extra=m2["_auto2"])
json.dump(out, open(os.path.join(OUT, "%s_struct.json" % TAG), "w"), indent=1, default=str)
for g in G: print("GUESS", g["item"], ":", g["what"])
for k in ("auto1", "auto2"):
    s = out[k]; print("==", k, "N", s["N"], "dof", s["dof"], "K", s["K"], "height", s["height"], "scale", s["scale"], "root", s["root"], "top", s["top"])
    print("   g4", s["g4"], "g3", s["g3"], "g2", s["g2"]); print("   trunk", s["trunk"]); print("   limbs", s["limbs"]); print("   arm_roots", s["arm_roots"])
    print("   hinges", s["hinge_range_deg"]); print("   limited", len(s["limited"]), "pins", s["default_pins"])
