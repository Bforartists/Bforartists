"""One-piece limbs: how clear the bend that was read is (degrees) against how far it is from the true joint, per limb (drops at 5 places). Also the question count of the hidden-limb rule."""
import sys, os, json
sys.dont_write_bytecode = True
_H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = os.path.dirname(os.path.dirname(_H))
sys.path.insert(0, os.path.join(W, "tests"))
from flib import *
register(); CH = os.path.join(os.path.dirname(W), "shared_input", "cc0_cutouts"); S = json.load(open(os.path.join(CH, "SPLIT.json"))); D = dict(arm="Part Arm", leg="Part Leg")
seen = []; old = FC._bend_in
def spy(pts, arc, lo, hi, least):
    r = old(pts, arc, lo, hi, least); seen.append((least, r and round(r[1], 1), r and round(float(r[0] / arc[-1]), 2))); return r
FC._bend_in = spy
def run(tag, limbs, n):
    for limb, J in limbs.items():
        L = sum((b - a).length for a, b in zip(J, J[1:])); done = set()
        for a, b in zip(J, J[1:]):
            for f in (.3, .5, .7):
                seen.clear(); p = a.lerp(b, f); k = limb[:3]; st = state(defn(D[k]), k, p + n * 40, -n); m = st.get("flat")
                if not m or 1 not in m["ask"]: continue
                b1 = [x for x in seen if x[0] == FC.BEND]
                P = FU.world_joints(m); d = P[1] - J[1]; e = (d - n * d.dot(n)).length / L * 100
                key = (tuple(b1[-1:]), round(e, 1), tuple(m["ask"]), round(FC.visible_share(m["F"], [m["F"].by_id[i] for i in m["chosen"]]), 2), len(m["chosen"]))
                if key not in done: done.add(key); print("RES", tag, limb, "bend (least, degrees, place):", b1[-1:], "| elbow/knee off %.1f %%" % e, "| asked", m["ask"], "| in sight", key[3], "| pieces", len(m["chosen"]), flush=True)
for i, c in enumerate(S["tune"] + S["holdout"], 1):
    open_blend(os.path.join(CH, "characters", c, c + ".blend")); T = json.load(open(os.path.join(CH, "characters", c, c + ".json")))
    run("real %d" % i, {l: [Vector(v["co"]) for v in s["joints"].values()] for l, s in T["limbs"].items()}, Vector((0, -1, 0)))
HB = os.path.join(W, "hold_script", "blend")
for c in sorted(f[:-6] for f in os.listdir(HB) if f.endswith(".blend")):
    open_blend(os.path.join(HB, c + ".blend")); T = json.load(open(os.path.join(HB, c + ".json")))
    run("ten " + c, {l: [Vector(v) for v in s.values()] for l, s in T["joints"].items()}, Vector(T["normal"]))
for f in ("flat_image_onepiece", "flat_mesh_onepiece"):
    T = open_case("simple", f); run(f, {l: [Vector(v) for v in s.values()] for l, s in T["joints"].items()}, Vector(T["normal"]))
