# REVIEW: the sheets (exec'd by draw_rev.py; col(test, key, head, cap, hot, tag), sheet(name, title, cols, foot))
if "s1" in which:
    sheet("rev_1_chest_cannot_bend.png", "Chest dragged with the hips pinned: the spine does not bend (map share rule), and the same on Rigify", [
        col("limits", "lim_L2", "chest toe-touch, map as is", "feet + hips pinned, chest asked 461 mm\nforward-down: moved 1.3 mm\n(spine turns 0.08 deg)", tag="lim_base"),
        col("limits", "lim_L2", "same drag, share_groups removed", "chest moves 81 mm, both spine\njoints 25.5 deg = the map's\nguessed spine limit (+-0.45 rad)", tag="lim_noshare"),
        col("limits", "lim_L3", "chest back-bend, map as is", "asked 206 mm, moved 1.5 mm", tag="lim_base"),
        col("joints6", "j6_Spine2_1", "chest, hips pinned, hand path", "asked about 150 mm: miss 122 mm\n(the body cannot lean at the waist)")],
        "ghost = start. " + FOOT)
if "s2" in which:
    sheet("rev_2_handposed_beyond_limits.png", "A pose made by hand with the rig's own controls, past the map's guessed limits: the tool's skeleton is not on the mesh", [
        col("handfk", "hf_beyond_RightHandTip", "hand dragged 30 mm (hips pinned)", "wrist 80, spine 40+35, clavicle 35,\nankle 65 deg set by hand. The solver\nreads a clamped pose: its hand is 307 mm\naway from the mesh hand (dark lines);\nred 'could not follow 308 mm' after\nevery drag; touch writes nothing", hot=False),
        col("handfk", "hf_beyond_HeadTop", "head top dragged 30 mm", "the solver's head is 234 mm from\nthe mesh head; mesh moves 19 mm,\nmiss 233 mm", hot=False),
        col("handfk", "hf_inside_RightHandTip", "same, pose inside the limits", "solver skeleton on the mesh,\nread error 0.0 mm, miss 0.1 mm", hot=False),
        col("ikstored", "ikhand", "IK file, IK controls moved by hand", "foot IK turned 25 deg + raised:\nread 42 mm off (toe), clamp 9.9 deg,\nred 'could not follow 42 mm' on\nevery move", hot=False)],
        "ghost = hand-made pose before the drag; dark lines here = the SOLVER skeleton after the drag. " + FOOT)
if "s3" in which:
    sheet("rev_3_fk_to_ik_switch.png", "Switching a limb from FK to IK after posing: without snapping 232-484 mm, with the IK controls snapped by the kit's own writer 0.07 mm", [
        col("fk2ik", "f2i_nosnap_Hips", "crouch, switch to IK, no snap", "mesh jumps 232 mm: the arms go to\nthe IK hand targets left at rest\n(legs agree only because the feet\nwere pinned where the IK feet rest)"),
        col("fk2ik", "f2i_snap_Hips", "crouch, IK snapped first", "R.fit(pose, 'ik', items=IK targets,\npoles, IK toes) in FK mode: FK pose\nchanges 0.001 mm, switch jumps 0.07 mm,\n6.7 ms"),
        col("fk2ik", "f2i_nosnap_RightHandTip", "hand reach, switch, no snap", "mesh jumps 407 mm"),
        col("fk2ik", "f2i_snap_RightHandTip", "hand reach, IK snapped first", "switch jumps 0.01 mm, 5.6 ms")],
        "ghost = FK pose made with the tool; solid = after ik_fk_switch is set to IK. " + FOOT)
if "s4" in which:
    sheet("rev_4_reach_walls.png", "What the animator cannot reach: knee with hips pinned, squat depth (ankle guess), head drag pops", [
        col("joints6", "j6_LeftLeg_2", "knee up, right foot + hips pinned", "knee asked ~320 mm up-forward:\nmiss 149 mm, knee bend 5.5 deg\n(no limit hit)"),
        col("limits", "lim_L1", "crouch 450 mm, ankle +-50 (map)", "hips stop 265 mm down,\nmiss 188 mm", tag="lim_base"),
        col("limits", "lim_L1", "crouch 450 mm, ankle +-80", "miss 3.3 mm", tag="lim_ankle80"),
        col("joints6", "j6_HeadTop_1", "head top, hips pinned", "neck and head on their guessed\nbox limits (34 deg): in-reach pop\n96 mm, shown vs exact 219 mm")],
        "ghost = start. " + FOOT)
if "s5" in which:
    sheet("rev_5_long_session_and_keys.png", "30 drags in a row (pins on and off, remembered pose) and keys played back", [
        col("session30", "s30_upto10", "after 10 drags", "pins hold within 0.06 mm,\nmemory vs rig 0.06 mm", hot=False),
        col("session30", "s30_upto20", "after 20 drags", "memory vs rig <= 0.19 mm,\nno wound or flipped Euler", hot=False),
        col("session30", "s30_end", "after 30 drags", "read vs rig 0.004 mm, Euler max 41 deg,\nlocked channels untouched", hot=False),
        col("keys", "keys_mid10", "frame 10 between keys 1 and 20", "ghost = controls slerped, solid =\nBlender's Euler curves: 19.5 mm apart,\nkeys 1 / 20 replay 0.0 mm", hot=True)],
        "ghost = rest at the session start (1-3) / slerp in-between (4). " + FOOT)
