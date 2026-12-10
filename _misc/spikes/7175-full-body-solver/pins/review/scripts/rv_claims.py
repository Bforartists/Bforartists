"""Claims 1, 2, 3 on my own targets (solver level, plain Python). Writes out/claims_<form>.json"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rv_core as C
from rv_core import mx, UP, FWD, RIGHT, LEFT

form = sys.argv[1] if len(sys.argv) > 1 else "lim"
B = C.Body(form); S = B.S; ix = B.ix; p = lambda n: B.P(mx(n))
OUT = {}


def run(name_or_solver, dname, tgt, parts, orient):
    sol = C.make(B, name_or_solver, orient=orient) if isinstance(name_or_solver, str) else name_or_solver
    p0 = C.rest(B); p1, info = C.drag(B, sol, p0, dname, tgt, parts)
    r = C.measure(B, p0, p1, info); r["_P1"] = p1.P; return r


# ---- claim 1: pins on any joint (knee, wrist, neck, chest, ankle position only, toes), several at once, own targets, kit default
c1 = []
cases = [
    ("knee R pinned; R foot fwd200+up100", ["kneeR"], [], "RightFoot", p("RightFoot") + 0.2 * FWD + 0.1 * UP),
    ("knee L + knee R pinned; hips down100", ["kneeL", "kneeR"], [], "Hips", p("Hips") - 0.1 * UP),
    ("wrist R pinned; R elbow up150", ["wristR"], [], "RightForeArm", p("RightForeArm") + 0.15 * UP),
    ("neck pinned; R hand fwd400", ["neck"], [], "RightHand.tip", p("RightHand.tip") + 0.4 * FWD),
    ("chest pinned (+rot); L hand down300+fwd200", ["chest"], ["Spine2"], "LeftHand.tip", p("LeftHand.tip") - 0.3 * UP + 0.2 * FWD),
    ("ankles pinned (loc only); hips down150+back80", ["ankleL", "ankleR"], [], "Hips", p("Hips") - 0.15 * UP - 0.08 * FWD),
    ("hips+head+both hands+L foot pinned (5 parts); R foot fwd250", ["hips", "head", "handL", "handR", "footL"], ["Hips", "Head", "LeftHand", "RightHand", "LeftFoot"], "RightFoot", p("RightFoot") + 0.25 * FWD),
    ("both elbows + both knees pinned; chest fwd100", ["elbL", "elbR", "kneeL", "kneeR"], [], "Spine2", p("Spine2") + 0.1 * FWD),
    ("feet + L hand pinned; R hand reach 1 m away (out of reach)", ["footL", "footR", "handL"], ["LeftFoot", "RightFoot", "LeftHand"], "RightHand.tip", p("RightHand.tip") + 0.6 * FWD + 0.8 * RIGHT),
]
for lab, parts, ori, dn, tgt in cases:
    for name in ("D", "F3", "IP3"):
        r = run(name, dn, tgt, parts, ori)
        c1.append(dict(case=lab, approach=name, miss=r["miss_mm"], pin_max=r["pin_max_mm"], pin_end=r["pin_end_mm"], head=r["move"]["head"]))
        print("C1 %-60s %-4s miss %6.1f pin_max %6.2f pin_end %6.2f" % (lab, name, r["miss_mm"], r["pin_max_mm"], r["pin_end_mm"]), flush=True)
OUT["claim1"] = c1

# ---- claim 2: kit default trailing, hips pinned, own hand pulls
c2 = []
tip = p("RightHand.tip")
for lab, tgt in [("up200+fwd200", tip + 0.2 * UP + 0.2 * FWD), ("fwd300+in150", tip + 0.3 * FWD + 0.15 * LEFT), ("up400", tip + 0.4 * UP), ("down300+fwd150", tip - 0.3 * UP + 0.15 * FWD),
                 ("in400 (toward the body)", tip + 0.4 * LEFT + 0.1 * FWD), ("up300+fwd300 (tester T1)", tip + 0.3 * UP + 0.3 * FWD)]:
    r = run("D", "RightHand.tip", tgt, ["hips"], ["Hips"])
    reach = float(np.linalg.norm(tgt - p("RightArm"))) * 1e3
    c2.append(dict(target=lab, miss=r["miss_mm"], head=r["move"]["head"], chest=r["move"]["chest"], handL=r["move"]["handL"], target_from_shoulder_mm=reach,
                   arm_len_mm=float(np.linalg.norm(tip - p("RightArm")) * 1e3), at_limit=r["at_limit"]))
    print("C2 %-26s miss %5.1f head %5.0f chest %5.0f handL %5.0f  dist from shoulder %4.0f (arm %4.0f)  limit %s" % (lab, r["miss_mm"], r["move"]["head"], r["move"]["chest"], r["move"]["handL"], reach, c2[-1]["arm_len_mm"], r["at_limit"]), flush=True)
OUT["claim2"] = c2

# ---- claim 3: stiffness table in the default form; product mu*k; the step damping
c3 = []
T = tip + 0.3 * UP + 0.3 * FWD; T_own = tip + 0.2 * UP + 0.2 * FWD
def kit(**kw):
    a = C._base(B, ["Hips"]); a.update(kw); return C.KIT.PuppetSolver(S, preset="press_e", **a)
k_tab = np.ones(S.N)
for n, t in C.TIER.items(): k_tab[ix[mx(n)]] = [3000.0, 30.0, 9.0, 3.0][t]
rows = [("D", kit()),
        ("table 3000.. stiff off", kit(stiffness=k_tab)),
        ("table x100 stiff off", kit(stiffness=k_tab * 100)),
        ("table stiff ON (mu .003)", kit(stiffness=k_tab, stiff=True)),
        ("table/10 stiff ON, mu x10", kit(stiffness=k_tab / 10.0, stiff=True, mu=0.03)),
        ("stiff ON, stiff_scale 0.1", kit(stiffness=k_tab, stiff=True, stiff_scale=0.1)),
        ("mu = 0 (no prior at all)", kit(mu=0.0)),
        ("mu = 0, lam_min 1e-4", kit(mu=0.0, lam_min=1e-4)),
        ("lam_min 1e-4", kit(lam_min=1e-4)),
        ("lam_min 1 (heavier step damping)", kit(lam_min=1.0)),
        ("start=press (path independent)", kit(start="press")),
        ("max_iter 100", kit(max_iter=100)),
        ("root_w 0", kit(root_w=0.0)),
        ("hold_dragged off", kit(hold_dragged=False)),
        ("IP3 = table from subtree inertia, stiff ON, root_w 3", C.make(B, "IP3", orient=["Hips"]))]
base = None
for lab, sol in rows:
    for tl, tg in (("T1", T), ("own up200+fwd200", T_own)):
        r = run(sol, "RightHand.tip", tg, ["hips"], ["Hips"])
        if lab == "D": base = base or {}; base[tl] = r["_P1"]
        same = float(np.abs(r["_P1"] - base[tl]).max() * 1e3)
        c3.append(dict(setting=lab, target=tl, miss=r["miss_mm"], head=r["move"]["head"], chest=r["move"]["chest"], handL=r["move"]["handL"], max_diff_from_D_mm=same))
        print("C3 %-50s %-16s miss %6.1f head %5.0f chest %5.0f handL %5.0f  diff from D %.6f mm" % (lab, tl, r["miss_mm"], r["move"]["head"], r["move"]["chest"], r["move"]["handL"], same), flush=True)
OUT["claim3"] = c3
for d in OUT.values():
    for r in d: r.pop("_P1", None)
C.dump(C.RW + "out/claims_%s.json" % form, OUT)
