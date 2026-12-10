"""The HAND-WRITTEN part of the plain-quadruped map: the tables below (joint list, limits, stages, pin parts) are what a person had to type after reading the skeleton.
Writes maps/dog_plain_c1.json (structure only: joints merged, stages, pin parts; no limits) and maps/dog_plain.json (c1 + joint limits / hinges).
usage: python make_map_plain.py <maps dir>   (plain python, no bpy)"""
import json, sys
OUT = sys.argv[1]
SPINE = [("hips", "DEF-spine.004", None), ("spine1", "DEF-spine.005", "hips"), ("spine2", "DEF-spine.006", "spine1"), ("spine3", "DEF-spine.007", "spine2"), ("chest", "DEF-spine.008", "spine3"),
         ("neck", "DEF-spine.009", "chest"), ("neck2", "DEF-spine.010", "neck"), ("head", "DEF-spine.011", "neck2")]
TAIL = [("tail1", "DEF-spine.003", "hips"), ("tail2", "DEF-spine.002", "tail1"), ("tail3", "DEF-spine.001", "tail2"), ("tail4", "DEF-spine", "tail3")]
J = {}      # id -> dict(bone, end, parent)
for n, b, p in SPINE + TAIL: J[n] = dict(parent=p, bone=b, end="head")
J["head_end"] = dict(parent="head", bone="DEF-spine.011", end="tail", kind="tip"); J["tail_end"] = dict(parent="tail4", bone="DEF-spine", end="tail", kind="tip")
for s in "LR":
    J["scap_" + s] = dict(parent="chest", bone="DEF-shoulder." + s, end="head")
    J["fth_" + s] = dict(parent="scap_" + s, bone="DEF-front_thigh." + s, end="head"); J["fel_" + s] = dict(parent="fth_" + s, bone="DEF-front_shin." + s, end="head")
    J["fwr_" + s] = dict(parent="fel_" + s, bone="DEF-front_foot." + s, end="head"); J["fpaw_" + s] = dict(parent="fwr_" + s, bone="DEF-front_toe." + s, end="head")
    J["fpaw_end_" + s] = dict(parent="fpaw_" + s, bone="DEF-front_toe." + s, end="tail", kind="tip")
    J["hth_" + s] = dict(parent="spine1", bone="DEF-thigh." + s, end="head"); J["hknee_" + s] = dict(parent="hth_" + s, bone="DEF-shin." + s, end="head")
    J["hhock_" + s] = dict(parent="hknee_" + s, bone="DEF-foot." + s, end="head"); J["hpaw_" + s] = dict(parent="hhock_" + s, bone="DEF-toe." + s, end="head")
    J["hpaw_end_" + s] = dict(parent="hpaw_" + s, bone="DEF-toe." + s, end="tail", kind="tip")
# ---- mesh follow: every deform bone with weights goes to the joint of its segment (halves / twist bones to the upper half's joint)
MF = {b: n for n, b, p in SPINE + TAIL}
MF.update({"DEF-pelvis.L": "spine1", "DEF-pelvis.R": "spine1", "DEF-breast.L": "chest", "DEF-breast.R": "chest"})
for s in "LR":
    MF.update({"DEF-shoulder." + s: "scap_" + s, "DEF-front_thigh." + s: "fth_" + s, "DEF-front_thigh.%s.001" % s: "fth_" + s, "DEF-front_shin." + s: "fel_" + s, "DEF-front_shin.%s.001" % s: "fel_" + s,
               "DEF-front_foot." + s: "fwr_" + s, "DEF-front_foot.%s.001" % s: "fwr_" + s, "DEF-front_toe." + s: "fpaw_" + s,
               "DEF-thigh." + s: "hth_" + s, "DEF-thigh.%s.001" % s: "hth_" + s, "DEF-shin." + s: "hknee_" + s, "DEF-shin.%s.001" % s: "hknee_" + s,
               "DEF-foot." + s: "hhock_" + s, "DEF-foot.%s.001" % s: "hhock_" + s, "DEF-toe." + s: "hpaw_" + s})
FK = {n: dict(control=J[n]["bone"], gain=1.0) for n in J if J[n].get("kind") != "tip" and n != "hips"}
PARTS = {"pawHL": ["hpaw_L", "hpaw_end_L"], "pawHR": ["hpaw_R", "hpaw_end_R"], "pawFL": ["fpaw_L", "fpaw_end_L"], "pawFR": ["fpaw_R", "fpaw_end_R"], "hips": ["hips"], "chest": ["chest"], "head": ["head"], "tail": ["tail_end"]}
STAGES = dict(trunk=["hips", "spine1", "spine2", "spine3", "chest", "neck", "neck2"], g4=["hips"], g3=["spine1", "spine2", "spine3", "chest"], g2=["neck", "neck2", "scap_L", "scap_R"])
# ---- limits (only in the final map)
def box(lo, hi=None): return [[-lo] * 3 if not isinstance(lo, list) else lo, [lo] * 3 if not isinstance(lo, list) else hi]
LIM = {"hips": box(3.0), "spine1": box(0.35), "spine2": box(0.35), "spine3": box(0.35), "chest": box(0.35), "neck": box([-0.6, -0.8, -0.6], [0.6, 0.8, 0.6]), "neck2": box([-0.6, -0.8, -0.6], [0.6, 0.8, 0.6]),
       "head": box([-0.6, -0.8, -0.6], [0.6, 0.8, 0.6]), "tail1": box([-0.9, -1.0, -0.9], [0.9, 1.0, 0.9]), "tail2": box([-0.9, -1.0, -0.9], [0.9, 1.0, 0.9]), "tail3": box([-0.9, -1.0, -0.9], [0.9, 1.0, 0.9]),
       "tail4": box([-0.9, -1.0, -0.9], [0.9, 1.0, 0.9])}
for s in "LR":
    LIM.update({"scap_" + s: box(0.4), "fth_" + s: box([-1.5, -0.7, -0.8], [1.0, 0.7, 0.8]), "fwr_" + s: box(0.6), "hth_" + s: box([-1.5, -0.7, -0.8], [1.0, 0.7, 0.8])})
HINGE = {}
for s in "LR":
    HINGE.update({"hknee_" + s: dict(axis="chain_normal", child="hhock_" + s, bend_deg=[0, 150]), "hhock_" + s: dict(axis="chain_normal", child="hpaw_" + s, bend_deg=[0, 150]),
                  "fel_" + s: dict(axis="chain_normal", child="fwr_" + s, bend_deg=[0, 150]), "fpaw_" + s: dict(axis="bone_x", range_rad=[-0.8, 0.8]), "hpaw_" + s: dict(axis="bone_x", range_rad=[-0.8, 0.8])})


def build(limits, sub):
    joints = {}
    for n, e in J.items():
        d = dict(e); d.setdefault("kind", "ball")
        if limits:
            if n in HINGE: d["kind"] = "hinge"; d["hinge"] = HINGE[n]
            elif n in LIM: d["box_rad"] = LIM[n]
        joints[n] = d
    return dict(format=2, engine="plain", subject="dog_" + sub, note="HAND-CORRECTED map of the plain quadruped (automatic map + corrections listed in REPORT.md): twist halves merged, joints named by role, stages given, pin parts, %s" % ("joint limits and hinges" if limits else "NO limits (box +-3.14)"),
                armature="PLAIN QUADRUPED", meshes=["PLAIN MESH"], joints=joints, frame=dict(up=[0, 0, 1.0], forward=[0, -1.0, 0]),
                size=dict(root="hips", ground=["hpaw_end_L"], ratio=0.925, normalise=dict(height_m=1.75, accept=[0.0, 1e9]), scale_m=0.8626),
                mesh_follow=MF, fk=FK, limbs={}, pins=dict(default=["pawHL", "pawHR", "pawFL", "pawFR"], parts=PARTS, orient=[]), solver=dict(stages=STAGES), scenarios=dict(reach=dict(joint="fpaw_L", pins=["pawHL", "pawHR", "pawFR"], fwd=0.15, up=0.10), crouch=dict(joint="hips", pins="default", up=-0.15, fwd=0.02), step=dict(joint="hpaw_L", pins=["pawHR", "pawFL", "pawFR"], fwd=0.25, up=0.03)), roles=dict(hips="hips", chest="chest"),
                translate=dict(control="DEF-spine.004", anchor="hips", rotates=True))


json.dump(build(False, "plain_c1"), open(OUT + "/dog_plain_c1.json", "w"), indent=1)
json.dump(build(True, "plain"), open(OUT + "/dog_plain.json", "w"), indent=1)
print("ok")
