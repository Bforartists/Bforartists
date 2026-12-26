"""Two limbs of one kind in one session: their names in the bar and the bones built, with and without a spine. args: numbers of real characters"""
import sys, os, json
sys.dont_write_bytecode = True
_H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = os.path.dirname(os.path.dirname(_H))
sys.path.insert(0, os.path.join(W, "tests"))
from flib import *
register(); N = Vector((0, -1, 0)); CH = os.path.join(os.path.dirname(W), "shared_input", "cc0_cutouts")
S = json.load(open(os.path.join(CH, "SPLIT.json"))); ALL = S["tune"] + S["holdout"]; D = dict(arm="Part Arm", leg="Part Leg", spine="Part Spine")
def drop1(kind, p):
    d = defn(D[kind]); st = state(d, kind, Vector((p.x, 0, p.z)) + N * 20, -N)
    if st.get("flat") is None: return False
    A.begin_drop(bpy.context, st, d); return True
def mid(ob): return sum((ob.matrix_world @ Vector(c) for c in ob.bound_box), Vector()) / 8
for i in map(int, ARGS):
    for spine in (False, True):
        for order in (1, -1):
            c = ALL[i - 1]; open_blend(os.path.join(CH, "characters", c, c + ".blend")); T = json.load(open(os.path.join(CH, "characters", c, c + ".json")))
            ls = []
            for l in list(T["limbs"])[::order]:
                J = [Vector(v["co"]) for v in T["limbs"][l]["joints"].values()]
                for f in (.6, .4, .8):
                    if drop1(l[:3], J[0].lerp(J[1], f)): ls.append(l); break
            if spine:
                t = next(n for n in ("chest", "torso", "trunk", "body") if n in T["other_pieces"])
                if drop1("spine", mid(bpy.data.objects[t])): ls.append("spine")
            lab = [p["label"] for p in A.ADJ["parts"]]
            for k in range(len(A.ADJ["parts"])):
                FU.select(k); m = A.ADJ["parts"][k]["model"]
                for j in list(FU.pending()): FC.click_joint(m, j, np.array(m["joints"][j])); FU.update_part()
            A.ADJ["replace_parents"] = True; A.apply_session(bpy.context); A.end_session(bpy.context)
            hands = {}
            for l in ls:
                if l == "spine": continue
                q = T["limbs"][l]["pieces"][0]; hands[l] = bpy.data.objects[q].parent_bone
            print("RES", i, "spine" if spine else "no spine", dict(zip(ls, lab)), "| bones that hold the first piece:", hands, flush=True)
