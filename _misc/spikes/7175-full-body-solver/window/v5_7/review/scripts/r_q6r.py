"""v5.7 review (regression fork): random undo / redo sessions, adapted from v5_6_window/review/scripts/q6r.py, with the v5.7 ops added:
surface drag (auto / twist, emulated mouse ray as tests/v57/v57h.py), pin / lock toggles with Auto key ON at random frames (ranges open / end), range edits (PUPPET_OT_range.execute: START / END / REMOVE),
bake (PUPPET_OT_bake.execute, small range), remove baked keys and holders (PUPPET_OT_remove_baked.execute), hold (PUPPET_OT_hold.execute: HOLDERS on plain, AUTO on Rigify).
After every undo / redo the state must equal the state of that undo step: every pose channel, the pins, the ranges (tracks), every f-curve key (frame, value, interpolation, type) of the armature and of the holder Empties,
the holder objects / constraints / collection, the _puppet* and puppet_pin_* ID properties, the scene frame.
bforartists -b <copy> --python r_q6r.py -- <code dir> <plain|rigify> <out dir> <tag> <n sequences> <ops per sequence> [seed0]"""
import sys; sys.dont_write_bytecode = True  # v5.7 review: Blender ignores PYTHONDONTWRITEBYTECODE; no .pyc next to the code under review
import sys, os, json, math, time, random, types, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
from mathutils import Euler
import r_r5 as r5
A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]; NSEQ = int(A[4]); NOPS = int(A[5]); SEED0 = int(A[6]) if len(A) > 6 else 0
G = r5.init(CODE, KIND, OUT, register=True); C, R, S, J, CT, PW = G["C"], G["R"], G["S"], G["J"], G["CT"], G["PW"]
import puppet_v57 as V57
HC = [0]
def _count(*a): HC[0] += 1
bpy.app.handlers.undo_post.append(_count); bpy.app.handlers.redo_post.append(_count)
TOOL = [True]; PW.puppet_tool_now = lambda: TOOL[0]
PUSHES = []
def push(msg): bpy.ops.ed.undo_push(message=msg); PUSHES.append(msg)
PW._push_later = lambda msg: push(msg)
WMP = bpy.context.window_manager.puppet_w5
class _SC:
    def __getattr__(self, k): return getattr(bpy.context.scene, k)
SC = _SC()   # the Scene struct is replaced by every undo: always the current one
DRAG_J = [k for k in ("hips", "head", "hand_L", "hand_R", "foot_L", "foot_R", "chest", "elbow_R", "knee_L") if k in J]
PIN_J = [k for k in ("hips", "head", "hand_L", "hand_R", "foot_L", "foot_R", "chest", "neck", "elbow_R") if k in J]
SEC_J = [k for k in ("chest", "uarm_R", "thigh_L", "head", "elbow_L", "hips") if k in J]
if KIND == "plain": HAND = [("mixamorig:Hips", "loc"), ("mixamorig:LeftArm", "rot"), ("mixamorig:RightUpLeg", "rot"), ("mixamorig:Spine1", "rot"), ("mixamorig:LeftFoot", "rot")]
else: HAND = [("torso", "loc"), ("upper_arm_fk.L", "rot"), ("thigh_fk.R", "rot"), ("chest", "rot"), ("foot_fk.L", "rot"), ("hips", "rot")]
HAND = [h for h in HAND if h[0] in R.pb]
HOLD_METHOD = "HOLDERS" if KIND == "plain" else "AUTO"
HEAVY = os.environ.get("R_Q6_HEAVY") == "1"


def curves_of(ob):
    out = {}
    for fc, _ in V57.all_fcurves(ob):
        out["%s|%s|%d" % (ob.name, fc.data_path, fc.array_index)] = [(round(float(k.co.x), 4), round(float(k.co.y), 6), k.interpolation, k.type) for k in fc.keyframe_points]
    return out


def state_extra():
    ob = R.ob; cur = curves_of(ob)
    hold_objs = sorted(o.name for o in bpy.data.objects if o.name.startswith("PuppetHold"))
    for n in hold_objs: cur.update(curves_of(bpy.data.objects[n]))
    cons = sorted("%s:%s" % (pb.name, c.name) for pb in ob.pose.bones for c in pb.constraints if c.name.startswith("Puppet Hold"))
    props = {k: (str(ob[k]) if not isinstance(ob[k], (int, float)) else round(float(ob[k]), 6)) for k in ob.keys() if k.startswith("_puppet") or k.startswith("puppet_pin")}
    props.pop(PW.PINS_KEY, None)   # compared through pins / tracks (it also carries the written state 'wp')
    return dict(curves=cur, hold_objs=hold_objs, cons=cons, coll=bpy.data.collections.get(V57.HOLD_COLL) is not None, props=props,
                tracks=json.dumps(V57.tracks_json(C), sort_keys=True), frame=SC.frame_current)


def snap():
    d = dict(ch=r5.channels(), pins=r5.pins_snapshot()); d.update(state_extra()); return d


def compare(s, e):
    out = {}
    out["pose_abs"] = float(np.abs(s["ch"] - e["ch"]).max()) if s["ch"].shape == e["ch"].shape else None
    out["pins"] = r5.pins_diff(s["pins"], e["pins"])
    ck = set(s["curves"]) | set(e["curves"]); out["curves_differ"] = sorted(k for k in ck if s["curves"].get(k) != e["curves"].get(k))[:6]
    for k in ("hold_objs", "cons", "coll", "props", "tracks", "frame"):
        if s[k] != e[k]: out[k] = (str(s[k])[:300], str(e[k])[:300])
    bad = (out["pose_abs"] is None or out["pose_abs"] > 1e-5 or out["pins"]["mm"] is None or out["pins"]["mm"] > 1e-6 or out["curves_differ"] or any(k in out for k in ("hold_objs", "cons", "coll", "props", "tracks")))
    return out, bad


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


def view_dir(yaw_deg=28.0, pitch_deg=6.0):
    fwd = np.array(R.fwd, float); up = np.array(R.up, float); lat = np.cross(up, fwd); y = math.radians(yaw_deg); p = math.radians(pitch_deg)
    d = fwd * math.cos(y) + lat * math.sin(y); d = d * math.cos(p) + up * math.sin(p); return -d / np.linalg.norm(d)


def skin_point(Jx, vd, t_along=0.45):
    sk = C.skin; sk.refresh(force=True); R.rebind(); Pw = R.to_world(R.joint_world()[0])
    m_ = V57.main_child(S, Jx); a = Pw[Jx]; b = Pw[m_] if m_ is not None else Pw[Jx] + np.array(R.up) * 0.1; L = b - a; ll = float(L @ L); cands = []
    for it in sk.items:
        w = it["Wj"][:, Jx]; msk = (w > 0.3) & (it["Wj"].argmax(1) == Jx)
        if not msk.any(): continue
        X = it["world"][msk]; N = it["nrm"][msk]; sc = N @ (-vd) - 3.0 * np.abs(((X - a) @ L) / ll - t_along)
        for k in np.argsort(-sc)[:40]: cands.append(X[k] + N[k] * 0.003)
    for p in cands:
        h = C.skin_ray(p - vd * 4.0, vd)
        if h is not None and h["joint"] == Jx: return h
    return None


def surface_drag(rng, autokey):
    sec = rng.choice(SEC_J); Jx = S.idx[J[sec]]; vd = view_dir(rng.choice([28.0, -28.0, 60.0])); h = skin_point(Jx, vd)
    if h is None: return dict(section=sec, error="no skin point")
    mode = rng.choice(["auto", "auto", "twist", "trackball"]); Pw = C.joint_positions()
    plan = V57.plan_surface(S, Pw, Jx, h["hit"], "twist" if mode != "auto" else "auto"); jd = plan["dj"]
    side = np.cross(np.array(R.up), np.array(R.fwd)); side = side - (side @ vd) * vd; side /= np.linalg.norm(side); up = np.array(R.up) - (np.array(R.up) @ vd) * vd
    tot = side * rng.uniform(-0.15, 0.15) + up * rng.uniform(-0.08, 0.08)
    g0 = gaps(); P0 = r5.rigP_world(); pinned = {q: st for q, st in C.pins.items() if st["loc"] is not None}
    d = C.begin_drag(jd, surf=dict(J=Jx, hit=h["hit"], view=vd, plan=plan)); off = R.to_world(d.offP[Jx]); fr = [P0]
    for k in range(1, 11):
        t = k / 10; t = t * t * (3 - 2 * t); d.surface_move(np.asarray(h["hit"]) + tot * t + off, mode); fr.append(r5.rigP_world())
    r5.rest(d); res = d.finish(autokey, SC.frame_current); C.end_drag()
    F = np.array(fr); st = np.linalg.norm(np.diff(F, axis=0), axis=2) * 1e3
    ff = {q: round(float(st[0][S.idx[q]]), 3) for q in pinned}
    g1 = gaps()
    return dict(section=sec, mode=mode, kind=d.surf.kind, gap_at_press_mm=g0, slip_after_release_mm=g1, ranged=[q for q in pinned if q in C.tracks], first_frame_pinned_mm=ff, worst_pinned_first_frame_mm=max(ff.values(), default=0.0), first_frame_any_mm=round(float(st[0].max()), 2))


def gaps():
    """distance (mm) between every location pin's held place and its joint on the rig, after the press check (what the press itself runs first)"""
    C.check_pins("review probe"); R.rebind(); P = r5.rigP_world()
    return {q: round(float(np.linalg.norm(R.to_world(st["loc"]) - P[S.idx[q]]) * 1e3), 3) for q, st in C.pins.items() if st["loc"] is not None}


def fake(**kw):
    ns = types.SimpleNamespace(**kw); ns.report = lambda *a: None; return ns


def run_seq(seed):
    rng = random.Random(seed); autokey = (seed % 3 == 0)
    for o in [o for o in bpy.data.objects if o.name.startswith("PuppetHold")]: bpy.data.objects.remove(o)
    for ob_ in (R.ob,):
        for pb in ob_.pose.bones:
            for c in [c for c in pb.constraints if c.name.startswith("Puppet Hold")]: pb.constraints.remove(c)
        for k in [k for k in ob_.keys() if k.startswith("_puppet_bake") or k.startswith("_puppet_hold") or k.startswith("_puppet_ik") or k.startswith("puppet_pin_")]: del ob_[k]
    SC.frame_set(1); C.restore_all(C.init_snap); C.mem = None; C.pins = {}; C.tracks = {}; C.dirty = True; R.clear_animation(); R.rebind(); C.save_pins(); tool_enter()
    SC.tool_settings.use_keyframe_insert_auto = autokey; push("seq start")
    stack = [snap()]; labels = ["seq start"]; idx = 0; log = []; bad = []; drags = []; frame_moves = 0
    def new_state(lbl):
        nonlocal stack, labels, idx
        stack = stack[:idx + 1]; stack.append(snap()); labels = labels[:idx + 1]; labels.append(lbl); idx += 1
    for k in range(NOPS):
        r = rng.random(); can_undo = idx > 0; can_redo = idx < len(stack) - 1
        if HEAVY:                                    # env R_Q6_HEAVY=1: more bakes, holds and removals, more undo / redo
            if r < 0.25 and can_undo: op = "undo"
            elif r < 0.36 and can_redo: op = "redo"
            elif r < 0.44: op = "drag"
            elif r < 0.50: op = "surface"
            elif r < 0.64: op = "range_toggle"
            elif r < 0.68: op = "range_edit"
            elif r < 0.80: op = "bake"
            elif r < 0.88: op = "remove"
            elif r < 0.97: op = "hold"
            else: op = "hand"
        elif r < 0.18 and can_undo: op = "undo"
        elif r < 0.25 and can_redo: op = "redo"
        elif r < 0.36: op = "drag"
        elif r < 0.47: op = "surface"
        elif r < 0.55: op = "pin"
        elif r < 0.66: op = "range_toggle"
        elif r < 0.72: op = "range_edit"
        elif r < 0.76: op = "bake"
        elif r < 0.79: op = "remove"
        elif r < 0.82: op = "hold"
        elif r < 0.88: op = "hand"
        elif r < 0.92: op = "tool"
        elif r < 0.94: op = "clear_joint"
        elif r < 0.95: op = "clear_all"
        elif r < 0.96: op = "reset"
        else: op = "cancel"
        rec = dict(k=k, op=op)
        try:
            if op in ("undo", "redo"):
                n0 = HC[0]; (bpy.ops.ed.undo if op == "undo" else bpy.ops.ed.redo)(); idx += -1 if op == "undo" else 1
                rec["handler_ran"] = HC[0] > n0; s = snap(); e = stack[idx]; cmp_, b_ = compare(s, e); rec.update(cmp_); rec["landed_on"] = labels[idx]
                if b_: bad.append(rec)
                if s["frame"] != e["frame"]: frame_moves += 1
                pb_ = r5.pins_snapshot(); tr0 = json.dumps(V57.tracks_json(C), sort_keys=True)
                PW.tool_sync()
                rec["check_after"] = getattr(C, "last_check", None) if C.check_due is False else None
                rec["pins_moved_by_check_mm"] = r5.pins_diff(pb_, r5.pins_snapshot())["mm"]; rec["tracks_changed_by_check"] = tr0 != json.dumps(V57.tracks_json(C), sort_keys=True)
            elif op == "drag":
                jn = rng.choice(DRAG_J); dirs = rng.sample(["up", "down", "fwd", "back", "left", "right"], 2)
                tot = r5.vec(dirs[0], rng.uniform(0.03, 0.2)) + r5.vec(dirs[1], rng.uniform(0.0, 0.12))
                g0 = gaps(); pinned = [q for q, st in C.pins.items() if st["loc"] is not None and q != J[jn]]
                o = r5.drag(J[jn], tot, n=12, autokey=autokey); g1 = {q: v for q, v in gaps().items() if q != J[jn]}
                ff = {q: round(float(o["steps"][0][S.idx[q]]), 3) for q in pinned}
                rec.update(joint=jn, gap_at_press_mm={q: v for q, v in g0.items() if q != J[jn]}, slip_after_release_mm=g1, first_frame_pinned_mm=ff, worst_pinned_first_frame_mm=max(ff.values(), default=0.0), frame=SC.frame_current, ranged=[q for q in pinned if q in C.tracks])
                drags.append(rec); push("drag"); new_state("drag")
            elif op == "surface":
                rec.update(surface_drag(rng, autokey)); rec["frame"] = SC.frame_current
                if "error" not in rec: drags.append(rec); push("surface drag"); new_state("surface")
            elif op == "pin":
                jn = rng.choice(PIN_J); what = rng.choice(["PIN_LOC", "PIN_LOC", "PIN_ROT", "LOCK_STOP", "LOCK_ROT", "LOCK_JOINT"]); rec["txt"] = C.toggle(J[jn], what); push("toggle"); new_state("pin")
            elif op == "range_toggle":
                f = rng.randint(1, 30); SC.frame_set(f); PW.tool_sync()
                SC.tool_settings.use_keyframe_insert_auto = True
                jn = rng.choice(PIN_J); what = rng.choice(["PIN_LOC", "PIN_LOC", "PIN_ROT", "LOCK_STOP"]); rec["txt"] = C.toggle(J[jn], what); rec["frame"] = f
                SC.tool_settings.use_keyframe_insert_auto = autokey; push("range toggle"); new_state("range_toggle")
            elif op == "range_edit":
                if not C.tracks: rec["skip"] = "no ranges"
                else:
                    jn = rng.choice(sorted(C.tracks)); i = rng.randrange(len(C.tracks[jn])); what = rng.choice(["START", "END", "END", "REMOVE"]); f = rng.randint(1, 30); SC.frame_set(f)
                    rv = PW.PUPPET_OT_range.execute(fake(joint=jn, index=i, what=what), bpy.context); rec.update(joint=jn, what=what, frame=f, ret=sorted(rv)); push("range edit"); new_state("range_edit")
            elif op == "bake":
                if not C.tracks: rec["skip"] = "no ranges"
                else:
                    rr_ = [x for rs in C.tracks.values() for x in rs]; x = rng.choice(rr_); a = max(1, x["a"]); e = min(a + 5, x["b"] if x["b"] is not None else a + 5)
                    rv = PW.PUPPET_OT_bake.execute(fake(start=a, end=e, step=rng.choice([1, 2])), bpy.context); rec.update(range=(a, e), ret=sorted(rv), msg=C.msg); push("bake"); new_state("bake")
            elif op == "remove":
                rv = PW.PUPPET_OT_remove_baked.execute(fake(), bpy.context); rec.update(ret=sorted(rv), msg=C.msg); push("remove"); new_state("remove")
            elif op == "hold":
                if not C.tracks: rec["skip"] = "no ranges"
                else:
                    for rs in C.tracks.values():          # keep the hold short: close open ranges at frame 30 in this harness (the operator would use the last key)
                        for x in rs:
                            if x["b"] is None: x["b"] = max(x["a"], 30)
                    V57.write_keys(C); C.save_pins()
                    WMP.hold_method = HOLD_METHOD; WMP.hold_ramp = rng.choice([0, 0, 3]); WMP.bake_step = "2"
                    rv = PW.PUPPET_OT_hold.execute(fake(), bpy.context); rec.update(ret=sorted(rv), report=list(C.hold_report)[:4]); push("hold"); new_state("hold")
            elif op == "clear_joint": jn = rng.choice(list(C.pins) or list(C.tracks) or [J["hips"]]); rec["txt"] = C.toggle(jn, "CLEAR_JOINT"); push("clear joint"); new_state("clear_joint")
            elif op == "clear_all": rec["txt"] = C.toggle(None, "CLEAR_ALL"); push("clear all"); new_state("clear_all")
            elif op == "reset": C.reset_pose(); push("reset"); new_state("reset")
            elif op == "hand":
                tool_leave(); rec["control"] = hand_edit(rng); push("hand edit"); new_state("hand")
                n0 = len(PUSHES); tool_enter(); rec["extra_push"] = len(PUSHES) > n0
                if rec["extra_push"]: stack.append(snap()); labels.append("hand+push"); idx += 1
            elif op == "tool": tool_leave(); tool_enter()
            elif op == "cancel": jn = rng.choice(DRAG_J); r5.drag(J[jn], r5.vec("up", 0.1), n=6, cancel=True)
        except Exception:
            rec["error"] = traceback.format_exc()[-1200:]; print(rec["error"], flush=True); bad.append(dict(k=k, op=op, error=rec["error"]))
            stack = stack[:idx + 1]; stack.append(snap()); labels = labels[:idx + 1]; labels.append(op + " (error)"); idx += 1; push("after error")
        log.append(rec)
    return dict(seed=seed, autokey=autokey, n_ops=len(log), n_undo=sum(1 for r in log if r["op"] in ("undo", "redo")), frame_moved_by_undo=frame_moves, bad=bad, drags=drags, log=log)


res = []; t0 = time.perf_counter()
for s in range(SEED0, SEED0 + NSEQ):
    try: res.append(run_seq(s))
    except Exception:
        res.append(dict(seed=s, error=traceback.format_exc())); print(traceback.format_exc(), flush=True)
    print("seq", s, "done", round(time.perf_counter() - t0, 1), "s", "bad", len(res[-1].get("bad", [])), flush=True)
lands = [x for r in res for x in r.get("log", []) if x["op"] in ("undo", "redo")]
ops = {}
for r in res:
    for x in r.get("log", []): ops[x["op"]] = ops.get(x["op"], 0) + (0 if x.get("skip") else 1)
alld = [d for r in res for d in r.get("drags", [])]
summ = dict(kind=KIND, code=CODE, map=G["MAP"], sequences=len(res), errors=[r["seed"] for r in res if "error" in r], op_errors=sum(1 for r in res for x in r.get("log", []) if "error" in x),
            ops=ops, undo_redo_checks=len(lands), mismatches=sum(len(r.get("bad", [])) for r in res), handler_ran_every_time=all(x.get("handler_ran", True) for x in lands),
            landed_on=sorted(set(x.get("landed_on", "") for x in lands)), landings_by_kind={k: sum(1 for x in lands if x.get("landed_on") == k) for k in set(x.get("landed_on", "") for x in lands)},
            frame_moved_by_undo=sum(r.get("frame_moved_by_undo", 0) for r in res),
            replanted_after_landing=sum(1 for x in lands if (x.get("check_after") or {}).get("replanted")), tracks_changed_by_check=sum(1 for x in lands if x.get("tracks_changed_by_check")),
            drags=len(alld), worst_pinned_first_frame_mm=max([d.get("worst_pinned_first_frame_mm", 0.0) for d in alld] or [0]),
            first_frame_over_1mm=[dict(seed=r["seed"], k=d["k"], op=d["op"], v=d.get("first_frame_pinned_mm"), gap=d.get("gap_at_press_mm"), frame=d.get("frame"), ranged=d.get("ranged"), prev=[l_["op"] for l_ in r["log"][max(0, d["k"] - 4):d["k"]]]) for r in res for d in r.get("drags", []) if d.get("worst_pinned_first_frame_mm", 0) > 1.0][:40],
            bad_examples=[dict(seed=r["seed"], **{k: v for k, v in b.items() if k in ("k", "op", "landed_on", "pose_abs", "pins", "curves_differ", "hold_objs", "cons", "coll", "props", "tracks", "frame", "error")}) for r in res for b in r.get("bad", [])][:30],
            slip_after_release_worst_mm=dict(joint_drags=max([max(d.get("slip_after_release_mm", {}).values(), default=0.0) for d in alld if d["op"] == "drag"] or [0]), surface_drags=max([max(d.get("slip_after_release_mm", {}).values(), default=0.0) for d in alld if d["op"] == "surface"] or [0])),
            slip_after_release_p95_mm=dict(joint_drags=float(np.percentile([v for d in alld if d["op"] == "drag" for v in d.get("slip_after_release_mm", {}).values()] or [0], 95)), surface_drags=float(np.percentile([v for d in alld if d["op"] == "surface" for v in d.get("slip_after_release_mm", {}).values()] or [0], 95))),
            slips_over_5mm=[dict(seed=r["seed"], k=d["k"], op=d["op"], what=d.get("section", d.get("joint")), mode=d.get("mode"), slip={q: v for q, v in d.get("slip_after_release_mm", {}).items() if v > 5}, ranged=d.get("ranged")) for r in res for d in r.get("drags", []) if max(d.get("slip_after_release_mm", {}).values(), default=0) > 5][:40],
            gap_at_press_over_5mm=[dict(seed=r["seed"], k=d["k"], op=d["op"], gap={q: v for q, v in d.get("gap_at_press_mm", {}).items() if v > 5}, first_frame=d.get("first_frame_pinned_mm"), ranged=d.get("ranged"), prev=[l_["op"] for l_ in r["log"][max(0, d["k"] - 4):d["k"]]]) for r in res for d in r.get("drags", []) if max(d.get("gap_at_press_mm", {}).values(), default=0) > 5][:40],
            seconds=round(time.perf_counter() - t0, 1))
r5.dumpj("r_q6_%s_%s.json" % (KIND, TAG), dict(summary=summ, runs=res))
print("SUMMARY", json.dumps(summ, default=str)[:6000], flush=True)
bpy.ops.wm.quit_blender()
