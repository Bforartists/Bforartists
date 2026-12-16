"""RV66 reviewer, item A (merge seams), headless, the window registered as the window does it (h60.init -> PW.register).
Checks: (1) which solve_priority module(s) exist after the start and whether the slider's setter is the module the solver uses; (2) the soft-limit state the window reports (on / off);
(3) MID-DRAG EFFECT: a knee pulled out and up past the hip limit with the other foot pinned, 50 mouse steps of 10 mm:
    A = strength 0.5 constant, C = 1.0 constant, B = 0.5 for 25 steps then the slider set to 1.0 THROUGH THE PROPERTY (update callback, as the wheel does), the same target solved again (what the wheel's
    pending re-solve does), then 25 more steps. Measured: level_solve calls (the module the solver calls), strength seen inside level_solve, head / hips / chest per step.
bforartists -b <rig> --python a_seams.py -- <plain|rigify> <out json>     env: PUPPET_CODE, PUPPET_TUNING / PUPPET_PRIORITY / PUPPET_L1_FAST as the launcher gives them"""
import sys, os, json, time
K = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/review/kit")
sys.path.insert(0, K + "/tests/p60")
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUTF = A[0], A[1]
import numpy as np, bpy
import h60
G = h60.init(KIND, os.path.dirname(OUTF)); PW = G["PW"]; C = G["C"]; R = G["R"]; S = G["S"]
P = bpy.context.window_manager.puppet_w5
RES = dict(kind=KIND, code=os.environ.get("PUPPET_CODE"), env={k: v for k, v in os.environ.items() if k.startswith("PUPPET_")})
RES["modules_after_start"] = sorted(k for k in sys.modules if "solve_priority" in k)
RES["soft_limits_on"] = bool(getattr(sys.modules.get("solve_puppet"), "PRIORITY", None))
f = PW.soft_limit_function(); RES["setter_found"] = f is not None
top = sys.modules.get("solve_priority"); RES["setter_is_solver_module"] = bool(f is not None and top is not None and f.__globals__ is top.__dict__)
RES["setter_module_name"] = (f.__globals__.get("__name__") if f is not None else None)
RES["slider_text"] = PW.soft_limit_text(P.soft_limits)
RES["strength_in_setter_module_at_start"] = (f.__globals__.get("soft_limit_strength") if f is not None else None)
if top is None and RES["soft_limits_on"]:
    import solve_priority as top   # what the solver itself does at the first limb drag (lazy import); needed here to count its calls
    RES["solver_module_strength_on_first_import"] = top.soft_limit_strength
RES["L1_FAST"] = getattr(top, "L1_FAST", None) if top is not None else None
CALLS = []
if top is not None:
    _ls0 = top.level_solve
    def _ls(*a, **k): CALLS.append(round(top.soft_limit_strength, 3)); return _ls0(*a, **k)
    top.level_solve = _ls
if KIND == "plain": KNEE, FOOT_R, WATCH = "mixamorig:LeftLeg", "mixamorig:RightFoot", ["mixamorig:Head", "mixamorig:Hips", "mixamorig:Spine2", "mixamorig:LeftLeg"]
else: KNEE, FOOT_R, WATCH = "shin_L", "foot_R", ["head", "hips", "spine3", "shin_L"]
init = C.snap_all()


def reset():
    C.restore_all(init); C.mem = None; C.pins = {}; C.dirty = True; R.clear_animation(); R.rebind()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()


def world(): R.rebind(); return R.to_world(R.joint_world()[0])


def run(s0, s1=None, switch_at=25, n=50):
    reset(); P.soft_limits = s0; C.toggle(FOOT_R, "PIN_LOC"); j = S.idx[KNEE]
    d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]).copy(); dirv = R.lat + 0.6 * R.up; dirv = dirv / np.linalg.norm(dirv)
    n0 = len(CALLS); rows = []; foot0 = world()[S.idx[FOOT_R]].copy(); info = {}
    for k in range(1, n + 1):
        tgt = p0 + dirv * 0.010 * k
        if s1 is not None and k == switch_at + 1:
            before = world().copy(); P.soft_limits = s1   # the property, as the wheel sets it (update callback -> soft_limit_apply)
            info["strength_in_solver_after_set"] = round(top.soft_limit_strength, 3) if top is not None else None
            if hasattr(PW, "WHEEL_SOFT_MIN"): d.sess._complete = False; d.sess._tight = False   # what the PATCHED window's wheel handler does (RV66 finding C1)
            d.move(p0 + dirv * 0.010 * (k - 1))       # the wheel's re-solve: the same target again
            after = world().copy(); info["same_target_resolve_moved_mm"] = round(float(np.linalg.norm(after - before, axis=1).max() * 1e3), 2)
            for _ in range(20):
                if not d.pending: break
                d.settle()
            info["after_settle_moved_mm"] = round(float(np.linalg.norm(world() - before, axis=1).max() * 1e3), 2)
        d.move(tgt)
        for _ in range(40):
            if not d.pending: break
            d.settle()
        Pw = world(); rows.append({w: (Pw[S.idx[w]] * 1e3).round(2).tolist() for w in WATCH}); rows[-1]["foot_slip_mm"] = round(float(np.linalg.norm(Pw[S.idx[FOOT_R]] - foot0) * 1e3), 3)
        rows[-1]["knee_miss_mm"] = round(float(np.linalg.norm(Pw[j] - tgt) * 1e3), 1)
    d.cancel(); C.end_drag()
    return dict(s0=s0, s1=s1, level_calls=len(CALLS) - n0, strengths_seen=sorted(set(CALLS[n0:])), rows=rows, **info)


out = {}
out["A_0.5"] = run(0.5); out["C_1.0"] = run(1.0); out["B_0.5_to_1.0"] = run(0.5, 1.0); out["D_0.0"] = run(0.0)
def dif(a, b, w, k0=0): return round(max(float(np.linalg.norm(np.array(x[w]) - np.array(y[w]))) for x, y in list(zip(a["rows"], b["rows"]))[k0:]), 2)
H = WATCH[0]; HIP = WATCH[1]
RES["runs"] = out
RES["summary"] = dict(
    level_calls={k: v["level_calls"] for k, v in out.items()}, strengths_seen={k: v["strengths_seen"] for k, v in out.items()},
    head_A_vs_C_max_mm=dif(out["A_0.5"], out["C_1.0"], H), hips_A_vs_C_max_mm=dif(out["A_0.5"], out["C_1.0"], HIP),
    head_B_vs_A_before_switch_mm=round(max(float(np.linalg.norm(np.array(x[H]) - np.array(y[H]))) for x, y in list(zip(out["B_0.5_to_1.0"]["rows"], out["A_0.5"]["rows"]))[:25]), 4),
    head_B_vs_A_after_switch_max_mm=dif(out["B_0.5_to_1.0"], out["A_0.5"], H, 25), head_B_vs_C_at_end_mm=round(float(np.linalg.norm(np.array(out["B_0.5_to_1.0"]["rows"][-1][H]) - np.array(out["C_1.0"]["rows"][-1][H]))), 2),
    head_B_vs_A_at_end_mm=round(float(np.linalg.norm(np.array(out["B_0.5_to_1.0"]["rows"][-1][H]) - np.array(out["A_0.5"]["rows"][-1][H]))), 2),
    switch=dict((k, out["B_0.5_to_1.0"].get(k)) for k in ("strength_in_solver_after_set", "same_target_resolve_moved_mm", "after_settle_moved_mm")),
    foot_slip_max_mm={k: max(r["foot_slip_mm"] for r in v["rows"]) for k, v in out.items()}, knee_miss_end_mm={k: v["rows"][-1]["knee_miss_mm"] for k, v in out.items()},
    head_step_max_mm={k: round(max(float(np.linalg.norm(np.array(b[H]) - np.array(a[H]))) for a, b in zip(v["rows"][:-1], v["rows"][1:])), 2) for k, v in out.items()})
RES["modules_at_end"] = sorted(k for k in sys.modules if "solve_priority" in k)
json.dump(RES, open(OUTF, "w"), indent=1, default=str)
print("RV66A", json.dumps({k: RES[k] for k in ("modules_after_start", "soft_limits_on", "setter_found", "setter_is_solver_module", "setter_module_name", "slider_text", "L1_FAST", "modules_at_end")}))
print("RV66A", json.dumps(RES["summary"]))
