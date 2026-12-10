"""Reviewer pictures, drawn from the evaluated rig mesh captured by rvr.py (caps_*.npz). Mesh drawing reused from the tester's drawrc.py (itself from v5_3/review/scripts/draw53r.py); only the output folder differs."""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/rigcreator/scripts"))
import numpy as np
import drawrc as D
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/rigcreator/review/")
D.PIC = RV + "pictures/"; os.makedirs(D.PIC, exist_ok=True)
L = lambda f: np.load(RV + "out/" + f)
feet = ["foot_L", "foot_R", "toe_L", "toe_R"]
FOOT = "Ghost = start pose, solid = end pose (rig mesh, evaluated), red ring = pinned joint at start, yellow x = last mouse target, dark skeleton = rig joints at the end."

# 1. T02 (hips + head pinned, hand forward) and then a 30 mm drag of the left hand: tester's working map vs the map with spine1's own twist removed
a = L("x02_read/caps_rigcreator_v53_x02read.npz"); b = L("x02_tw0/caps_rigcreator_v53_x02tw0.npz")
D.sheet("rv_1_t02_spine_twist.png", "Rig Creator: T02 then a 30 mm left-hand drag (hips+head pinned, then hips pinned)", [
    D.col(a, "X02_A", "rc_read.json (tester's map)", ["hips", "head"], "drag 3: hand stops 104 mm short of a\npoint in reach, chest and left arm\ndo not move (rig-solver gap 166 mm);\nnext drag: left hand jumps 145 mm on\nthe first frame, then stays 145 mm\nfrom the mouse (unfollowed)"),
    D.col(b, "X02_A", "rc_read + spine1 twist removed (review)", ["hips", "head"], "drag 3: miss 1 mm, gap 0.1 mm;\nnext drag: miss 0.3 mm\n(but drags 1-2 now reach less:\n81 / 252 mm short, the spine is\nlocked, see finding 2)")], FOOT, size=(10, 10))

# 2. Rigify light biped: T01 and T09 with the DEF read map (v5.3 map) and the ORG read map (kit's own readorg map)
a = L("rigall_def/caps_rigify_v53_def.npz"); b = L("rigall_org/caps_rigify_v53_org.npz")
D.sheet("rv_2_rigify_def_vs_org_read.png", "Rigify light biped: deform bones read (v5.3 map) vs ORG bones read (readorg map)", [
    D.col(a, "T01_A", "T01 DEF read: hand 81 mm short", ["hips"], "612 unfollowed moves,\nrig-solver gap 130 mm"),
    D.col(b, "T01_A", "T01 ORG read: 1 mm", ["hips"], "0 unfollowed"),
    D.col(a, "T09_A", "T09 DEF read: hand 256 mm short", feet + ["farm_R"], "354 unfollowed, gap 257 mm:\nthe 'calm' Rigify T09 is a hand\nthat cannot follow"),
    D.col(b, "T09_A", "T09 ORG read: 1 mm", feet + ["farm_R"], "0 unfollowed, 28 in-reach pops")], FOOT, size=(16, 10))

# 3. IK switch after posing with the tool (the add-on's switch simulated by its driven influence, no snap)
m = L("misc_read/caps_rigcreator_v53_misc.npz")
c = D.col(m, "ikswitch", "Right arm + left leg switched to IK after posing", [], "hand jumps 358 mm, foot 335 mm\n(mesh up to 462 mm): the limbs go\nback to the untouched IK controls.\nDragging the hand afterwards moves\nnothing (42 unfollowed, gap 270 mm).")
c["P1"] = None
D.sheet("rv_3_ik_switch_after_posing.png", "Rig Creator: switched to IK after posing\n(ghost = FK pose made with the tool, solid = after the switch)", [c], "Switch simulated: the add-on's driven influences set to 1.\nThe add-on was not run: any snap it offers is not tested.", size=(7, 10))

# 4. Blind tasks (reviewer's own, never used for tuning), rc_read.json
z = L("blind_read/caps_rigcreator_v53_blindread.npz")
D.sheet("rv_4_blind_tasks.png", "Rig Creator, rc_read.json, reviewer's blind tasks: end poses", [
    D.col(z, "U02_A", "U02 hand behind the back", feet, "8 pops in reach, worst 29 mm\nmiss 6 mm"),
    D.col(z, "U05_A", "U05 hips+feet pinned: shoulders twist", feet + ["hips"], "shoulder 90 mm short\n(no unfollowed)"),
    D.col(z, "U07_A", "U07 elbow pinned: hand sweeps", feet + ["farm_R"], "23 pops in reach, worst 25 mm"),
    D.col(z, "U04_A", "U04 left hand high, then over head", feet, "10 pops in reach, worst 24 mm")], FOOT, size=(16, 10))

# 5. A start pose made by hand with the rig's own controls (limb roll included), then a hand drag (hips pinned) and a hips drag (feet pinned): old map vs read map
a = L("misc_base/caps_rigcreator_v53_hsbase.npz"); b = L("misc_read/caps_rigcreator_v53_misc.npz")
D.sheet("rv_5_hand_made_start.png", "Rig Creator: start pose made by hand (limbs rolled), then two drags", [
    D.col(a, "hand_limbs_only", "first map (deform bones read)", [], "press read 70 mm off the rig;\nhand 70 mm from the mouse,\n36 unfollowed; hips drag: pins\ncaptured 64 mm off"),
    D.col(b, "hand_limbs_only", "rc_read.json", [], "press read 1.6 mm off;\nhand 2.5 mm, 0 unfollowed;\npins captured 1.6 mm off")], FOOT, size=(10, 10))
