import sys, os
CODE = os.environ["PUPPET_CODE"]; sys.path[:0] = [CODE + "/solver", CODE]
import bpy, puppet as pp
mp = sys.argv[sys.argv.index("--") + 1]
R = pp.Rig(mp, os.environ["TEMP"]); sv = R.make_solver("puppet"); st = sv.st; S = R.S; nm = lambda L: [S.names[i] for i in L]
print("AM STAGES g4", nm(st["g4"]), "g3", nm(st["g3"]), "g2", nm(st["g2"]), "top", S.names[st["top"]], "limbs", [(S.names[r], S.names[e]) for r, mm, e, L in sv.limb_chains])
