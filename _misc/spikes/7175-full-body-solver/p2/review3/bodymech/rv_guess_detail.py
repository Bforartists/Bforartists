"""Review 3 (bodymech): which controls the guesser picks with all rules and without shape_stop, against two descriptions:
the agent's (results/run_<key>.json) and the same with neck -> 'neck' (the reviewer's). Nothing saved. Run via kw.py: -- <abs path> <key>"""
import bpy, sys, os, json
SP = r"C:\3D_Stuff\bfa_spikes\7175-full-body-solver"; sys.path.insert(0, os.path.join(SP, "review2")); sys.path.insert(0, os.path.join(SP, "p2")); sys.path.insert(0, SP)
from rigio import open_rig, find_armature
import guess_ablate as G
key = sys.argv[sys.argv.index("--") + 1:][0]
open_rig(key); rig = find_armature()
run = json.load(open(os.path.join(SP, "p2", "results", "run_%s.json" % key)))
fb = {j: tuple(v) for j, v in run["final"]["bone"].items()}; fc = dict(run["final"]["ctrl"])
fc2 = dict(fc); fc2["neck"] = "neck"
for flag in (True, False):
    G.FLAGS["shape_stop"] = flag
    gu, _ = G.guess(rig); sk, C = gu["skeleton"], gu["controls"]
    for name, desc in (("agent", fc), ("neck=neck", fc2)):
        ok = [j for j in G.JOINTS_BODY if j in sk and (sk[j]["bone"], sk[j]["end"]) == fb[j] and C[j]["control"] == desc[j]]
        print("GD %s shape_stop=%s desc=%s right %d" % (key, flag, name, len(ok)))
    print("GD %s shape_stop=%s wrong vs agent: %s" % (key, flag, [(j, C[j]["control"] if j in C else None, fc[j]) for j in G.JOINTS_BODY if not (j in sk and C[j]["control"] == fc[j])]))
