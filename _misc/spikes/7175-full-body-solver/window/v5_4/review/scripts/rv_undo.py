"""review test A: random sequences of drags, pins on/off, locks on/off, clear, Reset, tool switches and hand edits, with undo and redo in random order.
After every undo / redo: pose (every pose channel) and pins must be exactly the state of that undo step. After every drag: did a pinned joint move (pin stale or offset)?
bforartists -b --factory-startup <copy.blend> --python rv_undo.py -- <code dir> <plain|rigify> <out dir> <n sequences> <ops per sequence> [seed0]"""
import sys, os, json, math, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import rv_common as RC

A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT = A[0], A[1], A[2]; NSEQ = int(A[3]); NOPS = int(A[4]); SEED0 = int(A[5]) if len(A) > 5 else 0
sys.path.insert(0, CODE)
import puppet_window as PW
# register like the launcher (classes, handlers, the 0.2 s watcher), so the undo_post handler of the tool is the one that runs
os.makedirs(OUT, exist_ok=True)
G = RC.init(CODE, KIND, OUT)
C, R, S, J = G["C"], G["R"], G["S"], G["J"]
info = PW.register(G["MAP"], os.environ.get("TEMP", OUT), mode="keep", solver="PUPPET")
R = C.R; S = R.S; G["R"] = R; G["S"] = S
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
C.init_snap = C.snap_all(); C.save_pins()
HANDLER_CALLS = [0]
def _count(*a): HANDLER_CALLS[0] += 1
bpy.app.handlers.undo_post.append(_count); bpy.app.handlers.redo_post.append(_count)
TOOL = [True]
PW.puppet_tool_now = lambda: TOOL[0]                 # the active tool, simulated (no window): tool_sync reads this
PUSHES = []
def push(msg): bpy.ops.ed.undo_push(message=msg); PUSHES.append(msg)
PW._push_later = lambda msg: push(msg)               # the window pushes 0.05 s later from a timer; here at once (same order: after tool_sync)

DRAG_J = [k for k in ("hips", "head", "hand_L", "hand_R", "foot_L", "foot_R", "chest", "elbow_R", "knee_L") if k in J]
PIN_J = [k for k in ("hips", "head", "hand_L", "hand_R", "foot_L", "foot_R", "chest", "neck", "elbow_R") if k in J]
if KIND == "plain":
    HAND = [("mixamorig:Hips", "loc"), ("mixamorig:LeftArm", "rot"), ("mixamorig:RightUpLeg", "rot"), ("mixamorig:Spine1", "rot"), ("mixamorig:LeftFoot", "rot")]
else:
    HAND = [("torso", "loc"), ("upper_arm_fk.L", "rot"), ("thigh_fk.R", "rot"), ("chest", "rot"), ("foot_fk.L", "rot"), ("hips", "rot")]
HAND = [h for h in HAND if h[0] in R.pb]


def nkeys():
    ob = R.ob; ad = ob.animation_data
    if not ad or not ad.action: return 0
    try: return sum(len(fc.keyframe_points) for fc in ad.action.fcurves)
    except Exception:
        n = 0
        for lay in getattr(ad.action, "layers", []):
            for strip in lay.strips:
                for cb in strip.channelbags: n += sum(len(fc.keyframe_points) for fc in cb.fcurves)
        return n


def snap(): return dict(ch=channels(), pins=RC.pins_snapshot(), keys=nkeys(), prop=R.ob.get(PW.PINS_KEY))
channels = RC.channels


def tool_leave(): TOOL[0] = False; PW.tool_sync()
def tool_enter(): TOOL[0] = True; PW.tool_sync()


def hand_edit(rng):
    c, kind = rng.choice(HAND); p = R.pb[c]
    if kind == "loc":
        p.location = tuple(np.array(p.location) + np.array([rng.uniform(-0.08, 0.08), rng.uniform(-0.05, 0.05), rng.uniform(-0.08, 0.02)]))
    else:
        from mathutils import Euler
        e = Euler((rng.uniform(-0.4, 0.4), rng.uniform(-0.3, 0.3), rng.uniform(-0.4, 0.4)))
        if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = p.rotation_quaternion @ e.to_quaternion()
        elif p.rotation_mode == 'AXIS_ANGLE': pass
        else: p.rotation_euler = tuple(np.array(p.rotation_euler) + np.array(e))
    R.vl.update(); return c


def run_seq(seed):
    rng = random.Random(seed); autokey = (seed % 3 == 0)
    # start state
    C.restore_all(C.init_snap); C.mem = None; C.pins = {}; C.dirty = True; R.clear_animation(); R.rebind(); C.save_pins(); tool_enter(); push("seq start")
    stack = [snap()]; idx = 0; log = []; bad = []; drags = []
    for k in range(NOPS):
        r = rng.random()
        can_undo = idx > 0; can_redo = idx < len(stack) - 1
        if r < 0.20 and can_undo: op = "undo"
        elif r < 0.27 and can_redo: op = "redo"
        elif r < 0.50: op = "drag"
        elif r < 0.68: op = "pin"
        elif r < 0.72: op = "clear_joint"
        elif r < 0.74: op = "clear_all"
        elif r < 0.77: op = "reset"
        elif r < 0.87: op = "hand"
        elif r < 0.93: op = "tool"
        else: op = "cancel"
        rec = dict(k=k, op=op)
        if op in ("undo", "redo"):
            n0 = HANDLER_CALLS[0]
            (bpy.ops.ed.undo if op == "undo" else bpy.ops.ed.redo)()
            idx += -1 if op == "undo" else 1
            rec["handler_ran"] = HANDLER_CALLS[0] > n0
            s = snap(); e = stack[idx]
            rec["pose_abs"] = float(np.abs(s["ch"] - e["ch"]).max()) if s["ch"].shape == e["ch"].shape else None
            rec["pins"] = RC.pins_diff(s["pins"], e["pins"]); rec["keys"] = (s["keys"], e["keys"])
            if rec["pose_abs"] is None or rec["pose_abs"] > 1e-5 or rec["pins"]["mm"] is None or rec["pins"]["mm"] > 1e-6 or s["keys"] != e["keys"]: bad.append(rec)
        else:
            if op == "drag":
                jn = rng.choice(DRAG_J); dirs = rng.sample(["up", "down", "fwd", "back", "left", "right"], 2)
                tot = RC.vec(dirs[0], rng.uniform(0.03, 0.2)) + RC.vec(dirs[1], rng.uniform(0.0, 0.12))
                P0 = RC.rigP(); pinned = [q for q, st in C.pins.items() if st["loc"] is not None and q != J[jn]]
                pin_vs_rig = {q: float(np.linalg.norm(R.to_world(C.pins[q]["loc"]) - R.to_world(P0[S.idx[q]])) * 1e3) for q in pinned}
                out = RC.drag(J[jn], tot, n=12, autokey=autokey)
                mv = {q: float(np.linalg.norm(out["P_after"][S.idx[q]] - out["P_before"][S.idx[q]]) * 1e3) for q in pinned}
                rec.update(joint=jn, from_mem=out["from_mem"], fk_vs_rig_at_press_mm=out["fk_vs_rig_at_press_mm"], pin_vs_rig_at_press_mm=max(pin_vs_rig.values()) if pin_vs_rig else 0.0,
                           pinned_moved_mm=max(mv.values()) if mv else 0.0, n_pinned=len(pinned), viol_deg=max(out["viol_deg"]), unfollowed=(out["result"] or {}).get("unfollowed"))
                drags.append(rec); push("drag")
            elif op == "pin":
                jn = rng.choice(PIN_J); what = rng.choice(["PIN_LOC", "PIN_LOC", "PIN_ROT", "LOCK_STOP", "LOCK_ROT", "LOCK_JOINT"]); rec["txt"] = C.toggle(J[jn], what); push("toggle")
            elif op == "clear_joint":
                jn = rng.choice(list(C.pins) or [J["hips"]]); rec["txt"] = C.toggle(jn, "CLEAR_JOINT"); push("clear joint")
            elif op == "clear_all": rec["txt"] = C.toggle(None, "CLEAR_ALL"); push("clear all")
            elif op == "reset": C.reset_pose(); push("reset")
            elif op == "hand":
                tool_leave(); rec["control"] = hand_edit(rng); push("hand edit"); stack = stack[:idx + 1]; stack.append(snap()); idx += 1   # the Move tool's own undo step
                n0 = len(PUSHES); tool_enter(); rec["pins_followed_push"] = len(PUSHES) > n0
                if rec["pins_followed_push"]: stack.append(snap()); idx += 1                                                         # "Puppet pins follow the posed rig"
            elif op == "tool": tool_leave(); tool_enter()
            elif op == "cancel":
                jn = rng.choice(DRAG_J); RC.drag(J[jn], RC.vec("up", 0.1), n=6, cancel=True)
            if op in ("drag", "pin", "clear_joint", "clear_all", "reset"):
                stack = stack[:idx + 1]; stack.append(snap()); idx += 1
        log.append(rec)
    return dict(seed=seed, autokey=autokey, n_ops=len(log), n_undo=sum(1 for r in log if r["op"] in ("undo", "redo")), bad=bad, drags=drags, log=log)


res = []; t0 = time.perf_counter()
for s in range(SEED0, SEED0 + NSEQ):
    try: res.append(run_seq(s))
    except Exception as e:
        import traceback; res.append(dict(seed=s, error=traceback.format_exc()))
    print("seq", s, "done", round(time.perf_counter() - t0, 1), "s", flush=True)
allb = [b for r in res for b in r.get("bad", [])]; alld = [d for r in res for d in r.get("drags", [])]
summ = dict(kind=KIND, code=CODE, sequences=len(res), errors=[r["seed"] for r in res if "error" in r], undo_redo_checks=sum(r.get("n_undo", 0) for r in res), mismatches=len(allb),
            handler_ran_every_time=all(r.get("handler_ran", True) for x in res for r in x.get("log", []) if r["op"] in ("undo", "redo")),
            worst_pose_abs=max([b.get("pose_abs") or 0 for x in res for b in x.get("log", []) if b["op"] in ("undo", "redo")] or [0]),
            worst_pins_mm=max([(b["pins"]["mm"] or 0) for x in res for b in x.get("log", []) if b["op"] in ("undo", "redo")] or [0]),
            drags=len(alld), drags_with_pins=sum(1 for d in alld if d["n_pinned"]), worst_pinned_moved_mm=max([d["pinned_moved_mm"] for d in alld] or [0]),
            pinned_moved_over_2mm=sum(1 for d in alld if d["pinned_moved_mm"] > 2), worst_pin_vs_rig_at_press_mm=max([d["pin_vs_rig_at_press_mm"] for d in alld] or [0]),
            worst_fk_vs_rig_at_press_mm=max([d["fk_vs_rig_at_press_mm"] for d in alld] or [0]), worst_viol_deg=max([d["viol_deg"] for d in alld] or [0]), seconds=round(time.perf_counter() - t0, 1), register_info=info)
RC.dumpj("undo_random_%s.json" % KIND, dict(summary=summ, runs=res))
print(json.dumps(summ, indent=1, default=str))
bpy.ops.wm.quit_blender()
