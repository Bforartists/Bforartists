"""Writes the four harness configs for the arp files. Signs are chosen from the measured world direction of each local
axis (results/axis_*.json, results/axes_rest) so that the same world motion is produced as in the shared motion list:
 leg IK: foot up 0.15 m, pitch 25 deg about world X, pole 0.1 m outward, toe 30 deg about world X
 leg FK: thigh 30, shin 40, foot 20, toe 30 deg about world X
 body: torso up 0.05 m, chest 15, neck 20, head 20 deg about world X
"""
import json, os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "configs")


def c(bone, ch, ax, amt):
    return {"bone": bone, "channel": ch, "axis": ax, "amount": amt}


def sw(bone, val):
    return {"path": 'pose.bones["%s"]["ik_fk_switch"]' % bone, "value": val}


def cfg(id_, arm, ik_set, ik_ctl, fk_set, fk_ctl, drag_ik=0, drag_fk=0):
    return {"id": id_, "armature": arm, "meshes": None, "n_controls": None,
            "variants": [{"name": "ik", "drag": drag_ik, "set": ik_set, "controls": ik_ctl},
                         {"name": "fk", "drag": drag_fk, "set": fk_set, "controls": fk_ctl}]}


def save(d):
    with open(os.path.join(OUT, d["id"] + ".json"), "w") as f:
        json.dump(d, f, indent=1)


# ---- leg_single
sw_leg = "c_foot_ik.l"
ik = [c("c_foot_ik.l", "location", "Z", 0.15), c("c_foot_ik.l", "rotation", "X", -25),
      c("c_leg_pole.l", "location", "Z", 0.1), c("c_toes_ik.l", "rotation", "X", 30)]
fk = [c("c_thigh_fk.l", "rotation", "Z", 30), c("c_leg_fk.l", "rotation", "Z", 40),
      c("c_foot_fk.l", "rotation", "X", -20), c("c_toes_fk.l", "rotation", "X", 30)]
save(cfg("arp__leg_single", "ARP RIG LEG Single", [sw(sw_leg, 0.0)], ik, [sw(sw_leg, 1.0)], fk, 0, 1))

# ---- biped_light
body = [c("c_root_master.x", "location", "Y", 0.05), c("c_spine_02.x", "rotation", "X", 15),
        c("c_neck.x", "rotation", "X", 20), c("c_head.x", "rotation", "X", 20)]
switches = ["c_hand_ik.l", "c_hand_ik.r", "c_foot_ik.l", "c_foot_ik.r"]
ik = list(body)
for s in "lr":
    ik += [c("c_hand_ik.%s" % s, "location", "Y", -0.10), c("c_hand_ik.%s" % s, "location", "Z", -0.10),
           c("c_hand_ik.%s" % s, "rotation", "X", 25), c("c_arms_pole.%s" % s, "location", "Z", -0.1)]
for s in "lr":
    ik += [c("c_foot_ik.%s" % s, "location", "Z", 0.15), c("c_foot_ik.%s" % s, "rotation", "X", -25),
           c("c_leg_pole.%s" % s, "location", "Z", 0.1), c("c_toes_ik.%s" % s, "rotation", "X", 30)]
fk = list(body)
for s, sg in (("l", 1), ("r", -1)):
    fk += [c("c_arm_fk.%s" % s, "rotation", "Z", 25 * sg), c("c_forearm_fk.%s" % s, "rotation", "Z", 25 * sg),
           c("c_hand_fk.%s" % s, "rotation", "Z", 25 * sg)]
for s, sg in (("l", 1), ("r", -1)):
    fk += [c("c_thigh_fk.%s" % s, "rotation", "Z", 30 * sg), c("c_leg_fk.%s" % s, "rotation", "Z", 40 * sg),
           c("c_foot_fk.%s" % s, "rotation", "X", -20), c("c_toes_fk.%s" % s, "rotation", "X", 30)]
# drag control: the left foot raise
save(cfg("arp__biped_light", "ARP RIG BIPED Light", [sw(b, 0.0) for b in switches], ik,
         [sw(b, 1.0) for b in switches], fk, ik.index(c("c_foot_ik.l", "location", "Z", 0.15)), 8))

# ---- hand_realistic: the arm hangs down and is tiny (about 0.08 m shoulder to wrist), moves are 0.01 m
ik = [c("c_hand_ik.l", "location", "Y", -0.01), c("c_hand_ik.l", "location", "X", 0.01),
      c("c_hand_ik.l", "rotation", "X", 25), c("c_arms_pole.l", "location", "Z", 0.01)]
fk = [c("c_arm_fk.l", "rotation", "Z", 25), c("c_forearm_fk.l", "rotation", "Z", 25), c("c_hand_fk.l", "rotation", "X", 25)]
fing = []
for f in ("index", "middle", "ring", "pinky", "thumb"):
    for i in (1, 2, 3):
        fing.append(c("c_%s%d.l" % (f, i), "rotation", "X", -35))
save(cfg("arp__hand_realistic", "ARP RIG Hand - Realistic", [sw("c_hand_ik.l", 0.0)], ik + fing,
         [sw("c_hand_ik.l", 1.0)], fk + fing, 0, 0))

# ---- quad_dog
legs = [("", "l", -1), ("", "r", 1), ("_dupli_001", "l", 1), ("_dupli_001", "r", -1)]  # sign: world X of local Z of thigh/leg FK
ik = [c("c_root_master.x", "location", "Z", -0.05), c("c_spine_03.x", "rotation", "X", 15),
      c("c_neck.x", "rotation", "X", 20), c("c_head.x", "rotation", "X", 20)]
fk = list(ik)
sws = []
for d, s, sg in legs:
    sws.append("c_foot_ik%s.%s" % (d, s))
    ik += [c("c_foot_ik%s.%s" % (d, s), "location", "Z", 0.15), c("c_foot_ik%s.%s" % (d, s), "rotation", "X", -25),
           c("c_leg_pole%s.%s" % (d, s), "location", "Z", 0.1), c("c_toes_ik%s.%s" % (d, s), "rotation", "X", 30)]
    fk += [c("c_thigh_fk%s.%s" % (d, s), "rotation", "Z", 30 * sg), c("c_leg_fk%s.%s" % (d, s), "rotation", "Z", 40 * sg),
           c("c_foot_fk%s.%s" % (d, s), "rotation", "X", -20), c("c_toes_fk%s.%s" % (d, s), "rotation", "X", 30)]
save(cfg("arp__quad_dog", "ARP RIG QUAD Dog", [sw(b, 0.0) for b in sws], ik, [sw(b, 1.0) for b in sws], fk, 4, 8))
print("ok")
