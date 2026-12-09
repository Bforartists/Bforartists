"""Phase B0: extract the reduced skeleton from the generated rig's rest pose into skeleton.json.
Run: bforartists.exe -b --factory-startup rig.blend --python b0_skeleton.py
The MAPPING table below is the 'guessed rig description': reduced joint -> rig bones.
"""
import bpy, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(bpy.data.filepath))

# (joint, parent joint, ORG bone, 'head'|'tail', control bone used for write-back or None)
MAPPING = [
 ("hips",    None,      "ORG-spine",       "head", "hips"),
 ("spine1",  "hips",    "ORG-spine.001",   "head", None),
 ("spine2",  "spine1",  "ORG-spine.002",   "head", None),
 ("spine3",  "spine2",  "ORG-spine.003",   "head", "chest"),
 ("neck",    "spine3",  "ORG-spine.004",   "head", "neck"),
 ("head",    "neck",    "ORG-spine.006",   "head", "head"),
 ("head_end","head",    "ORG-spine.006",   "tail", None),
]
for s in ("L", "R"):
    MAPPING += [
     ("clav_"+s,  "spine3",      "ORG-shoulder."+s,  "head", "shoulder."+s),
     ("uarm_"+s,  "clav_"+s,     "ORG-upper_arm."+s, "head", "upper_arm_fk."+s),
     ("farm_"+s,  "uarm_"+s,     "ORG-forearm."+s,   "head", "forearm_fk."+s),
     ("hand_"+s,  "farm_"+s,     "ORG-hand."+s,      "head", "hand_fk."+s),
     ("hand_end_"+s, "hand_"+s,  "ORG-hand."+s,      "tail", None),
     ("thigh_"+s, "hips",        "ORG-thigh."+s,     "head", "thigh_fk."+s),
     ("shin_"+s,  "thigh_"+s,    "ORG-shin."+s,      "head", "shin_fk."+s),
     ("foot_"+s,  "shin_"+s,     "ORG-foot."+s,      "head", "foot_fk."+s),
     ("toe_"+s,   "foot_"+s,     "ORG-toe."+s,       "head", "toe_fk."+s),
     ("toe_end_"+s, "toe_"+s,    "ORG-toe."+s,       "tail", None),
    ]
rig = bpy.data.objects["rig"]
assert np.allclose(np.array(rig.matrix_world), np.eye(4)), "rig object transform must be identity"
bones = rig.data.bones
names = [m[0] for m in MAPPING]
idx = {n: i for i, n in enumerate(names)}
P, parent, Q, ctrlQ, org, ctrl = [], [], [], [], [], []
for j, par, ob, end, cb in MAPPING:
    b = bones[ob]
    P.append(list(b.head_local if end == "head" else b.tail_local))
    parent.append(idx[par] if par else -1)
    Q.append(np.array(b.matrix_local.to_3x3()).tolist())
    ctrlQ.append(np.array(bones[cb].matrix_local.to_3x3()).tolist() if cb else None)
    org.append(ob); ctrl.append(cb)
P = np.array(P)
# how well do ORG and control rest frames agree?
for i, n in enumerate(names):
    if ctrlQ[i] is not None:
        d = np.array(Q[i]).T @ np.array(ctrlQ[i])
        ang = np.degrees(np.arccos(np.clip((np.trace(d) - 1) / 2, -1, 1)))
        print("rest frame ORG vs ctrl %-10s %.3f deg" % (n, ang))
# hinge axes: rest plane normal if the rest bend is large enough, else bone X
hinge = {}
for s in ("L", "R"):
    for a, b, c, nm in (("uarm_", "farm_", "hand_", "arm"), ("thigh_", "shin_", "foot_", "leg")):
        pa, pb, pc = P[idx[a+s]], P[idx[b+s]], P[idx[c+s]]
        d1, d2 = pb - pa, pc - pb
        cr = np.cross(d1, d2); sin = np.linalg.norm(cr) / (np.linalg.norm(d1) * np.linalg.norm(d2))
        bonex = np.array(Q[idx[b+s]])[:, 0]
        n = cr / np.linalg.norm(cr)
        print(nm, s, "rest bend deg %.2f" % np.degrees(np.arcsin(sin)), "normal.bonex %.3f" % abs(n @ bonex), "normal", n.round(3), "bonex", bonex.round(3))
        hinge[a+s] = (n * np.sign(n @ bonex)).tolist() if abs(n @ bonex) > 0.9 else bonex.tolist()
        hinge[b+s] = hinge[a+s]
        # toe hinge axis = bone X
for s in ("L", "R"):
    hinge["toe_"+s] = np.array(Q[idx["toe_"+s]])[:, 0].tolist()
print("height range z", P[:,2].min(), P[:,2].max())
json.dump(dict(names=names, parent=parent, P=P.tolist(), Q=Q, ctrlQ=ctrlQ, org=org, ctrl=ctrl, hinge=hinge),
          open(os.path.join(HERE, "skeleton.json"), "w"), indent=1)
print("N joints", len(names))
