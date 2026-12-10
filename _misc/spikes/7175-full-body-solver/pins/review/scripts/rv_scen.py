"""Scenarios for the review. S1 to S8: the tester's scenarios, re-coded from the report text (same pins, same targets).
N1 to N10: my own targets and pin sets (not used by the tester). Each drag: (label, dragged joint short name, absolute target, pinned parts, orient joints)."""
import numpy as np
from rv_core import mx, unit, FWD, UP, RIGHT, LEFT


def s_scen(B):
    p = lambda n: B.P(mx(n))
    tip = p("RightHand.tip")
    T1 = ("up300+fwd300", "RightHand.tip", tip + 0.3 * UP + 0.3 * FWD)
    T2 = ("out212+up212+fwd300", "RightHand.tip", tip + 0.212 * RIGHT + 0.212 * UP + 0.3 * FWD)
    armL = float(np.linalg.norm(tip - p("RightArm")))
    arc_dirs = [(0.0, -0.6, 0.8), (0.5, -0.3, 0.8), (0.8, 0.0, 0.6), (0.9, 0.3, 0.3), (0.6, 0.7, 0.35), (0.1, 0.95, 0.3), (0.7, 0.2, -0.5), (0.6, -0.3, -0.4)]
    arc = [("arc%d" % (k + 1), "RightHand.tip", p("RightArm") + 0.8 * armL * unit(f * FWD + u * UP + o * RIGHT)) for k, (f, u, o) in enumerate(arc_dirs)]
    fl = float(np.linalg.norm(tip - p("RightForeArm")))
    el_dirs = [("fwd", (1, 0, 0.2)), ("up", (0, 1, 0.3)), ("down", (0, -1, 0.3)), ("back", (-1, 0, 0.3)), ("across", (0.4, 0, -1)), ("fwd-up", (0.7, 0.7, 0.2))]
    elb = [("elbow-" + n, "RightHand.tip", p("RightForeArm") + 0.9 * fl * unit(f * FWD + u * UP + o * RIGHT)) for n, (f, u, o) in el_dirs]
    s5 = [("hips down60", "Hips", p("Hips") - 0.06 * UP), ("hips down120", "Hips", p("Hips") - 0.12 * UP), ("hips fwd100", "Hips", p("Hips") + 0.10 * FWD),
          ("hips side100", "Hips", p("Hips") + 0.10 * RIGHT), ("chest down100", "Spine2", p("Spine2") - 0.10 * UP), ("chest fwd120", "Spine2", p("Spine2") + 0.12 * FWD),
          ("chest side100", "Spine2", p("Spine2") + 0.10 * RIGHT), ("L shoulder back120", "LeftArm", p("LeftArm") - 0.12 * FWD)]
    s7 = [("up150+fwd250", "RightFoot", p("RightFoot") + 0.15 * UP + 0.25 * FWD), ("up250+fwd400", "RightFoot", p("RightFoot") + 0.25 * UP + 0.40 * FWD)]
    four = ["handL", "handR", "footL", "footR"]
    return {
        "S1": dict(parts=["hips"], orient=["Hips"], drags=[T1, T2], note="pin hips; pull right hand"),
        "S2": dict(parts=["hips", "head"], orient=["Hips", "Head"], drags=[T1, T2], note="pin hips and head; pull right hand"),
        "S3": dict(parts=["shR", "shL"], orient=[], drags=arc, note="pin both shoulders; sweep the right hand, 8 targets"),
        "S4": dict(parts=["elbR"], orient=[], drags=elb, note="pin right elbow; place the hand around it, 6 targets"),
        "S5": dict(parts=four, orient=["LeftHand", "RightHand", "LeftFoot", "RightFoot"], drags=s5, note="pin hands and feet; drag hips, chest, shoulder"),
        "S6": dict(parts=[], orient=[], drags=[T1, T2], note="nothing pinned; pull right hand"),
        "S7": dict(parts=["footL"], orient=["LeftFoot"], drags=s7, note="pin left foot; pull right foot up and forward"),
    }


def s8_steps(B, pose):
    """S8 sequence as the report describes it. Returns a list of callables pose -> (label, dragged, target, parts, orient) (targets depend on the pose)."""
    tip0 = B.P(mx("RightHand.tip"))
    armL = float(np.linalg.norm(tip0 - B.P(mx("RightArm")))); fl = float(np.linalg.norm(tip0 - B.P(mx("RightForeArm"))))
    ix = B.ix
    st = [lambda ps: ("1 big move", "RightHand.tip", tip0 + 0.3 * UP + 0.3 * FWD, [], [])]
    for lab, (f, u, o) in [("2a sweep fwd", (0.8, 0.0, 0.6)), ("2b sweep fwd-up", (0.6, 0.7, 0.35)), ("2c sweep across", (0.7, 0.2, -0.5))]:
        st.append(lambda ps, lab=lab, f=f, u=u, o=o: (lab, "RightHand.tip", ps.P[ix[mx("RightArm")]] + 0.8 * armL * unit(f * FWD + u * UP + o * RIGHT), ["shR", "shL"], []))
    for lab, (f, u, o) in [("3a place elbow-up", (0, 1, 0.3)), ("3b place elbow-fwd", (1, 0, 0.2))]:
        st.append(lambda ps, lab=lab, f=f, u=u, o=o: (lab, "RightHand.tip", ps.P[ix[mx("RightForeArm")]] + 0.9 * fl * unit(f * FWD + u * UP + o * RIGHT), ["elbR"], []))
    return st


def n_scen(B):
    """my own targets and pin sets (not in the tester's run)"""
    p = lambda n: B.P(mx(n))
    feet = ["footL", "footR"]; fo = ["LeftFoot", "RightFoot"]
    return {
        "N1": dict(parts=feet, orient=fo, drags=[("reach low+in", "RightHand.tip", p("RightHand.tip") + 0.35 * FWD - 0.70 * UP + 0.25 * LEFT)], note="feet pinned; right hand down to knee height, in front"),
        "N2": dict(parts=feet, orient=fo, drags=[("overhead", "RightHand.tip", p("RightHand.tip") + 0.45 * UP + 0.25 * LEFT)], note="feet pinned; right hand overhead"),
        "N3": dict(parts=feet + ["handL"], orient=fo + ["LeftHand"], drags=[("fwd350+in300", "RightHand.tip", p("RightHand.tip") + 0.35 * FWD + 0.30 * LEFT)], note="feet and left hand pinned; right hand forward and in"),
        "N4": dict(parts=["hips"], orient=["Hips"], drags=[("head top fwd200", "HeadTop_End.tip", p("HeadTop_End.tip") + 0.20 * FWD)], note="hips pinned; head top forward (lean)"),
        "N5": dict(parts=[], orient=[], drags=[("kick fwd300+up300", "LeftFoot", p("LeftFoot") + 0.30 * FWD + 0.30 * UP)], note="nothing pinned; left foot kick"),
        "N6": dict(parts=feet, orient=fo, drags=[("chest back120+down80", "Spine2", p("Spine2") - 0.12 * FWD - 0.08 * UP)], note="feet pinned; chest back and down"),
        "N7": dict(parts=feet + ["handR"], orient=fo + ["RightHand"], drags=[("hips back150", "Hips", p("Hips") - 0.15 * FWD)], note="feet and right hand pinned; hips back"),
        "N8": dict(parts=["head"], orient=["Head"], drags=[("hips fwd150", "Hips", p("Hips") + 0.15 * FWD)], note="head pinned; hips forward"),
        "N9": dict(parts=feet, orient=fo, drags=[("L hand to R knee", "LeftHand.tip", p("RightLeg") + 0.12 * FWD)], note="feet pinned; left hand across to right knee"),
        "N10": dict(parts=[], orient=[], drags=[("hips down300", "Hips", p("Hips") - 0.30 * UP)], note="nothing pinned; hips down 300"),
    }
