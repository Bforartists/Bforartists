"""Per-rig override table: the hand-written knowledge on top of the generic guess (guess.py).
Nothing here is used by the guesser; run_rig.py applies it afterwards and scores the guess against the result.
Keys per rig:
  bone      joint -> (deform bone, kind)   (a tuple (bone, 'tail') takes the tail of the bone)
  ctrl      joint -> (control bone, kind)  the control that drives the joint in FK
  translate (control bone, kind)           the control that carries the hips translation
  switch    limb  -> (bone, property, fk_value, kind)
  why       free text per entry, only for the report
kind of knowledge: name | switch property | constraint-driven helper | fewer controls than joints | stretch or bendy | hierarchy | other
"""
OVERRIDES = {
    "sky": dict(
        ctrl={"hips": ("torso", "hierarchy")},
        translate=("torso", "hierarchy"),
        why={"hips": "the spine chain (spine1_master) hangs off torso_assistant, not off the hips bone; only torso carries rotation and translation of both pelvis and spine"},
    ),
    "rain": dict(
        ctrl={"hips": ("MSTR-Pelvis", "hierarchy"), "spine1": ("FK-Spine", "fewer controls than joints"), "spine2": ("FK-RibCage", "fewer controls than joints"),
              "spine3": ("FK-Chest", "fewer controls than joints"), "neck": ("FK-Neck", "stretch or bendy"),
              "clav_L": ("MSTR-Clavicle.L", "stretch or bendy"), "clav_R": ("MSTR-Clavicle.R", "stretch or bendy"),
              "farm_L": ("FK-Forearm.L", "stretch or bendy"), "farm_R": ("FK-Forearm.R", "stretch or bendy")},
        why={"hips": "spine chain hangs off MSTR-Pelvis, thighs off MSTR-Hips", "spine1": "3 FK controls (Spine, RibCage, Chest) for 4 deform joints; the DEF chain follows STR bones through Stretch To",
             "farm_L": "the DEF forearm is driven through STR bones; walking up the parents reaches the upper arm control first"},
    ),
    "cartoon": dict(
        bone={"spine2": ("DEF-ribs", "name"), "spine3": (("DEF-ribs", "mid"), "fewer bones than joints")},
        ctrl={"hips": ("hips", "constraint-driven helper"), "spine1": ("spine", "constraint-driven helper"), "spine2": ("ribs", "constraint-driven helper"), "spine3": (None, "fewer bones than joints"),
              "neck": ("neck", "constraint-driven helper"), "head": ("head", "constraint-driven helper"),
              "foot_L": ("foot.L", "constraint-driven helper"), "foot_R": ("foot.R", "constraint-driven helper")},
        why={"spine2": "'ribs' was excluded as a spine word; the rig has only DEF-spine and DEF-ribs between hips and neck, so spine3 is a virtual joint in the middle of DEF-ribs (no degrees of freedom)"},
    ),
    "gamechar": dict(
        bone={"spine3": ("DEF-spine.003", "name"), "neck": ("DEF-spine.004", "name")},
        ctrl={"hips": ("hips", "fewer controls than joints"), "spine1": ("hips", "fewer controls than joints"), "spine2": ("chest", "fewer controls than joints"),
              "spine3": ("chest", "fewer controls than joints"), "neck": ("neck", "constraint-driven helper"),
              "uarm_L": ("upper_arm_fk.L", "stretch or bendy"), "farm_L": ("forearm_fk.L", "stretch or bendy"), "hand_L": ("hand_fk.L", "stretch or bendy"),
              "thigh_L": ("thigh_fk.L", "stretch or bendy"), "shin_L": ("shin_fk.L", "stretch or bendy"), "foot_L": ("foot_fk.L", "stretch or bendy"),
              "uarm_R": ("upper_arm_fk.R", "stretch or bendy"), "farm_R": ("forearm_fk.R", "stretch or bendy"), "hand_R": ("hand_fk.R", "stretch or bendy"),
              "thigh_R": ("thigh_fk.R", "stretch or bendy"), "shin_R": ("shin_fk.R", "stretch or bendy"), "foot_R": ("foot_fk.R", "stretch or bendy")},
        why={"hips": "only the controls torso, hips and chest exist for the whole spine; the deform spine chain is blended between hips and chest by helper bones",
             "uarm_L": "the deform bone follows the tweak bone; the FK control is the one that moves the chain"},
    ),
    "mrb": dict(
        bone={"spine2": ("upperSpine", "name"), "spine3": (("upperSpine", "mid"), "fewer bones than joints"), "clav_L": ("L_clavice", "name"), "clav_R": ("R_clavice", "name")},
        ctrl={"spine2": ("lowerSpine", "fewer controls than joints"), "spine3": (None, "fewer bones than joints"), "clav_L": ("L_clavice", "name"), "clav_R": ("R_clavice", "name")},
        why={"clav_L": "the bone is spelled 'clavice'", "spine2": "upperSpine copies the rotation of lowerSpine: one control for two bones"},
    ),
    "woodendoll": dict(
        bone={"spine1": ("body", "name"), "spine2": ("chest", "name"), "spine3": (("chest", "mid"), "fewer bones than joints"),
              "thigh_L": ("lap.L", "name"), "shin_L": ("leg.L", "name"), "hand_L": ("palm.L", "name"),
              "farm_R": ("forearm.R.001", "name"), "thigh_R": ("lap.R.001", "name"), "shin_R": ("leg.R.001", "name"), "hand_R": ("palm.R.001", "name")},
        ctrl={"spine1": ("body", "other"), "spine2": ("chest", "other"), "spine3": (None, "fewer bones than joints"), "neck": ("neck", "other"),
              "uarm_L": ("arm.L", "other"), "farm_L": ("forearm.L", "other"), "hand_L": ("palm.L", "other"),
              "thigh_L": ("lap.L", "other"), "shin_L": ("leg.L", "other"), "foot_L": ("foot.L", "other"), "toe_L": ("Toe.L", "other"),
              "uarm_R": ("arm.R.001", "other"), "farm_R": ("forearm.R.001", "other"), "hand_R": ("palm.R.001", "other"),
              "thigh_R": ("lap.R.001", "other"), "shin_R": ("leg.R.001", "other"), "foot_R": ("foot.R", "other"), "toe_R": ("toe.R", "other")},
        why={"spine1": "the deform bones are the controls (no separate FK layer, no custom shape on them), so the guesser's walk up to the first custom shape ends at the root waist.001 for 12 joints",
             "thigh_L": "names are shifted: lap = thigh, leg = shin; the guesser took leg as the thigh", "hand_L": "palm is excluded as a finger word; the wrist joint is the head of palm",
             "farm_R": "an IK helper deform bone elbow.R.001 matched the forearm role"},
    ),
    "mixamo": dict(
        bone={"thigh_L": ("mixamorig:LeftUpLeg", "name"), "shin_L": ("mixamorig:LeftLeg", "name"),
              "thigh_R": ("mixamorig:RightUpLeg", "name"), "shin_R": ("mixamorig:RightLeg", "name")},
        ctrl={"thigh_L": ("mixamorig:LeftUpLeg", "name"), "shin_L": ("mixamorig:LeftLeg", "name"),
              "thigh_R": ("mixamorig:RightUpLeg", "name"), "shin_R": ("mixamorig:RightLeg", "name")},
        why={"thigh_L": "Mixamo names the thigh UpLeg and the shin Leg; the guesser took the shorter name Leg as the thigh and found no shin"},
    ),
}
