"""VAR copy of v5_2/scripts/scen5.py with a "cloudrig" name table added (marked VAR). Everything else unchanged."""
"""V5 stage 2: the scenarios S1 to S8, N1 to N10 and the lock cases E1 to E5 of the pins review (targets as defined there, ported from its rv_scen.py and rv_locks.py), written
against short joint names so that the same scenario runs on the plain biped (Mixamo names) and on the Rigify light biped. No bpy here."""
import numpy as np

SHORT = ["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head", "HeadTop", "LeftShoulder", "RightShoulder", "LeftArm", "RightArm", "LeftForeArm", "RightForeArm", "LeftHand", "RightHand",
         "LeftHandTip", "RightHandTip", "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase", "LeftToeTip", "RightToeTip"]
NAMES = {
    "plain": {s: "mixamorig:" + s for s in SHORT},
    "rigify": dict(Hips="hips", Spine="spine1", Spine1="spine2", Spine2="spine3", Neck="neck", Head="head", HeadTop="head_end", LeftShoulder="clav_L", RightShoulder="clav_R",
                   LeftArm="uarm_L", RightArm="uarm_R", LeftForeArm="farm_L", RightForeArm="farm_R", LeftHand="hand_L", RightHand="hand_R", LeftHandTip="hand_end_L", RightHandTip="hand_end_R",
                   LeftUpLeg="thigh_L", RightUpLeg="thigh_R", LeftLeg="shin_L", RightLeg="shin_R", LeftFoot="foot_L", RightFoot="foot_R", LeftToeBase="toe_L", RightToeBase="toe_R",
                   LeftToeTip="toe_end_L", RightToeTip="toe_end_R"),
    "cloudrig": dict(Hips="hips", Spine="spine1", Spine1="spine1", Spine2="spine2", Neck="neck", Head="head", HeadTop="head_end", LeftShoulder="clav_L", RightShoulder="clav_R",
                     LeftArm="uarm_L", RightArm="uarm_R", LeftForeArm="farm_L", RightForeArm="farm_R", LeftHand="hand_L", RightHand="hand_R", LeftHandTip="hand_end_L", RightHandTip="hand_end_R",
                     LeftUpLeg="thigh_L", RightUpLeg="thigh_R", LeftLeg="shin_L", RightLeg="shin_R", LeftFoot="foot_L", RightFoot="foot_R", LeftToeBase="toe_L", RightToeBase="toe_R",
                     LeftToeTip="toe_end_L", RightToeTip="toe_end_R"),  # VAR: the CloudRig light biped has two spine joints; Spine and Spine1 -> spine1, Spine2 (the chest of the tasks) -> spine2
}
NAMES["plain"].update(HeadTop="mixamorig:HeadTop_End.tip", LeftHandTip="mixamorig:LeftHand.tip", RightHandTip="mixamorig:RightHand.tip", LeftToeTip="mixamorig:LeftToe_End.tip", RightToeTip="mixamorig:RightToe_End.tip")
# the pinnable parts (the review's PARTS): part id -> short joint names. A part pins every joint listed by location; the orient joint (ORIENT_J) is pinned in orientation too when the
# scenario names it in `orient`.
PARTS = {"hips": ["Hips"], "head": ["Head"], "chest": ["Spine2"], "neck": ["Neck"], "shR": ["RightArm"], "shL": ["LeftArm"], "elbR": ["RightForeArm"], "elbL": ["LeftForeArm"],
         "kneeR": ["RightLeg"], "kneeL": ["LeftLeg"], "wristR": ["RightHand"], "wristL": ["LeftHand"], "handL": ["LeftHand", "LeftHandTip"], "handR": ["RightHand", "RightHandTip"],
         "footL": ["LeftFoot", "LeftToeBase", "LeftToeTip"], "footR": ["RightFoot", "RightToeBase", "RightToeTip"], "ankleL": ["LeftFoot"], "ankleR": ["RightFoot"], "toeR": ["RightToeBase"]}
ORIENT_J = {"hips": "Hips", "head": "Head", "handL": "LeftHand", "handR": "RightHand", "footL": "LeftFoot", "footR": "RightFoot", "chest": "Spine2", "wristR": "RightHand",
            "wristL": "LeftHand", "ankleL": "LeftFoot", "ankleR": "RightFoot", "neck": "Neck", "toeR": "RightToeBase"}


def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)


class Subject:
    def __init__(self, kind, S, fwd, up):
        self.kind = kind; self.S = S; self.names = NAMES[kind]
        for s_, n in self.names.items():
            if n not in S.idx: raise KeyError("%s: joint %s (%s) not in the puppet skeleton" % (kind, n, s_))
        self.FWD = np.asarray(fwd, float); self.UP = np.asarray(up, float)
        r = S.P0[S.idx[self.names["RightArm"]]] - S.P0[S.idx[self.names["LeftArm"]]]; r = r - (r @ self.UP) * self.UP
        self.RIGHT = unit(r); self.LEFT = -self.RIGHT
    def n(self, s): return self.names[s]
    def j(self, s): return self.S.idx[self.names[s]]
    def p(self, s): return self.S.P0[self.S.idx[self.names[s]]]


def scenarios(B):
    """S1..S7 as in the review (S8 below), N1..N10. Each: dict(parts, orient (short joint names held in orientation), drags=[(label, dragged short name, absolute target)], note)."""
    p = B.p; FWD, UP, RIGHT, LEFT = B.FWD, B.UP, B.RIGHT, B.LEFT
    tip = p("RightHandTip")
    T1 = ("up300+fwd300", "RightHandTip", tip + 0.3 * UP + 0.3 * FWD)
    T2 = ("out212+up212+fwd300", "RightHandTip", tip + 0.212 * RIGHT + 0.212 * UP + 0.3 * FWD)
    armL = float(np.linalg.norm(tip - p("RightArm")))
    arc_dirs = [(0.0, -0.6, 0.8), (0.5, -0.3, 0.8), (0.8, 0.0, 0.6), (0.9, 0.3, 0.3), (0.6, 0.7, 0.35), (0.1, 0.95, 0.3), (0.7, 0.2, -0.5), (0.6, -0.3, -0.4)]
    arc = [("arc%d" % (k + 1), "RightHandTip", p("RightArm") + 0.8 * armL * unit(f * FWD + u * UP + o * RIGHT)) for k, (f, u, o) in enumerate(arc_dirs)]
    fl = float(np.linalg.norm(tip - p("RightForeArm")))
    el_dirs = [("fwd", (1, 0, 0.2)), ("up", (0, 1, 0.3)), ("down", (0, -1, 0.3)), ("back", (-1, 0, 0.3)), ("across", (0.4, 0, -1)), ("fwd-up", (0.7, 0.7, 0.2))]
    elb = [("elbow-" + n, "RightHandTip", p("RightForeArm") + 0.9 * fl * unit(f * FWD + u * UP + o * RIGHT)) for n, (f, u, o) in el_dirs]
    s5 = [("hips down60", "Hips", p("Hips") - 0.06 * UP), ("hips down120", "Hips", p("Hips") - 0.12 * UP), ("hips fwd100", "Hips", p("Hips") + 0.10 * FWD),
          ("hips side100", "Hips", p("Hips") + 0.10 * RIGHT), ("chest down100", "Spine2", p("Spine2") - 0.10 * UP), ("chest fwd120", "Spine2", p("Spine2") + 0.12 * FWD),
          ("chest side100", "Spine2", p("Spine2") + 0.10 * RIGHT), ("L shoulder back120", "LeftArm", p("LeftArm") - 0.12 * FWD)]
    s7 = [("up150+fwd250", "RightFoot", p("RightFoot") + 0.15 * UP + 0.25 * FWD), ("up250+fwd400", "RightFoot", p("RightFoot") + 0.25 * UP + 0.40 * FWD)]
    four = ["handL", "handR", "footL", "footR"]; feet = ["footL", "footR"]; fo = ["LeftFoot", "RightFoot"]
    sc = {
        "S1": dict(parts=["hips"], orient=["Hips"], drags=[T1, T2], note="pin hips; pull right hand"),
        "S2": dict(parts=["hips", "head"], orient=["Hips", "Head"], drags=[T1, T2], note="pin hips and head; pull right hand"),
        "S3": dict(parts=["shR", "shL"], orient=[], drags=arc, note="pin both shoulders; sweep the right hand, 8 targets"),
        "S4": dict(parts=["elbR"], orient=[], drags=elb, note="pin right elbow; place the hand around it, 6 targets"),
        "S5": dict(parts=four, orient=["LeftHand", "RightHand", "LeftFoot", "RightFoot"], drags=s5, note="pin hands and feet; drag hips, chest, shoulder"),
        "S6": dict(parts=[], orient=[], drags=[T1, T2], note="nothing pinned; pull right hand"),
        "S7": dict(parts=["footL"], orient=["LeftFoot"], drags=s7, note="pin left foot; pull right foot up and forward"),
        "N1": dict(parts=feet, orient=fo, drags=[("reach low+in", "RightHandTip", tip + 0.35 * FWD - 0.70 * UP + 0.25 * LEFT)], note="feet pinned; right hand down to knee height, in front"),
        "N2": dict(parts=feet, orient=fo, drags=[("overhead", "RightHandTip", tip + 0.45 * UP + 0.25 * LEFT)], note="feet pinned; right hand overhead"),
        "N3": dict(parts=feet + ["handL"], orient=fo + ["LeftHand"], drags=[("fwd350+in300", "RightHandTip", tip + 0.35 * FWD + 0.30 * LEFT)], note="feet and left hand pinned; right hand forward and in"),
        "N4": dict(parts=["hips"], orient=["Hips"], drags=[("head top fwd200", "HeadTop", p("HeadTop") + 0.20 * FWD)], note="hips pinned; head top forward (lean)"),
        "N5": dict(parts=[], orient=[], drags=[("kick fwd300+up300", "LeftFoot", p("LeftFoot") + 0.30 * FWD + 0.30 * UP)], note="nothing pinned; left foot kick"),
        "N6": dict(parts=feet, orient=fo, drags=[("chest back120+down80", "Spine2", p("Spine2") - 0.12 * FWD - 0.08 * UP)], note="feet pinned; chest back and down"),
        "N7": dict(parts=feet + ["handR"], orient=fo + ["RightHand"], drags=[("hips back150", "Hips", p("Hips") - 0.15 * FWD)], note="feet and right hand pinned; hips back"),
        "N8": dict(parts=["head"], orient=["Head"], drags=[("hips fwd150", "Hips", p("Hips") + 0.15 * FWD)], note="head pinned; hips forward"),
        "N9": dict(parts=feet, orient=fo, drags=[("L hand to R knee", "LeftHandTip", p("RightLeg") + 0.12 * FWD)], note="feet pinned; left hand across to right knee"),
        "N10": dict(parts=[], orient=[], drags=[("hips down300", "Hips", p("Hips") - 0.30 * UP)], note="nothing pinned; hips down 300"),
    }
    return sc


def s8_steps(B):
    """S8: the sequence of the review. Each step: pose -> (label, dragged, target, parts, orient). Targets that depend on the pose are taken from the pose the previous drag left."""
    FWD, UP, RIGHT = B.FWD, B.UP, B.RIGHT; tip0 = B.p("RightHandTip")
    armL = float(np.linalg.norm(tip0 - B.p("RightArm"))); fl = float(np.linalg.norm(tip0 - B.p("RightForeArm")))
    st = [lambda ps: ("1 big move", "RightHandTip", tip0 + 0.3 * UP + 0.3 * FWD, [], [])]
    for lab, (f, u, o) in [("2a sweep fwd", (0.8, 0.0, 0.6)), ("2b sweep fwd-up", (0.6, 0.7, 0.35)), ("2c sweep across", (0.7, 0.2, -0.5))]:
        st.append(lambda ps, lab=lab, f=f, u=u, o=o: (lab, "RightHandTip", ps.P[B.j("RightArm")] + 0.8 * armL * unit(f * FWD + u * UP + o * RIGHT), ["shR", "shL"], []))
    for lab, (f, u, o) in [("3a place elbow-up", (0, 1, 0.3)), ("3b place elbow-fwd", (1, 0, 0.2))]:
        st.append(lambda ps, lab=lab, f=f, u=u, o=o: (lab, "RightHandTip", ps.P[B.j("RightForeArm")] + 0.9 * fl * unit(f * FWD + u * UP + o * RIGHT), ["elbR"], []))
    return st


def lock_cases(B):
    """E1..E5 (+E4b ball of the foot): the joint the kinds sit on, the base pins, the drags"""
    p = B.p; FWD, UP, RIGHT, LEFT = B.FWD, B.UP, B.RIGHT, B.LEFT; tip = p("RightHandTip"); feet = ["footL", "footR"]; fo = ["LeftFoot", "RightFoot"]
    return {
        "E1": dict(joint="RightHand", base=([], []), note="drag the right elbow; kinds on the right wrist",
                   drags=[("elbow up150", "RightForeArm", p("RightForeArm") + 0.15 * UP), ("elbow fwd150+up100", "RightForeArm", p("RightForeArm") + 0.15 * FWD + 0.10 * UP),
                          ("elbow down200+in100", "RightForeArm", p("RightForeArm") - 0.20 * UP + 0.10 * LEFT)]),
        "E2": dict(joint="Neck", base=(feet, fo), note="feet pinned; drag chest or hips; kinds on the neck",
                   drags=[("chest fwd150", "Spine2", p("Spine2") + 0.15 * FWD), ("chest right120", "Spine2", p("Spine2") + 0.12 * RIGHT), ("hips down120+fwd60", "Hips", p("Hips") - 0.12 * UP + 0.06 * FWD),
                          ("chest back100+down60", "Spine2", p("Spine2") - 0.10 * FWD - 0.06 * UP)]),
        "E2b": dict(joint="Neck", base=([], []), note="nothing pinned; pull the right hand; kinds on the neck",
                    drags=[("hand up300+fwd300", "RightHandTip", tip + 0.3 * UP + 0.3 * FWD), ("hand fwd400+in300", "RightHandTip", tip + 0.4 * FWD + 0.3 * LEFT)]),
        "E3": dict(joint="RightArm", base=([], []), note="nothing pinned; pull the right hand; kinds on the right shoulder joint",
                   drags=[("in reach: fwd300+in250", "RightHandTip", tip + 0.30 * FWD + 0.25 * LEFT), ("in reach: down400+fwd200", "RightHandTip", tip - 0.40 * UP + 0.20 * FWD),
                          ("out of reach: up300+fwd300", "RightHandTip", tip + 0.3 * UP + 0.3 * FWD)]),
        "E4": dict(joint="RightFoot", base=(["footL"], ["LeftFoot"]), note="left foot pinned fully; drag hips; kinds on the right ankle",
                   drags=[("hips down150", "Hips", p("Hips") - 0.15 * UP), ("hips fwd150+down60", "Hips", p("Hips") + 0.15 * FWD - 0.06 * UP), ("hips back120+down80", "Hips", p("Hips") - 0.12 * FWD - 0.08 * UP)]),
        "E5": dict(joint="Neck", base=(feet, fo), note="feet pinned; pull the top of the head; kinds on the neck",
                   drags=[("head top fwd120", "HeadTop", p("HeadTop") + 0.12 * FWD), ("head top left120+down60", "HeadTop", p("HeadTop") + 0.12 * LEFT - 0.06 * UP)]),
        "E4b": dict(joint="RightToeBase", base=(["footL"], ["LeftFoot"]), note="left foot pinned fully; drag hips; kinds on the right ball of the foot",
                    drags=[("hips down150", "Hips", p("Hips") - 0.15 * UP), ("hips fwd150+down60", "Hips", p("Hips") + 0.15 * FWD - 0.06 * UP), ("hips back120+down80", "Hips", p("Hips") - 0.12 * FWD - 0.08 * UP)]),
    }


KINDS = ["none", "PIN_loc", "PIN_rot", "PIN_both", "LOCK_rot", "LOCK_stop", "LOCK_both"]
PID = {"RightHand": "wristR", "Neck": "neck", "RightArm": "shR", "RightFoot": "ankleR", "RightToeBase": "toeR", "Head": "head"}


def kind_specs(kind, jn, base_parts, base_orient):
    """(pin short joint list with kind, locks) for a kind on joint jn. Returns (parts, orient, extra_pins [(short, kind)], locks [(short, stop, rot)])"""
    extra = []; locks = []
    if kind == "PIN_loc": extra.append((jn, "loc"))
    if kind == "PIN_both": extra.append((jn, "both"))
    if kind == "PIN_rot": extra.append((jn, "rot"))
    if kind == "LOCK_rot": locks.append((jn, False, True))
    if kind == "LOCK_stop": locks.append((jn, True, False))
    if kind == "LOCK_both": locks.append((jn, True, True))
    return list(base_parts), list(base_orient), extra, locks
