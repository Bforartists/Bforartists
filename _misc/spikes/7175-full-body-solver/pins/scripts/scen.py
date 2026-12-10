"""Scenario table for the plain biped (subject A) and the stiffness variants. Character frame: up +Z, forward -Y, the character's right side is -X."""
import numpy as np
from pinslib import mx

FWD = np.array([0, -1.0, 0]); UP = np.array([0, 0, 1.0]); OUTR = np.array([-1.0, 0, 0]); OUTL = -OUTR

PARTS = {
    "hips": [mx("Hips")], "head": [mx("Head")], "shR": [mx("RightArm")], "shL": [mx("LeftArm")], "elbR": [mx("RightForeArm")],
    "handL": [mx("LeftHand"), mx("LeftHand.tip")], "handR": [mx("RightHand"), mx("RightHand.tip")],
    "footL": [mx("LeftFoot"), mx("LeftToeBase"), mx("LeftToe_End"), mx("LeftToe_End.tip")],
    "footR": [mx("RightFoot"), mx("RightToeBase"), mx("RightToe_End"), mx("RightToe_End.tip")],
}
# label for each part (picture) and the joint where the marker is drawn
PART_LABEL = {"hips": ("hips", mx("Hips")), "head": ("head", mx("Head")), "shR": ("shoulder R", mx("RightArm")), "shL": ("shoulder L", mx("LeftArm")),
              "elbR": ("elbow R", mx("RightForeArm")), "handL": ("hand L", mx("LeftHand")), "handR": ("hand R", mx("RightHand")),
              "footL": ("foot L", mx("LeftFoot")), "footR": ("foot R", mx("RightFoot"))}


def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)


def scenarios(R):
    """returns dict name -> dict(pinned, orient, targets=[(label, drag joint name, absolute target xyz)], note). Absolute targets come from the rest pose."""
    S = R.S; P = S.P0; ix = S.idx
    def p(n): return P[ix[mx(n)]]
    handR = mx("RightHand.tip")
    T1 = ("up300+fwd300", handR, p("RightHand.tip") + 0.3 * UP + 0.3 * FWD)
    T2 = ("out212+up212+fwd300", handR, p("RightHand.tip") + 0.212 * OUTR + 0.212 * UP + 0.3 * FWD)
    armL = float(np.linalg.norm(p("RightHand.tip") - p("RightArm")))
    arc_dirs = [(0.0, -0.6, 0.8), (0.5, -0.3, 0.8), (0.8, 0.0, 0.6), (0.9, 0.3, 0.3), (0.6, 0.7, 0.35), (0.1, 0.95, 0.3), (0.7, 0.2, -0.5), (0.6, -0.3, -0.4)]
    arc = []
    for k, (f, u, o) in enumerate(arc_dirs):
        arc.append(("arc%d f%.1f u%.1f o%.1f" % (k + 1, f, u, o), handR, p("RightArm") + 0.8 * armL * unit(f * FWD + u * UP + o * OUTR)))
    fl = float(np.linalg.norm(p("RightHand.tip") - p("RightForeArm")))
    el_dirs = [("fwd", (1, 0, 0.2)), ("up", (0, 1, 0.3)), ("down", (0, -1, 0.3)), ("back", (-1, 0, 0.3)), ("across", (0.4, 0, -1)), ("fwd-up", (0.7, 0.7, 0.2))]
    elb = [("elbow-%s" % n, handR, p("RightForeArm") + 0.9 * fl * unit(f * FWD + u * UP + o * OUTR)) for n, (f, u, o) in el_dirs]
    hips = mx("Hips"); chest = mx("Spine2"); lsh = mx("LeftArm")
    s5 = [("hips down60", hips, p("Hips") - 0.06 * UP), ("hips down120", hips, p("Hips") - 0.12 * UP), ("hips fwd100", hips, p("Hips") + 0.10 * FWD),
          ("hips side100 (right)", hips, p("Hips") + 0.10 * OUTR), ("chest down100", chest, p("Spine2") - 0.10 * UP), ("chest fwd120", chest, p("Spine2") + 0.12 * FWD),
          ("chest side100 (right)", chest, p("Spine2") + 0.10 * OUTR), ("twist: L shoulder back120", lsh, p("LeftArm") - 0.12 * FWD)]
    ft = mx("RightFoot")
    s7 = [("up150+fwd250", ft, p("RightFoot") + 0.15 * UP + 0.25 * FWD), ("up250+fwd400", ft, p("RightFoot") + 0.25 * UP + 0.40 * FWD)]
    return {
        "S1": dict(pinned=["hips"], orient=[mx("Hips")], targets=[T1, T2], note="pin hips; pull right hand"),
        "S2": dict(pinned=["hips", "head"], orient=[mx("Hips"), mx("Head")], targets=[T1, T2], note="pin hips and head; pull right hand"),
        "S3": dict(pinned=["shR", "shL"], orient=[], targets=arc, note="pin both shoulders; sweep right hand through 8 targets"),
        "S4": dict(pinned=["elbR"], orient=[], targets=elb, note="pin right elbow; move right hand around it"),
        "S5": dict(pinned=["handL", "handR", "footL", "footR"], orient=[mx("LeftHand"), mx("RightHand"), mx("LeftFoot"), mx("RightFoot")], targets=s5,
                   note="pin both hands and both feet; drag hips / chest / left shoulder"),
        "S6": dict(pinned=[], orient=[], targets=[T1, T2], note="nothing pinned; pull right hand"),
        "S7": dict(pinned=["footL"], orient=[mx("LeftFoot")], targets=s7, note="pin left foot; pull right foot up and forward"),
    }


def tier_name(k0): return "k0=%g" % k0


# ------------------------------------------------------------------ stiffness variants (rotation stiffness through the kit's own `stiffness` table, `stiff=True`)
VARS = {"D": None, "Bs": 3000.0, "B": 10000.0, "Bh": 100000.0, "X": "spring"}      # k0 of the centre tier; D = the kit default (stiffness table not used); X = position springs (solver copy)
TIER_FACTORS = (1.0, 0.01, 0.003, 0.001)
SPRING_S = 3.0; SPRING_FAC = (1.0, 0.1, 0.03, 0.01)


def build_variant(R, vn, orient):
    import pinslib as pl
    k0 = VARS[vn]
    if k0 is None: return pl.make_solver(R, orient=orient)
    if k0 == 'spring':
        w = np.zeros(R.S.N)
        for n, t in pl.TIER.items(): w[R.S.idx[pl.mx(n)]] = SPRING_S * SPRING_FAC[t]
        return pl.make_solver_x(R, orient=orient, spring=w)
    return pl.make_solver(R, orient=orient, k=pl.kvec(R, k0, TIER_FACTORS))


# ------------------------------------------------------------------ locks (K scenarios)
def subtree(S, x):
    return [j for j in range(S.N) if j == x or S.anc[j, x]]


def lock_scenarios(R):
    """K scenarios. Each: targets, pin_variant (pinned parts, orient), lock (frozen joint names, frozen_root, marker joint), base pins that stay in all variants."""
    S = R.S; ix = S.idx; P = S.P0
    def p(n): return P[ix[mx(n)]]
    base = scenarios(R)
    T1, T2 = base["S1"]["targets"]; arc = base["S3"]["targets"]
    handR = mx("RightHand.tip")
    def names(js): return [S.names[j] for j in js if not S.is_end[j]]
    sub_neck = names(subtree(S, ix[mx("Neck")]))
    def outside(x): 
        inside = set(subtree(S, ix[mx(x)])); return names([j for j in range(S.N) if j not in inside])
    hips = mx("Hips")
    k1 = [("hips down100", hips, p("Hips") - 0.10 * UP), ("hips down200", hips, p("Hips") - 0.20 * UP), ("hips fwd150", hips, p("Hips") + 0.15 * FWD),
          ("hips back150", hips, p("Hips") - 0.15 * FWD), ("hips right150", hips, p("Hips") + 0.15 * OUTR), ("hips left150", hips, p("Hips") + 0.15 * OUTL),
          ("hips up100", hips, p("Hips") + 0.10 * UP), ("hips down100+fwd100+right100", hips, p("Hips") - 0.10 * UP + 0.10 * FWD + 0.10 * OUTR)]
    k6 = [("hips down100", hips, p("Hips") - 0.10 * UP), ("hips down150", hips, p("Hips") - 0.15 * UP), ("hips right100", hips, p("Hips") + 0.10 * OUTR),
          ("hips down100+right100", hips, p("Hips") - 0.10 * UP + 0.10 * OUTR)]
    ch = mx("Spine2")
    k1c = [("chest fwd150", ch, p("Spine2") + 0.15 * FWD), ("chest down150", ch, p("Spine2") - 0.15 * UP), ("chest right120", ch, p("Spine2") + 0.12 * OUTR),
           ("chest back100", ch, p("Spine2") - 0.10 * FWD), ("chest left120", ch, p("Spine2") + 0.12 * OUTL), ("chest fwd100+down100", ch, p("Spine2") + 0.10 * FWD - 0.10 * UP)]
    ht = mx("HeadTop_End.tip")
    k7 = [("head top fwd150", ht, p("HeadTop_End.tip") + 0.15 * FWD), ("head top right150", ht, p("HeadTop_End.tip") + 0.15 * OUTR), ("head top down100", ht, p("HeadTop_End.tip") - 0.10 * UP),
          ("head top fwd100+down100", ht, p("HeadTop_End.tip") + 0.10 * FWD - 0.10 * UP)]
    reach3 = [arc[2], arc[4], T1]
    feet = dict(pinned=["footL", "footR"], orient=[mx("LeftFoot"), mx("RightFoot")])
    none = dict(pinned=[], orient=[])
    return {
        "K1a": dict(note="lock neck; pull hips; nothing pinned", targets=k1, pin=none, lock=dict(frozen=sub_neck, root=False, marker=mx("Neck")), base=none),
        "K1b": dict(note="lock neck; pull hips; both feet pinned", targets=k1, pin=feet, lock=dict(frozen=sub_neck, root=False, marker=mx("Neck")), base=feet),
        "K1c": dict(note="lock neck; both feet pinned; pull the chest (the spine bends, the head would tilt)", targets=k1c, pin=feet, lock=dict(frozen=sub_neck, root=False, marker=mx("Neck")), base=feet),
        "K7": dict(note="lock neck; both feet pinned; pull the top of the head (the body must bend to carry a rigid head)", targets=k7, pin=feet, lock=dict(frozen=sub_neck, root=False, marker=mx("Neck")), base=feet),
        "K2": dict(note="lock neck; pull right hand", targets=[T1, T2], pin=none, lock=dict(frozen=sub_neck, root=False, marker=mx("Neck")), base=none),
        "K3": dict(note="lock chest (spine end); pull right hand. Pin variant: pin on the chest", targets=reach3, pin=dict(pinned=["chest"], orient=[mx("Spine2")]),
                   lock=dict(frozen=outside("RightShoulder"), root=True, marker=mx("RightShoulder")), base=none),
        "K4": dict(note="lock at the right shoulder against a pin at the right shoulder; pull right hand", targets=reach3, pin=dict(pinned=["shR"], orient=[]),
                   lock=dict(frozen=outside("RightArm"), root=True, marker=mx("RightArm")), base=none),
        "K5": dict(note="lock at the hips (upper body works, legs and hips untouched) against a pin at the hips; pull right hand", targets=reach3, pin=dict(pinned=["hips"], orient=[mx("Hips")]),
                   lock=dict(frozen=outside("Spine"), root=True, marker=mx("Hips")), base=none),
        "K6": dict(note="both feet pinned and neck locked; drag hips down and sideways", targets=k6, pin=feet, lock=dict(frozen=sub_neck, root=False, marker=mx("Neck")), base=feet),
    }


PARTS["chest"] = [mx("Spine2")]
PART_LABEL["chest"] = ("chest", mx("Spine2"))


def build_k_variant(R, vn, ks):
    import pinslib as pl
    pinv = ks["pin"]; lk = ks["lock"]; S = R.S
    if vn == "pin": return pl.make_solver(R, orient=pinv["orient"]), pinv["pinned"]
    base = ks["base"]
    if vn == "Lw": return pl.make_solver(R, orient=base["orient"], hold_joints=[S.idx[n] for n in lk["frozen"]], hold_w=3000.0, hold_when_dragged=True), base["pinned"]
    if vn == "Ll": return pl.make_solver_x(R, orient=base["orient"], frozen=lk["frozen"], frozen_root=lk["root"]), base["pinned"]
    if vn == "Lk":
        k = np.ones(S.N)
        for n in lk["frozen"]: k[S.idx[n]] = 1e7
        return pl.make_solver(R, orient=base["orient"], k=k), base["pinned"]
    raise KeyError(vn)
