import sys; sys.dont_write_bytecode = True
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/review/scripts"))
import numpy as np, rv_core as C
B = C.Body("lim"); S = B.S
print("N", S.N, "height", B.height, "scale_kit", B.scale_kit)
print("mass", {S.names[i].replace(C.MX, ""): round(float(B.mass[i]), 3) for i in range(S.N)})
print("inertia", {S.names[i].replace(C.MX, ""): round(float(B.inertia[i]), 4) for i in range(S.N)})
tip = B.P(C.mx("RightHand.tip"))
T1 = tip + 0.3 * C.UP + 0.3 * C.FWD
for name in ("D", "Bs", "B", "Bh", "X", "IP3", "F3", "WD30", "H", "HI"):
    sol = C.make(B, name, orient=["Hips"])
    p0 = C.rest(B); p1, info = C.drag(B, sol, p0, "RightHand.tip", T1, ["hips"])
    r = C.measure(B, p0, p1, info); mv = r["move"]
    print("%-5s miss %6.1f pin %.2f head %5.0f chest %5.0f handL %5.0f feet %4.0f/%4.0f  ms %.1f  stages %s" % (name, r["miss_mm"], r["pin_max_mm"], mv["head"], mv["chest"], mv["handL"], mv["footL"], mv["footR"], r["ms"],
          np.bincount(getattr(sol, "stage_used", [0]), minlength=5)[1:] if hasattr(sol, "stage_used") else ""))
# drag clamp of the tester (0.10 * 1.32)
sol = C.KIT.PuppetSolver(S, preset="press_e", **C._base(B, ["Hips"], drag_clamp=0.10 * 1.3207413053512573))
p0 = C.rest(B); p1, info = C.drag(B, sol, p0, "RightHand.tip", T1, ["hips"]); r = C.measure(B, p0, p1, info)
print("D clamp1.32 miss %.1f head %.0f chest %.0f handL %.0f" % (r["miss_mm"], r["move"]["head"], r["move"]["chest"], r["move"]["handL"]))
