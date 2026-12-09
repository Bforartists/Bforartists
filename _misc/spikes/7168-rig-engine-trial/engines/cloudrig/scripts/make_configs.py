import json, os
P = lambda prop: 'pose.bones["Properties"]["%s"]' % prop
def c(b, ch, ax, amt): return {"bone": b, "channel": ch, "axis": ax, "amount": amt}
def sets(limbs, v, spine=None):
    s = [{"path": P("ik_%s" % l), "value": float(v)} for l in limbs]
    if spine is not None: s.append({"path": P("Spine_ik"), "value": float(spine)})
    return s
LEG = ["left_leg"]
def leg_ik(s):
    return [c("IK-Foot.%s" % s, "location", "Z", 0.15), c("IK-Foot.%s" % s, "rotation", "X", 25),
            c("POLE-Leg.%s" % s, "location", "X", 0.1), c("FK-Toes.%s" % s, "rotation", "X", 30)]
def leg_fk(s):
    return [c("FK-Thigh.%s" % s, "rotation", "X", 30), c("FK-Knee.%s" % s, "rotation", "X", 40),
            c("FK-Foot.%s" % s, "rotation", "X", 20), c("FK-Toes.%s" % s, "rotation", "X", 30)]
def arm_ik(s, sg=1):
    return [c("IK-Hand.%s" % s, "location", "X", 0.15 * sg), c("IK-Hand.%s" % s, "rotation", "X", 25),
            c("POLE-Arm.%s" % s, "location", "X", 0.1)]
def arm_fk(s):
    return [c("FK-UpperArm.%s" % s, "rotation", "X", 25), c("FK-Forearm.%s" % s, "rotation", "X", 25), c("FK-Hand.%s" % s, "rotation", "X", 25)]
body_common = [c("TORSO-Spine", "location", "Z", 0.05), c("HIP-Spine", "rotation", "Z", 15), c("CHST-Spine", "rotation", "X", 15),
               c("FK-Neck", "rotation", "X", 20), c("FK-Head", "rotation", "X", 20),
               c("FK-Shoulder.L", "rotation", "Z", 15), c("FK-Shoulder.R", "rotation", "Z", 15)]
body_fk = [c("TORSO-Spine", "location", "Z", 0.05), c("HIP-Spine", "rotation", "Z", 15), c("FK-Spine", "rotation", "X", 15), c("FK-Chest", "rotation", "X", 15),
           c("FK-Neck", "rotation", "X", 20), c("FK-Head", "rotation", "X", 20),
           c("FK-Shoulder.L", "rotation", "Z", 15), c("FK-Shoulder.R", "rotation", "Z", 15)]
def fingers():
    out = []
    for f in ("Index", "Middle", "Ring", "Pinky"):
        for i in (1, 2, 3): out.append(c("FK-Finger_%s%d.L" % (f, i), "rotation", "X", 30))
    for i in (1, 2, 3): out.append(c("FK-Finger_Thumb%d.L" % i, "rotation", "X", 30))
    return out
cfgs = {}
cfgs["cloudrig__leg_single"] = dict(arm="CLOUD RIG LEG Single", meta="CMETA LEG Single", bone="Thigh.L", variants=[
    ("ik", sets(["left_leg"], 1), leg_ik("L")), ("fk", sets(["left_leg"], 0), leg_fk("L"))])
allsides = ["left_arm", "right_arm", "left_leg", "right_leg"]
bi_ik = body_common + arm_ik("L") + arm_ik("R", -1) + leg_ik("L") + leg_ik("R")
bi_fk = body_fk + arm_fk("L") + arm_fk("R") + leg_fk("L") + leg_fk("R")
cfgs["cloudrig__biped_light"] = dict(arm="CLOUD RIG BIPED Light", meta="CMETA BIPED Light", bone="Thigh.L", variants=[
    ("ik", sets(allsides, 1, 1), bi_ik), ("fk", sets(allsides, 0, 0), bi_fk)])
cfgs["cloudrig__hand_realistic"] = dict(arm="CLOUD RIG Hand - Realistic", meta="CMETA Hand - Realistic", bone="Forearm.L", variants=[
    ("ik", sets(["left_arm"], 1), arm_ik("L") + fingers()), ("fk", sets(["left_arm"], 0), arm_fk("L") + fingers())])
cfgs["cloudrig__quad_dog"] = dict(arm="CLOUD RIG QUAD Dog", meta="CMETA QUAD Dog", bone="Thigh.L", variants=[
    ("ik", sets(allsides, 1, 1), bi_ik[:5] + [c("FK-Tail1", "rotation", "Z", 20)] + bi_ik[5:]),
    ("fk", sets(allsides, 0, 0), body_fk[:6] + [c("FK-Tail1", "rotation", "Z", 20)] + body_fk[6:] + arm_fk("L") + arm_fk("R") + leg_fk("L") + leg_fk("R"))])
for k, d in cfgs.items():
    cfg = {"id": k, "armature": d["arm"], "meshes": None, "n_controls": None,
           "variants": [{"name": n, "set": s, "drag": 0, "controls": ctl} for n, s, ctl in d["variants"]],
           "rebuild": {"engine": "cloudrig", "metarig": d["meta"], "lengthen_bone": d["bone"], "factor": 1.1}}
    json.dump(cfg, open("configs/%s.json" % k, "w"), indent=1)
print(list(cfgs))
