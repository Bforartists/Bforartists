"""automap on the open file: -- <out json> <subject>; prints joints, stages, limits"""
import sys, os, json
CODE = os.environ["PUPPET_CODE"]; sys.path[:0] = [CODE + "/solver", CODE]
import bpy, numpy as np, automap, puppet as pp
A = sys.argv[sys.argv.index("--") + 1:]; out = A[0]; subj = A[1] if len(A) > 1 else "auto"
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
arm.location.x = 0.0; bpy.context.view_layer.update()  # AUTOCHECK: move the armature object to x=0
meshes = [o.name for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)]
m = automap.auto_map(arm, meshes, subj); json.dump(m, open(out, "w"), indent=1)
J = m["joints"]; J = dict(J) if isinstance(J, list) else J
print("AM joints", len(J), "kinds", {k: sum(1 for v in J.values() if v.get("kind") == k) for k in set(v.get("kind") for v in J.values())})
try:
    R = pp.Rig(out, os.environ["TEMP"]); sv = R.make_solver("puppet"); st = sv.st; S = R.S; nm = lambda L: [S.names[i] for i in L]
    print("AM STAGES g4", nm(st["g4"]), "g3", nm(st["g3"]), "g2", nm(st["g2"]), "top", S.names[st["top"]], "limbs", [(S.names[r], S.names[e]) for r, mm, e, L in sv.limb_chains], "has_limbs", st.get("has_limbs"))
    lo = np.degrees(np.asarray(S.lo)); hi = np.degrees(np.asarray(S.hi))
    for i, n in enumerate(S.names): print("AM LIM", n, "lo", np.round(lo[i]).tolist(), "hi", np.round(hi[i]).tolist())
except Exception as e:
    import traceback; traceback.print_exc(); print("AM STAGES ERROR", repr(e))
print("AM DONE")
