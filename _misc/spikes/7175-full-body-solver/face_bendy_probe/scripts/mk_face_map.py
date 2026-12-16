"""plain python: hand map for the generated Rigify human (control layer) = the kit's rigify__biped_light map (body, FK controls, IK) + face joints written by hand. Run with system python."""
import json, copy, sys
base = json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/code/maps/rigify__biped_light.json")))
m = copy.deepcopy(base); m["subject"] = "human_face_hand"; m["armature"] = "RIGIFY HUMAN FACE"
m["meshes"] = ["M trunk", "M arm.L", "M arm.R", "M leg.L", "M leg.R", "M head"]
m["note"] = "face_bendy_probe: body part copied from rigify__biped_light.json (same Rigify human names); face joints added by hand (jaw, tongue chain, lip corner, brow, ear, eye). Own test map."
B = lambda x: [[-x, -x, -x], [x, x, x]]
def ball(parent, bone, end="head", box=0.8): return dict(parent=parent, bone=bone, end=end, kind="ball", box_rad=B(box))
def tip(parent, bone): return dict(parent=parent, bone=bone, end="tail", kind="tip")
J = m["joints"]; fk = m["fk"]
J["jaw"] = ball("head", "DEF-jaw", box=0.6); J["jaw_tip"] = tip("jaw", "DEF-jaw"); fk["jaw"] = dict(control="jaw_master", gain=1.0)
J["tongue"] = ball("jaw", "DEF-tongue"); J["tongue1"] = ball("tongue", "DEF-tongue.001"); J["tongue2"] = ball("tongue1", "DEF-tongue.002"); J["tongue_tip"] = tip("tongue2", "DEF-tongue.002")
fk["tongue"] = dict(control="tongue", gain=1.0); fk["tongue1"] = dict(control="tongue.001", gain=1.0); fk["tongue2"] = dict(control="tongue.002", gain=1.0)
J["lip_L"] = ball("jaw", "DEF-lip.T.L", box=0.5); J["lip_L_tip"] = tip("lip_L", "DEF-lip.T.L.001"); fk["lip_L"] = dict(control="lips.L", gain=1.0)
J["brow_L"] = ball("head", "DEF-brow.T.L", box=0.5); J["brow_L_tip"] = tip("brow_L", "DEF-brow.T.L.003"); fk["brow_L"] = dict(control="brow.T.L", gain=1.0)
J["ear_L"] = ball("head", "DEF-ear.L", box=0.8); J["ear_L_tip"] = tip("ear_L", "DEF-ear.L"); fk["ear_L"] = dict(control="ear.L", gain=1.0)
J["eye_L"] = ball("head", "ORG-eye.L", box=0.8); J["eye_L_tip"] = tip("eye_L", "ORG-eye.L"); fk["eye_L"] = dict(control="eye.L", gain=1.0)
mf = m["mesh_follow"]
for n in ("DEF-jaw", "DEF-chin", "DEF-chin.001", "DEF-chin.L", "DEF-chin.R", "DEF-jaw.L", "DEF-jaw.R", "DEF-jaw.L.001", "DEF-jaw.R.001", "DEF-teeth.B", "DEF-lip.B.L", "DEF-lip.B.R", "DEF-lip.B.L.001", "DEF-lip.B.R.001"): mf[n] = "jaw"
mf["DEF-tongue"] = "tongue"; mf["DEF-tongue.001"] = "tongue1"; mf["DEF-tongue.002"] = "tongue2"
for n in ("DEF-lip.T.L", "DEF-lip.T.L.001", "DEF-cheek.B.L", "DEF-cheek.B.L.001"): mf[n] = "lip_L"
for n in ("DEF-brow.T.L", "DEF-brow.T.L.001", "DEF-brow.T.L.002", "DEF-brow.T.L.003"): mf[n] = "brow_L"
mf["DEF-ear.L"] = "ear_L"
# every other deform bone of the face follows the head
import re
FACE = ("lip", "lid", "brow", "cheek", "nose", "ear", "chin", "jaw", "tongue", "teeth", "forehead", "temple")
names = json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/out/rigify_info.json")))["face_def_names"]
for n in names: mf.setdefault(n, "head")
json.dump(m, open((__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/maps/human_face_hand.json"), "w"), indent=1); print("joints", len(J))
