"""REVIEW (plain python): corrected face part of the builder's hand map, from what r_face_jac.py measured on this rig (legacy Rigify face).
- jaw: the rig's hinge is the HEAD OF jaw_master (134 mm from the DEF-jaw head the builder used). Joint 'jaw' now sits there and reads jaw_master.
- tongue (chain re-rooted at the throat, see below), lip corner, brow, eye aim: in this rig they are placed by the LOCATION of a control (rotation of the mapped control moved nothing). Today's map format can only
  write rotations to per-joint controls; the entries are listed in "x_loc" {joint: control}, which the kit ignores. r_face.py with locpatch=1 writes them (review prototype).
- lip corner and brow now hang from the head (in the rig they do not follow the jaw rigidly); the brow is now the segment brow.T.L.001 -> brow.T.L.003 (inner brow), the builder's brow tip was the nose control (DEF-brow.T.L.003 tail = 'nose').
- eye: joint at the eye centre (ORG-eye.L head), its tip as before, plus 'eye_L_aim' at the eye target control eye.L (310 mm in front, same line).
- ear: unchanged (ear.L rotation turns the ear about the joint exactly)."""
import json, copy
src = (__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/maps/human_face_hand.json")
m = json.load(open(src)); J = m["joints"]; fk = m["fk"]
B = lambda x: [[-x, -x, -x], [x, x, x]]
m["subject"] = "human_face_hand_fixed"
m["note"] = "REVIEW copy of face_bendy_probe/maps/human_face_hand.json with the face joints corrected (jaw pivot at jaw_master, lip/brow/eye on the controls that place them). x_loc = location-written controls (not read by the kit v6.6)."
J["jaw"] = dict(parent="head", bone="jaw_master", end="head", kind="ball", box_rad=B(0.6))
fk["jaw"] = dict(control="jaw_master", gain=1.0)
J["lip_L"] = dict(parent="head", bone="DEF-lip.T.L", end="head", kind="ball", box_rad=B(0.8))
J["brow_L"] = dict(parent="head", bone="DEF-brow.T.L.001", end="head", kind="ball", box_rad=B(0.8))      # pivot: the brow.T.L.001 point (held by the head)
J["brow_L_tip"] = dict(parent="brow_L", bone="DEF-brow.T.L.002", end="tail", kind="tip")                  # the inner brow point brow.T.L.003 (the middle one copies 50/50)
# tongue: the Rigify chain runs from the TIP (DEF-tongue head, control 'tongue') back to the throat (DEF-tongue.002 tail, control 'tongue.003'); the builder's chain was rooted at the tip
for k in ("tongue", "tongue1", "tongue2", "tongue_tip"): J.pop(k, None)
J["tongue_root"] = dict(parent="jaw", bone="DEF-tongue.002", end="tail", kind="ball", box_rad=B(0.8))
J["tongue_mid2"] = dict(parent="tongue_root", bone="DEF-tongue.002", end="head", kind="ball", box_rad=B(0.8))
J["tongue_mid1"] = dict(parent="tongue_mid2", bone="DEF-tongue.001", end="head", kind="ball", box_rad=B(0.8))
J["tongue_tip"] = dict(parent="tongue_mid1", bone="DEF-tongue", end="head", kind="tip")
J["eye_L_aim"] = dict(parent="eye_L", bone="eye.L", end="head", kind="tip")
for k in ("tongue", "tongue1", "tongue2", "lip_L", "brow_L", "eye_L"): fk.pop(k, None)
m["x_loc"] = {"tongue_mid2": "tongue.002", "tongue_mid1": "tongue.001", "tongue_tip": "tongue", "lip_L_tip": "lips.L", "brow_L_tip": "brow.T.L.003", "eye_L_aim": "eye.L"}
mf = m["mesh_follow"]; mf["DEF-tongue"] = "tongue_mid1"; mf["DEF-tongue.001"] = "tongue_mid2"; mf["DEF-tongue.002"] = "tongue_root"
for n in ("DEF-brow.T.L.001", "DEF-brow.T.L.002", "DEF-brow.T.L.003"): m["mesh_follow"][n] = "head"
for k in ("jaw", "eye_L", "eye_L_tip", "eye_L_aim"): J[k]["read"] = J[k]["bone"]   # non-deform bones: named as read bones too, so the kit's map check (check_map.run) accepts the map and runs its posing tests
out = (__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/review/patch/human_face_hand_fixed.json")
json.dump(m, open(out, "w"), indent=1); print("written", out, len(J), "joints")
