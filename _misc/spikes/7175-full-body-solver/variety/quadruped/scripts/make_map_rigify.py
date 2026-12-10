"""HAND-WRITTEN map of the generated Rigify quadruped (FK mode). The Rigify FK spine is a chain from the CHEST towards the hips (spine_fk.007 -> .006 -> .005 -> .004), each FK control turns the REAR part about
its own head, so the puppet is rooted at the chest and the spine joints are listed from the chest to the hips, each joint at the FRONT end (tail) of its deform bone (found with explore_ctrl.py).
usage: python make_map_rigify.py <maps dir>"""
import json, sys
OUT = sys.argv[1]
J = {}; FK = {}
def jt(n, parent, bone, end, ctrl=None, kind="ball"):
    J[n] = dict(parent=parent, bone=bone, end=end, kind=kind)
    if ctrl: FK[n] = dict(control=ctrl, gain=1.0)
jt("chest", None, "DEF-spine.008", "head")
jt("neck", "chest", "DEF-spine.009", "head", "neck"); jt("head", "neck", "DEF-spine.011", "head", "head"); jt("head_end", "head", "DEF-spine.011", "tail", kind="tip")
jt("spine3", "chest", "DEF-spine.007", "tail", "spine_fk.007"); jt("spine2", "spine3", "DEF-spine.006", "tail", "spine_fk.006"); jt("spine1", "spine2", "DEF-spine.005", "tail", "spine_fk.005"); jt("hips", "spine1", "DEF-spine.004", "tail", "spine_fk.004")
jt("tail1", "hips", "DEF-spine.003", "tail", "spine.003"); jt("tail2", "tail1", "DEF-spine.002", "tail", "spine.002"); jt("tail3", "tail2", "DEF-spine.001", "tail", "spine.001"); jt("tail4", "tail3", "DEF-spine", "tail", "spine")
jt("tail_end", "tail4", "DEF-spine", "head", kind="tip")
for s in "LR":
    jt("scap_" + s, "chest", "DEF-shoulder." + s, "head", "shoulder." + s)
    jt("fth_" + s, "scap_" + s, "DEF-front_thigh." + s, "head", "front_thigh_fk." + s); jt("fel_" + s, "fth_" + s, "DEF-front_shin." + s, "head", "front_shin_fk." + s)
    jt("fwr_" + s, "fel_" + s, "DEF-front_foot." + s, "head", "front_foot_fk." + s); jt("fpaw_" + s, "fwr_" + s, "DEF-front_toe." + s, "head", "front_toe." + s)
    jt("fpaw_end_" + s, "fpaw_" + s, "DEF-front_toe." + s, "tail", kind="tip")
    jt("hth_" + s, "hips", "DEF-thigh." + s, "head", "thigh_fk." + s); jt("hknee_" + s, "hth_" + s, "DEF-shin." + s, "head", "shin_fk." + s)
    jt("hhock_" + s, "hknee_" + s, "DEF-foot." + s, "head", "foot_fk." + s); jt("hpaw_" + s, "hhock_" + s, "DEF-toe." + s, "head", "toe." + s)
    jt("hpaw_end_" + s, "hpaw_" + s, "DEF-toe." + s, "tail", kind="tip")
MF = {"DEF-spine.008": "chest", "DEF-spine.009": "neck", "DEF-spine.010": "neck", "DEF-spine.011": "head", "DEF-spine.007": "spine3", "DEF-spine.006": "spine2", "DEF-spine.005": "spine1", "DEF-spine.004": "hips",
      "DEF-spine.003": "tail1", "DEF-spine.002": "tail2", "DEF-spine.001": "tail3", "DEF-spine": "tail4", "DEF-pelvis.L": "hips", "DEF-pelvis.R": "hips", "DEF-breast.L": "chest", "DEF-breast.R": "chest"}
for s in "LR":
    MF.update({"DEF-shoulder." + s: "scap_" + s, "DEF-front_thigh." + s: "fth_" + s, "DEF-front_thigh.%s.001" % s: "fth_" + s, "DEF-front_shin." + s: "fel_" + s, "DEF-front_shin.%s.001" % s: "fel_" + s,
               "DEF-front_foot." + s: "fwr_" + s, "DEF-front_foot.%s.001" % s: "fwr_" + s, "DEF-front_toe." + s: "fpaw_" + s, "DEF-thigh." + s: "hth_" + s, "DEF-thigh.%s.001" % s: "hth_" + s,
               "DEF-shin." + s: "hknee_" + s, "DEF-shin.%s.001" % s: "hknee_" + s, "DEF-foot." + s: "hhock_" + s, "DEF-foot.%s.001" % s: "hhock_" + s, "DEF-toe." + s: "hpaw_" + s})
PARTS = {"pawHL": ["hpaw_L", "hpaw_end_L"], "pawHR": ["hpaw_R", "hpaw_end_R"], "pawFL": ["fpaw_L", "fpaw_end_L"], "pawFR": ["fpaw_R", "fpaw_end_R"], "hips": ["hips"], "chest": ["chest"], "head": ["head"], "tail": ["tail_end"]}
STAGES = dict(trunk=["chest", "spine3", "spine2", "spine1", "hips", "neck"], g4=["chest"], g3=["spine3", "spine2", "spine1", "hips"], g2=["neck", "scap_L", "scap_R"])
def box(lo, hi=None): return [[-lo] * 3 if not isinstance(lo, list) else lo, [lo] * 3 if not isinstance(lo, list) else hi]
LIM = {"chest": box(3.0), "spine3": box(0.35), "spine2": box(0.35), "spine1": box(0.35), "hips": box(0.35), "neck": box([-0.6, -0.8, -0.6], [0.6, 0.8, 0.6]), "head": box([-0.6, -0.8, -0.6], [0.6, 0.8, 0.6]),
       "tail1": box([-0.9, -1.0, -0.9], [0.9, 1.0, 0.9]), "tail2": box([-0.9, -1.0, -0.9], [0.9, 1.0, 0.9]), "tail3": box([-0.9, -1.0, -0.9], [0.9, 1.0, 0.9]), "tail4": box([-0.9, -1.0, -0.9], [0.9, 1.0, 0.9])}
HINGE = {}
for s in "LR":
    LIM.update({"scap_" + s: box(0.4), "fth_" + s: box([-1.5, -0.7, -0.8], [1.0, 0.7, 0.8]), "fwr_" + s: box(0.6), "hth_" + s: box([-1.5, -0.7, -0.8], [1.0, 0.7, 0.8])})
    HINGE.update({"hknee_" + s: dict(axis="chain_normal", child="hhock_" + s, bend_deg=[0, 150]), "hhock_" + s: dict(axis="chain_normal", child="hpaw_" + s, bend_deg=[0, 150]),
                  "fel_" + s: dict(axis="chain_normal", child="fwr_" + s, bend_deg=[0, 150]), "fpaw_" + s: dict(axis="bone_x", range_rad=[-0.8, 0.8]), "hpaw_" + s: dict(axis="bone_x", range_rad=[-0.8, 0.8])})


LIMBS = {}
for s_, sn in (("L", "L"), ("R", "R")):
    LIMBS["leg_H" + s_] = dict(joints=["hth_" + s_, "hknee_" + s_, "hhock_" + s_, "hpaw_" + s_], switch=dict(bone="thigh_parent." + s_, prop="IK_FK", fk=1.0, ik=0.0))
    LIMBS["leg_F" + s_] = dict(joints=["fth_" + s_, "fel_" + s_, "fwr_" + s_, "fpaw_" + s_], switch=dict(bone="front_thigh_parent." + s_, prop="IK_FK", fk=1.0, ik=0.0))


def build(limits):
    joints = {}
    for n, e in J.items():
        d = dict(e)
        if limits:
            if n in HINGE: d["kind"] = "hinge"; d["hinge"] = HINGE[n]
            elif n in LIM: d["box_rad"] = LIM[n]
        joints[n] = d
    return dict(format=2, engine="rigify", subject="quad_dog", note="HAND map of the generated Rigify quadruped, FK mode: puppet rooted at the chest (torso control moves/turns the body), spine joints chest->hips, joint at the front end of its deform bone",
                armature="RIG QUAD Dog", meshes=["RGF QUAD Dog"], joints=joints, frame=dict(up=[0, 0, 1.0], forward=[0, -1.0, 0]),
                size=dict(root="chest", ground=["hpaw_end_L"], ratio=0.925, normalise=dict(height_m=1.75, accept=[0.0, 1e9]), scale_m=0.8626),
                mesh_follow=MF, fk=FK, limbs=LIMBS, pins=dict(default=["pawHL", "pawHR", "pawFL", "pawFR"], parts=PARTS, orient=[]), solver=dict(stages=STAGES),
                scenarios=dict(reach=dict(joint="fpaw_L", pins=["pawHL", "pawHR", "pawFR"], fwd=0.15, up=0.10), crouch=dict(joint="hips", pins="default", up=-0.15, fwd=0.02), step=dict(joint="hpaw_L", pins=["pawHR", "pawFL", "pawFR"], fwd=0.25, up=0.03)),
                roles=dict(hips="hips", chest="chest"), translate=dict(control="torso", anchor="chest", rotates=True))


json.dump(build(False), open(OUT + "/rigify_quad_dog_c1.json", "w"), indent=1)
json.dump(build(True), open(OUT + "/rigify_quad_dog.json", "w"), indent=1)
print("ok")
