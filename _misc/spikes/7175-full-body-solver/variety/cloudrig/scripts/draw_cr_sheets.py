# executed by draw_cr.py (names: load, cap, sheet, V, which)
import json
def R_(tag):
    return json.load(open(V + "results/tasks/r_%s_v53_%s.json" % ("rigify" if "rigify" in tag else "cloudrig", tag)))
def stat(tag, task, route="A"):
    d = R_(tag); t = [x for x in d["tasks"] if x["task"].startswith(task) and x["route"] == route][0]["drags"]
    return dict(miss=max(x["miss_release_mm"] for x in t), pops=sum(x["pops"] for x in t), gap=max(x["gap_mm"]["max"] for x in t), slip=max(x["slip_max_mm"] for x in t), free=max(x["free_moved_mm"] for x in t))
def line(tag, task):
    s = stat(tag, task); return "%s %s: miss %.0f mm, pops %d, rig-vs-solver gap max %.0f mm, pin slip %.1f mm" % (task, tag, s["miss"], s["pops"], s["gap"], s["slip"])
PINS = {"T01": ["hips"], "T02": ["hips", "head"], "T03": ["foot_L", "foot_R", "hand_L", "hand_R"], "T05": ["foot_L", "foot_R"], "T06": ["foot_L", "foot_R"], "T07": ["foot_L", "foot_R"], "T09": ["foot_L", "foot_R", "farm_R"],
        "T11": ["foot_L", "foot_R"], "T12": ["foot_L", "foot_R", "hips"], "T14": ["foot_R"], "T16": ["hand_L"], "T10": ["foot_L", "foot_R"], "T13": ["foot_L", "foot_R", "hips", "hand_L"]}
TT = {"T01": "T01 hips pinned: arm overhead, forward, down", "T02": "T02 hips + head pinned: hand forward (out of reach)", "T06": "T06 feet pinned: reach to the other knee", "T07": "T07 crouch, then hand to the floor",
      "T09": "T09 elbow pinned: place the hand", "T11": "T11 feet pinned: chest back, side, forward", "T12": "T12 feet + hips pinned: head looks down", "T14": "T14 knee up, then foot onto a step", "T16": "T16 left hand pinned: hips sideways",
      "T05": "T05 step forward, shift weight", "T03": "T03 hands + feet pinned: shift hips", "T10": "T10 neck locked: sweep the hips"}
def C(z, tag, task, head=None, extra=""):
    return cap(z, task + "_A", head or TT[task], line(tag, task) + extra, pins=PINS.get(task, []))
zf = load("fk_LIKOR"); zs = load("stored_LIKOR")
if "poses" in which:
    sheet("cr1_FK_end_poses_a.png", "CloudRig light biped, full FK, map LIKOR: end poses (ghost = start, solid = end, pink circle = pin, x = mouse target)", [C(zf, "fk_LIKOR", t) for t in ("T01", "T07", "T09", "T14")],
          "evaluated rig mesh, route A of the review tasks, puppet preset through the window loop. Lines = solver joints.")
    sheet("cr2_FK_end_poses_b.png", "CloudRig light biped, full FK, map LIKOR: end poses, second set", [C(zf, "fk_LIKOR", t) for t in ("T06", "T11", "T12", "T16")],
          "evaluated rig mesh, route A. T16: hips dragged sideways with the left hand pinned.")
    sheet("cr3_stored_IK_end_poses.png", "CloudRig, file's own stored state (every limb and the spine in IK), map LIKOR: end poses", [C(zs, "stored_LIKOR", t) for t in ("T07", "T09", "T11", "T14")],
          "the writer drives IK-Hand / IK-Foot targets, the poles and CHST-Spine; same tasks as the FK sheets")
if "wrong" in which:
    zc = load("fk_LIKORc"); zr = load("fk_rigify", "rigify")
    sheet("cr4_wrong_T02_spine_twist.png", "What went wrong: T02 (hips + head pinned, hand pulled out of reach): the rig stops following the solver", [
        C(zf, "fk_LIKOR", "T02", "FK, map LIKOR"), C(zs, "stored_LIKOR", "T02", "stored IK, map LIKOR"), C(zc, "fk_LIKORc", "T02", "FK, map LIKORc (reads ORG Chest)"), C(zr, "fk_rigify", "T02", "Rigify light biped, same task")],
        "LIKOR: the solver twists the spine about its own axis; the DEF spine bones (Stretch-To) cannot show twist, so the next press reads a wrong pose (read-back gap up to 805 mm).", shared=False)
    zw = load("stored_Tweak")
    sheet("cr5_wrong_weakmap_stored.png", "What went wrong with the deliberately weak map T (FK-Spine / FK-Chest written while a constraint overrides them): reported, left alone, rig does not follow", [
        C(zw, "stored_Tweak", "T07", "map T, stored IK state"), C(zs, "stored_LIKOR", "T07", "map LIKOR, same state"), C(zw, "stored_Tweak", "T06", "map T, stored IK state"), C(zs, "stored_LIKOR", "T06", "map LIKOR, same state")],
        "map T: overridden = FK-Chest, FK-Spine in every drag; 4229 unfollowed moves over the run.")
if "rigify" in which:
    zr = load("fk_rigify", "rigify")
    sheet("cr6_compare_rigify.png", "Same tasks, CloudRig (full FK, LIKOR) against the Rigify light biped", [C(zf, "fk_LIKOR", "T07", "CloudRig T07"), C(zr, "fk_rigify", "T07", "Rigify T07"), C(zf, "fk_LIKOR", "T09", "CloudRig T09"), C(zr, "fk_rigify", "T09", "Rigify T09")],
          "T07: hips 350 mm down, then the hand to the floor (out of reach). T09: elbow pinned, hand placed around it.")
if "carry" in which:
    import numpy as _np
    cols = []
    for cm in ("rigid", "hang", "room"):
        z = _np.load(V + "results/carry/caps_cloudrig_v53_stored_LIKOR_%s.npz" % cm)
        r = [x for x in json.load(open(V + "results/carry/r_cloudrig_v53_stored_LIKOR_%s.json" % cm))["carry"] if x["case"].startswith("C1")][0]
        cols.append(cap(z, "carry_C1", "carry mode: %s" % cm, "C1 hips 300 mm sideways, left hand pinned (stored IK state, LIKOR): chest tilts %.0f deg, free right hand rises %.0f mm, left hand pin slip %.1f mm" % (r["chest_tilt_deg"], r["hand_height_mm"]["R"], r["slip_max"]), pins=["hand_L"]))
    sheet("cr7_carry_modes_hips_sideways.png", "Carry modes on the one trunk drag where they differ (CloudRig, file's stored IK state)", cols, "chest drags, crouches and hips arcs gave identical poses in all three modes (table in REPORT.md)")
