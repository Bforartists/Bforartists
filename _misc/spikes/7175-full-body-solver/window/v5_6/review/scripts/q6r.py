"""v5.6 review (copy of the v5.5 review q6_random.py, extended): every undo / redo landing records the state it lands on (made by the tool or by a hand edit), whether the check re-planted and how far it moved the pins; new ops: a drag with a pin switched in the middle (finish) and the same cancelled (env MIDCANCEL=1); first-frame move of every pinned joint.
Q6: random sessions with undo / redo (the v5.4 review's rv_undo.py op mix: drags, pins / locks on and off, clear, Reset, tool switches, hand edits, cancels, a third of the sessions in Auto key),
plus Q2's open question: for every pinned joint of every drag, WHY it moved (instrumented: was its pin away at press and ramped, how far was it pulled, what moved it otherwise).
After every undo / redo: every pose channel, the pins and the key count must equal the state of that undo step.
bforartists -b <copy> --python q6_random.py -- <code dir> <plain|rigify> <out dir> <tag> <n sequences> <ops per sequence> [seed0]"""
import sys, os, json, math, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
from mathutils import Euler
import r5
A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]; NSEQ = int(A[4]); NOPS = int(A[5]); SEED0 = int(A[6]) if len(A) > 6 else 0
G = r5.init(CODE, KIND, OUT, register=True); C, R, S, J, CT, PW = G["C"], G["R"], G["S"], G["J"], G["CT"], G["PW"]
HC = [0]
def _count(*a): HC[0] += 1
bpy.app.handlers.undo_post.append(_count); bpy.app.handlers.redo_post.append(_count)
TOOL = [True]; PW.puppet_tool_now = lambda: TOOL[0]
PUSHES = []
def push(msg): bpy.ops.ed.undo_push(message=msg); PUSHES.append(msg)
PW._push_later = lambda msg: push(msg)
DRAG_J = [k for k in ("hips", "head", "hand_L", "hand_R", "foot_L", "foot_R", "chest", "elbow_R", "knee_L") if k in J]
PIN_J = [k for k in ("hips", "head", "hand_L", "hand_R", "foot_L", "foot_R", "chest", "neck", "elbow_R") if k in J]
if KIND == "plain": HAND = [("mixamorig:Hips", "loc"), ("mixamorig:LeftArm", "rot"), ("mixamorig:RightUpLeg", "rot"), ("mixamorig:Spine1", "rot"), ("mixamorig:LeftFoot", "rot")]
else: HAND = [("torso", "loc"), ("upper_arm_fk.L", "rot"), ("thigh_fk.R", "rot"), ("chest", "rot"), ("foot_fk.L", "rot"), ("hips", "rot")]
HAND = [h for h in HAND if h[0] in R.pb]


def nkeys():
    ad = R.ob.animation_data
    if not ad or not ad.action: return 0
    try: return sum(len(fc.keyframe_points) for fc in ad.action.fcurves)
    except Exception:
        n = 0
        for lay in getattr(ad.action, "layers", []):
            for strip in lay.strips:
                for cb in strip.channelbags: n += sum(len(fc.keyframe_points) for fc in cb.fcurves)
        return n


def snap(): return dict(ch=r5.channels(), pins=r5.pins_snapshot(), keys=nkeys())
def tool_leave(): TOOL[0] = False; PW.tool_sync()
def tool_enter(): TOOL[0] = True; PW.tool_sync()


def hand_edit(rng):
    c, kind = rng.choice(HAND); p = R.pb[c]
    if kind == "loc": p.location = tuple(np.array(p.location) + np.array([rng.uniform(-0.08, 0.08), rng.uniform(-0.05, 0.05), rng.uniform(-0.08, 0.02)]))
    else:
        e = Euler((rng.uniform(-0.4, 0.4), rng.uniform(-0.3, 0.3), rng.uniform(-0.4, 0.4)))
        if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = p.rotation_quaternion @ e.to_quaternion()
        elif p.rotation_mode != 'AXIS_ANGLE': p.rotation_euler = tuple(np.array(p.rotation_euler) + np.array(e))
    R.vl.update(); return c


def instrumented_drag(jn, tot, autokey, mid=None):
    """one drag (12 moves, window pattern of r5.drag), with per pinned joint: away / ramped at press, distance to its pin before and after, how far it moved"""
    j = S.idx[J[jn]]; P0 = r5.rigP_world()
    pinned = {q: st for q, st in C.pins.items() if st["loc"] is not None and q != J[jn]}
    before = {q: float(np.linalg.norm(R.to_world(st["loc"]) - P0[S.idx[q]]) * 1e3) for q, st in pinned.items()}
    msg0 = C.msg
    o = r5.drag(J[jn], tot, n=12, autokey=autokey, mid=mid)
    d = o["d"]; ramped = {S.names[jj]: kind for (kind, jj) in getattr(d, "ramp", {})}
    P1 = o["P_after"]; rows = []
    for q, st in C.pins.items():
        if q not in pinned or st["loc"] is None: continue
        qi = S.idx[q]; place = R.to_world(st["loc"])
        mv = float(np.linalg.norm(P1[qi] - P0[qi]) * 1e3); after = float(np.linalg.norm(P1[qi] - place) * 1e3)
        rows.append(dict(joint=q, first_frame_mm=round(float(o["steps"][0][qi]), 3), moved_mm=round(mv, 2), gap_before_mm=round(before[q], 2), gap_after_mm=round(after, 2), ramped=q in ramped, max_frame_mm=round(float(o["steps"][:, qi].max()), 2),
                         cause=("pulled back (pin away at press, ramp)" if q in ramped and after < before[q] - 0.5 else ("pin away, ramped, but not closer" if q in ramped else ("held (moved <= 2 mm)" if mv <= 2.0 else "SLIP: not away at press, moved")))))
    return o, rows, msg0


def run_seq(seed):
    rng = random.Random(seed); autokey = (seed % 3 == 0)
    C.restore_all(C.init_snap); C.mem = None; C.pins = {}; C.dirty = True; R.clear_animation(); R.rebind(); C.save_pins(); tool_enter(); push("seq start")
    stack = [snap()]; labels = ["seq start"]; idx = 0; log = []; bad = []; drags = []
    for k in range(NOPS):
        r = rng.random(); can_undo = idx > 0; can_redo = idx < len(stack) - 1
        if r < 0.20 and can_undo: op = "undo"
        elif r < 0.27 and can_redo: op = "redo"
        elif r < 0.44: op = "drag"
        elif r < 0.50: op = "midpin_cancel" if (os.environ.get("MIDCANCEL") and rng.random() < 0.5) else "midpin"
        elif r < 0.68: op = "pin"
        elif r < 0.72: op = "clear_joint"
        elif r < 0.74: op = "clear_all"
        elif r < 0.77: op = "reset"
        elif r < 0.87: op = "hand"
        elif r < 0.93: op = "tool"
        else: op = "cancel"
        rec = dict(k=k, op=op)
        if op in ("undo", "redo"):
            n0 = HC[0]; (bpy.ops.ed.undo if op == "undo" else bpy.ops.ed.redo)(); idx += -1 if op == "undo" else 1
            rec["handler_ran"] = HC[0] > n0; s = snap(); e = stack[idx]
            rec["pose_abs"] = float(np.abs(s["ch"] - e["ch"]).max()) if s["ch"].shape == e["ch"].shape else None
            rec["pins"] = r5.pins_diff(s["pins"], e["pins"]); rec["keys"] = (s["keys"], e["keys"])
            if rec["pose_abs"] is None or rec["pose_abs"] > 1e-5 or rec["pins"]["mm"] is None or rec["pins"]["mm"] > 1e-6 or s["keys"] != e["keys"]: bad.append(rec)
            rec["landed_on"] = labels[idx]; pb_ = r5.pins_snapshot()
            PW.tool_sync()                     # the 0.2 s timer: the pin check after undo / redo
            rec["check_after"] = getattr(C, "last_check", None) if C.check_due is False else None
            pd_ = r5.pins_diff(pb_, r5.pins_snapshot()); rec["pins_moved_by_check_mm"] = pd_["mm"]
        else:
            if op == "drag":
                jn = rng.choice(DRAG_J); dirs = rng.sample(["up", "down", "fwd", "back", "left", "right"], 2)
                tot = r5.vec(dirs[0], rng.uniform(0.03, 0.2)) + r5.vec(dirs[1], rng.uniform(0.0, 0.12))
                o, rows, msg0 = instrumented_drag(jn, tot, autokey)
                rec.update(joint=jn, pinned=rows, worst_pinned_moved_mm=max([x["moved_mm"] for x in rows], default=0.0), slips=[x for x in rows if x["cause"].startswith("SLIP")],
                           unfollowed_moves=o["unfollowed_moves"], press_msg=C.msg, prev_ops=[l_["op"] + ("(%s)" % l_.get("control", l_.get("joint", "")) if l_["op"] in ("hand", "drag") else "") for l_ in log[-4:]])
                drags.append(rec); push("drag")
            elif op in ("midpin", "midpin_cancel"):
                jn = rng.choice(DRAG_J); pj = rng.choice([k for k in PIN_J if k != jn]); what = rng.choice(["PIN_LOC", "PIN_LOC", "PIN_ROT"])
                tot = r5.vec(rng.choice(["up", "fwd", "left"]), rng.uniform(0.05, 0.15))
                if op == "midpin":
                    o, rows, msg0 = instrumented_drag(jn, tot, autokey, mid=(5, lambda d, pj=pj, what=what: d.apply(J[pj], what)))
                    rec.update(joint=jn, pinned_mid=pj, what=what, pinned=rows); drags.append(dict(rec, worst_pinned_moved_mm=max([x["moved_mm"] for x in rows], default=0.0), slips=[], unfollowed_moves=0, prev_ops=[])); push("drag")
                else:
                    r5.drag(J[jn], tot, n=8, cancel=True, mid=(4, lambda d, pj=pj, what=what: d.apply(J[pj], what))); rec.update(joint=jn, pinned_mid=pj, what=what)
                    stack = stack[:idx + 1]; stack.append(snap()); labels = labels[:idx + 1]; labels.append("midpin_cancel (no undo step of its own)"); idx += 1; push("after cancel")
            elif op == "pin":
                jn = rng.choice(PIN_J); what = rng.choice(["PIN_LOC", "PIN_LOC", "PIN_ROT", "LOCK_STOP", "LOCK_ROT", "LOCK_JOINT"]); rec["txt"] = C.toggle(J[jn], what); push("toggle")
            elif op == "clear_joint": jn = rng.choice(list(C.pins) or [J["hips"]]); rec["txt"] = C.toggle(jn, "CLEAR_JOINT"); push("clear joint")
            elif op == "clear_all": rec["txt"] = C.toggle(None, "CLEAR_ALL"); push("clear all")
            elif op == "reset": C.reset_pose(); push("reset")
            elif op == "hand":
                tool_leave(); rec["control"] = hand_edit(rng); push("hand edit"); stack = stack[:idx + 1]; stack.append(snap()); labels = labels[:idx + 1]; labels.append("hand"); idx += 1
                n0 = len(PUSHES); tool_enter(); rec["extra_push"] = len(PUSHES) > n0; rec["check"] = getattr(C, "last_check", None)
                if rec["extra_push"]: stack.append(snap()); labels.append("hand+push"); idx += 1
            elif op == "tool": tool_leave(); tool_enter()
            elif op == "cancel": jn = rng.choice(DRAG_J); r5.drag(J[jn], r5.vec("up", 0.1), n=6, cancel=True)
            if op in ("drag", "pin", "clear_joint", "clear_all", "reset", "midpin"): stack = stack[:idx + 1]; stack.append(snap()); labels = labels[:idx + 1]; labels.append(op); idx += 1
        log.append(rec)
    return dict(seed=seed, autokey=autokey, n_ops=len(log), n_undo=sum(1 for r in log if r["op"] in ("undo", "redo")), bad=bad, drags=drags, log=log)


res = []; t0 = time.perf_counter()
for s in range(SEED0, SEED0 + NSEQ):
    try: res.append(run_seq(s))
    except Exception:
        import traceback; res.append(dict(seed=s, error=traceback.format_exc())); print(traceback.format_exc(), flush=True)
    print("seq", s, "done", round(time.perf_counter() - t0, 1), "s", flush=True)
alld = [d for r in res for d in r.get("drags", [])]; allp = [p for d in alld for p in d["pinned"]]
causes = {}
for p in allp:
    if p["moved_mm"] > 2.0: causes[p["cause"]] = causes.get(p["cause"], 0) + 1
summ = dict(kind=KIND, code=CODE, map=G["MAP"], sequences=len(res), errors=[r["seed"] for r in res if "error" in r], undo_redo_checks=sum(r.get("n_undo", 0) for r in res), mismatches=sum(len(r.get("bad", [])) for r in res),
            handler_ran_every_time=all(x.get("handler_ran", True) for r in res for x in r.get("log", []) if x["op"] in ("undo", "redo")),
            drags=len(alld), drags_with_pins=sum(1 for d in alld if d["pinned"]), pinned_joint_rows=len(allp), worst_pinned_moved_mm=max([p["moved_mm"] for p in allp] or [0]),
            pinned_moved_over_2mm_by_cause=causes, slips=[dict(seed=r["seed"], k=d["k"], joint=d["joint"], prev=d["prev_ops"], slips=d["slips"]) for r in res for d in r.get("drags", []) if d["slips"]],
            worst_ramped=max([(p["moved_mm"], p["gap_before_mm"]) for p in allp if p["ramped"]] or [(0, 0)]), seconds=round(time.perf_counter() - t0, 1))
lands = [x for r in res for x in r.get("log", []) if x["op"] in ("undo", "redo")]
by = {}
for x in lands:
    ck = x.get("check_after") or {}; key = x.get("landed_on"); b = by.setdefault(key, dict(n=0, replanted=0, worst_pin_move_mm=0.0, worst_diff_mm_not_replanted=0.0))
    b["n"] += 1
    if ck.get("replanted"): b["replanted"] += 1; b["worst_pin_move_mm"] = max(b["worst_pin_move_mm"], x.get("pins_moved_by_check_mm") or 0.0)
    else: b["worst_diff_mm_not_replanted"] = max(b["worst_diff_mm_not_replanted"], ck.get("diff_mm") or 0.0)
summ["landings"] = by
summ["worst_first_frame_pinned_mm"] = max([p.get("first_frame_mm", 0) for p in allp] or [0])
summ["first_frame_over_1mm"] = [dict(seed=r["seed"], k=d["k"], op=d["op"], joint=p["joint"], ff=p["first_frame_mm"], prev=[l_["op"] for l_ in r["log"][max(0, d["k"] - 4):d["k"]]]) for r in res for d in r.get("drags", []) for p in d["pinned"] if p.get("first_frame_mm", 0) > 1.0]
r5.dumpj("q6_%s_%s.json" % (KIND, TAG), dict(summary=summ, runs=res))
print("SUMMARY", json.dumps(summ, default=str), flush=True)
bpy.ops.wm.quit_blender()
