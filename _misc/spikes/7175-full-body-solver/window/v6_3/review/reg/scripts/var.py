"""REG job 2: one launch, one process. -- <out> <launch.json> <code tag>   env PUPPET_CODE"""
import sys, os, json, math, time, traceback
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/reg/scripts/rvlib"))
A = sys.argv[sys.argv.index("--") + 1:]; OUT, LJ, TAG = A[0], A[1], A[2]
import numpy as np, bpy
import rv
L = json.load(open(LJ)); base = os.path.dirname(os.path.abspath(LJ))
mp = L.get("map", "auto")
if mp != "auto" and not os.path.isabs(mp): mp = os.path.join(base, mp)
kind = "plain" if mp == "auto" else mp
RES = dict(launch=LJ, code=rv.CODE, steps={}, errors=[])
def step(name):
    def deco(fn):
        t0 = time.perf_counter()
        try: r = fn(); RES["steps"][name] = r
        except Exception as e:
            tb = traceback.format_exc(); RES["errors"].append((name, tb)); RES["steps"][name] = dict(ERROR=repr(e)); print("RV ERROR", name, tb, flush=True)
        print("RV step", name, RES["steps"][name], flush=True); return fn
    return deco
t0 = time.perf_counter()
try:
    G = rv.init(kind, OUT)
except Exception:
    RES["errors"].append(("init", traceback.format_exc())); json.dump(RES, open(os.path.join(OUT, "res.json"), "w"), indent=1, default=str); print(traceback.format_exc()); sys.exit(0)
RES["prepare_s"] = round(time.perf_counter() - t0, 2)
C, R, S, V57, E = G["C"], G["R"], G["S"], G["V57"], G["C"].contacts
import puppet_v61_live as LIVE
names = list(S.names); N = len(names); sc = bpy.context.scene
RES["joints"] = N; RES["frame_start"] = sc.frame_current; RES["pre_existing_contacts"] = [(c["jn"], c["kind"], c["a"], c["e"], c["b"]) for c in E.holding()]
snap = C.snap_all(); f0 = sc.frame_current
def reset():
    C.restore_all(snap); C.drag = None; C.dirty = True; R.rebind(); R.vl.update(); C.skin.invalidate()
low = [n.lower() for n in names]
hips = next((n for n, l in zip(names, low) if any(k in l for k in ("hips", "pelvis", "root"))), names[0])
feet = [n for n, l in zip(names, low) if "foot" in l and "toe" not in l]
ends = [n for n in names if S.is_end[S.idx[n]]]
if feet: fj = feet[0]
else:
    Pn = rv.Pw(); fj = min(ends, key=lambda n: Pn[rv.jidx(n)][2]) if kind != G.get("x") and "T12" not in LJ and "tentacle" not in LJ else ends[-1]
AF = int(os.environ.get("PV_A", 3)); BF = int(os.environ.get("PV_B", 12)); fj = os.environ.get("PV_J", fj) if False else fj
RES["picked"] = dict(hips=hips, foot_or_tip=fj, mid=names[N // 2])
if "T12" in LJ or "tentacle" in LJ: fj = ends[-1]; RES["picked"]["foot_or_tip"] = fj
RES["picked"]["frames"] = (AF, BF)

@step("b_joint_drag_50mm")
def _():
    mid = names[N // 2]; j = rv.jidx(mid); p0 = rv.Pw()[j].copy(); up = np.array(R.up) * 0.05
    res, dt = rv.drag(mid, up, n=10, ak=False); p1 = rv.Pw()[j].copy(); out = dict(joint=mid, moved_mm=round(rv.mm(p0, p1), 2), finish_s=round(dt, 3), res=str(res)[:120]); reset(); return out

hit_dir = None
@step("c_skin_drag")
def _():
    h = None; P = C.joint_positions().copy(); H = float(R.height_world)
    cands = [names[N // 2], hips] + names[N // 3: 2 * N // 3]
    for jn in cands:
        tgt = P[rv.jidx(jn)]
        for nm, side in (("fwd", R.fwd), ("back", -R.fwd), ("left", R.lat), ("right", -R.lat)):
            o = tgt + np.asarray(side, float) * H * 1.5; v = -np.asarray(side, float)
            h = C.skin_ray(np.array(o), np.array(v))
            if h is not None and h["joint"] is not None: aim = (jn, nm); break
            h = None
        if h is not None: break
    if h is None: return dict(hit=False)
    view = np.array(v); mode0 = "auto"
    plan = V57.plan_surface(R.S, P, h["joint"], h["hit"], mode0, grab_ok=True); j = plan["dj"]
    surf = dict(J=h["joint"], hit=h["hit"], view=view, plan=plan, mode=mode0)
    before = C.joint_positions().copy(); d = C.begin_drag(j, surf=surf); off = R.to_world(d.offP[surf["J"]])
    # drag in the view plane: perpendicular to the ray, 50 mm up
    delta = np.array(R.up) * 0.05
    for k in range(1, 9):
        t = k / 8; t = t * t * (3 - 2 * t); d.surface_move(np.array(h["hit"]) + delta * t + off, mode0)
    rv.rest(d); d.finish(False, sc.frame_current); C.end_drag()
    mv = float(np.linalg.norm(C.joint_positions() - before, axis=1).max() * 1e3)
    out = dict(hit=True, aim=aim, hit_joint=names[h["joint"]] if isinstance(h["joint"], (int, np.integer)) else str(h["joint"]), plan_kind=plan["kind"], drag_joint=names[j], max_joint_move_mm=round(mv, 2)); reset(); return out

@step("d_pie_pin")
def _():
    C.save_pins(); rv.autokey(False); rv.at(AF)
    C.pie_do(fj, "PIN_LOC"); p = C.pins.get(fj); on = bool(p and p.get("loc") is not None)
    C.pie_do(fj, "CLEAR_JOINT"); p2 = C.pins.get(fj); off = not (p2 and (p2.get("loc") is not None or p2.get("rot") is not None))
    return dict(joint=fj, pin_set=on, cleared=off)

CON = {}
@step("e_live_contact")
def _():
    reset(); rv.autokey(True); rv.at(AF); t, _ = rv.toggle(fj, "PIN_LOC"); CON["t_on"] = t
    rv.at(BF); res, dt = rv.drag(hips, np.array(R.fwd) * 0.03 + np.array(R.up) * 0.0, n=8, ak=True)
    t, _ = rv.toggle(fj, "PIN_LOC"); CON["t_off"] = t
    LIVE.mark_dirty() if hasattr(LIVE, "mark_dirty") else None
    cs = [c for c in E.holding() if c["jn"] == fj]; CON["cs"] = cs
    out = dict(joint=fj, toggle_on=str(CON["t_on"])[:80], toggle_off=str(CON["t_off"])[:80], contacts=[(c["kind"], c["a"], c["e"], c["b"]) for c in cs], state=LIVE.S["state"])
    if not cs: out["NO_CONTACT"] = True; return out
    c = ([x for x in cs if x["a"] == AF] or cs)[0]; fr = rv.held_frames(c, True); s0 = LIVE.S["solved"]; c0 = LIVE.S["calls"]; ts = []; PF = []
    j = rv.jidx(c["jn"]); rv.at(c["a"]); plant = rv.Pw()[j].copy(); w = 0.0; wf = None
    for f in fr:
        t0 = time.perf_counter(); rv.at(f); ts.append(time.perf_counter() - t0); d = rv.mm(rv.Pw()[j], plant); PF.append((f, round(d, 3)))
        if d > w: w, wf = d, f
    out.update(per_frame=PF, frames=len(fr), hold_err_mm=round(w, 3), worst_frame=wf, solved=LIVE.S["solved"] - s0, calls=LIVE.S["calls"] - c0, ms_per_frame_mean=round(1e3 * float(np.mean(ts)), 1), ms_per_frame_max=round(1e3 * max(ts), 1))
    # compare with free (not held) joint motion: how far does the foot move without the hold, as scale
    return out

@step("f_bake")
def _():
    if not CON.get("cs"): return dict(skipped=True)
    c = CON["cs"][0]; CON["before_act"] = rv.adump(); CON["before_blend"] = rv.arm().animation_data.action_blend_type
    t0 = time.perf_counter(); ok = LIVE.bake_blocking(E.core if hasattr(E, "core") else C); dt = time.perf_counter() - t0
    out = dict(status=str(getattr(E, "status", "")), bake_info={k: LIVE.S["bake"].get(k) for k in ("done","cancelled","pct","slices","total","seconds")} if LIVE.S.get("bake") else None, ok=str(ok[0]) if isinstance(ok, tuple) else str(ok), seconds=round(dt, 2), state=LIVE.S["state"], state_text=LIVE.state_text(C), nothing_needed=LIVE.S["nothing"] is not None, layer=rv.layer_state())  # V62 (item 3): the full state text, and whether the bake wrote nothing
    cs = [x for x in E.holding() if x["jn"] == fj]; c = ([x for x in cs if x["a"] == AF] or cs or [c])[0]
    fr = rv.held_frames(c, True); j = rv.jidx(c["jn"]); rv.at(c["a"]); plant = rv.Pw()[j].copy(); w = 0.0; wf = None
    for f in fr:
        rv.at(f); d = rv.mm(rv.Pw()[j], plant)
        if d > w: w, wf = d, f
    out.update(hold_err_baked_mm=round(w, 3), worst_frame=wf); return out

@step("g_remove_bake")
def _():
    if not CON.get("cs"): return dict(skipped=True)
    r = LIVE.remove_bake(C); ls = rv.layer_state(); after = rv.adump(); rows = rv.adiff(CON["before_act"], after)
    return dict(msg=str(r)[:80], layer_track_gone=not ls["track"], tracks=ls["tracks"], blend_before=CON["before_blend"], blend_after=ls["blend"], blend_same=CON["before_blend"] == ls["blend"], adiff_rows=len(rows), rows=[str(x) for x in rows[:5]], state=LIVE.S["state"], puppet_actions=ls["puppet_actions"])

json.dump(RES, open(os.path.join(OUT, "res.json"), "w"), indent=1, default=str)
print("RV DONE errors:", len(RES["errors"]), flush=True)
