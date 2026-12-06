"""Review 2: how much of the guess score comes from the rules added while looking at these six rigs?
Runs the copied guesser (guess_ablate.py) with rules switched off and scores it like run_rig.py does (deform bone and control
both equal to the spike's final, hand-corrected description). Also checks the translation control choice.
Run: bforartists.exe -b --factory-startup --python rv_guess_ablate.py -- <key> <blend path or ''>"""
import bpy, sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); SP = os.path.dirname(os.path.dirname(HERE)); REV = os.path.join(SP, "review2")
sys.path.insert(0, REV); sys.path.insert(0, os.path.join(SP, "p2")); sys.path.insert(0, SP)
import rigio
rigio.RIGS["mixamo"] = dict(path="D:/LIBRARY/RIGS/Mixamo/xbot.fbx", kind="fbx")
from rigio import open_rig, find_armature
import guess_ablate as G
a = sys.argv[sys.argv.index("--") + 1:]
key, src = a[0], (a[1] or None)
open_rig(key, src); rig = find_armature()
run = json.load(open(os.path.join(SP, "p2", "results", "run_%s.json" % key)))
fb = {j: tuple(v) for j, v in run["final"]["bone"].items()}; fc = run["final"]["ctrl"]
RULES = ["shape_stop", "ik_overlay", "parent_tweak", "parent_chain", "nondeform_fallback", "fitted_words"]
def score():
    gu, _ = G.guess(rig); sk, C = gu["skeleton"], gu["controls"]
    ok = [j for j in G.JOINTS_BODY if j in sk and (sk[j]["bone"], sk[j]["end"]) == fb[j] and C[j]["control"] == fc[j]]
    okb = [j for j in G.JOINTS_BODY if j in sk and (sk[j]["bone"], sk[j]["end"]) == fb[j]]
    return len(ok), len(okb), len(gu["switches"])
out = {}
for r in RULES: G.FLAGS[r] = True
out["all rules (spike final code)"] = score()
for r in RULES:
    G.FLAGS[r] = False; out["without " + r] = score(); G.FLAGS[r] = True
for r in RULES: G.FLAGS[r] = False
out["none of the added rules"] = score()
for k, v in out.items(): print("ABL %-8s %-34s right(bone+ctrl) %2d  right bone %2d  switches %d" % (key, k, *v))
