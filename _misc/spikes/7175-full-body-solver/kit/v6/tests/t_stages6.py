"""print the staged groups the kit derives for the open file with the plain automatic map (or map=...): item 5 (chains, equal branches at the root)"""
import sys, os, json
HERE6 = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/"); CODE = os.environ.get("PUPPET_CODE", HERE6 + "/../code").replace("\\", "/")
sys.path[:0] = [HERE6, CODE + "/solver", CODE]
import bpy, puppet as pp, plain5
A = sys.argv[sys.argv.index("--") + 1:]; OPT = dict(a.split("=", 1) for a in A if "=" in a)
if OPT.get("map"): mp = OPT["map"]
else:
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    mp = os.path.join(os.environ.get("TEMP", "."), "m.json"); json.dump(plain5.auto_map(arm, meshes), open(mp, "w"))
R = pp.Rig(mp, os.environ.get("TEMP", ".")); sv = R.make_solver("puppet"); st = sv.st; S = R.S; nm = lambda L: [S.names[i] for i in L]
print("STAGES", OPT.get("tag", ""), "height", round(R.height, 3), "g4", nm(st["g4"]), "g3", nm(st["g3"]), "g2", nm(st["g2"]), "top", S.names[st["top"]], "limbs", [(S.names[r], S.names[e]) for r, m, e, L in sv.limb_chains], "spring", sv.spring, "has_limbs", st.get("has_limbs"))
