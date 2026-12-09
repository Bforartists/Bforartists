"""Review live run on sky (headless, read only, nothing saved).
Part A: full measurement passes (all candidates, rot+loc, the frozen Measurer) in chosen switch states, saved as review/results/rv_sky.json + _resp.npz
        so the frozen / review analysis can be run on them offline. States:
          0 file default | 1 all 14 flips (as frozen) | 2 IK_hand.L=1 | 3 IK_hand.R=1 | 4 IK_foot.L=0 | 5 IK_foot.R=0
          20 IK_foot.L=0 + IK_foot.R=0 (union of the per-joint minimal states) | 21 = 20 + hips.hinge=0
Part B: multi-value pole-space switches and hinge switches: which ancestor's rotation does the driven bone follow, per value.
Part C: knee pole vs elbow pole translation, at 1% and 5% of height."""
import bpy, sys, json, time, math
import numpy as np
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/sky/review/code")
sys.path.insert(1, "D:/bfa_spikes_work/7171-measure/code")
import rigload, measure_frozen as MF
from mathutils import Quaternion, Vector, Matrix
OUT = "D:/bfa_spikes_work/7171-measure/per_rig/sky/review/results/"
rigload.open_rig("sky")
rig = rigload.find_armature(None)
bpy.context.view_layer.objects.active = rig
pb = rig.pose.bones
h0, sub0 = MF.state_hash(rig)
extra = json.load(open("D:/bfa_spikes_work/7171-measure/results/extra_sky.json")) if False else None
m = MF.Measurer(rig, 0.05, 0.01, True, False, True, print)
# same extra tracked bones as the frozen run (read from its meta)
fro = json.load(open("D:/bfa_spikes_work/7171-measure/results/devF_sky.json"))["meta"]
m.setup(fro.get("extra_tracked") or None)
assert m.deform_names == [d["name"] for d in fro["deform"]], "deform list differs from the frozen run"
cands, cstats = m.candidates()
m.hide_on()
STATES = {0: {}, 1: "ALL", 2: {("IK_hand.L", "IK"): 1.0}, 3: {("IK_hand.R", "IK"): 1.0}, 4: {("IK_foot.L", "IK"): 0.0}, 5: {("IK_foot.R", "IK"): 0.0},
          20: {("IK_foot.L", "IK"): 0.0, ("IK_foot.R", "IK"): 0.0}, 21: {("IK_foot.L", "IK"): 0.0, ("IK_foot.R", "IK"): 0.0, ("hips", "hinge"): 0.0}}
res = {}
try:
    R0, H0 = m.baseline(); height, Hh, Tt = m.height(H0)
    m.eps_r = max(2e-5, 20 * m.noise_rot); m.eps_t = max(1e-6 * height, 20 * m.noise_pos)
    meta = {k: fro[k] for k in ("deform", "controls", "all_bones", "height", "rig_scale", "rot_step", "loc_frac", "extra_tracked")}
    meta.update(eps_r=m.eps_r, eps_t=m.eps_t, version="review-live", rig=rig.name)
    print("eps", m.eps_r, m.eps_t, "frozen", fro["eps_r"], fro["eps_t"], "height", height, fro["height"])
    sws = [s for s in m.switch_candidates() if s["kind"] == "prop"]
    for s in sws: s.update(m.switch_effect(s, R0, H0))
    flips = [s for s in sws if s.get("changes_influence")]
    all_recs = []; ROTs = []; DPs = []; arrays = {}
    for sid, st in STATES.items():
        items = [((s["owner"][1], s["name"]), m.alt_value(s)) for s in flips] if st == "ALL" else list(st.items())
        saved = [(b, n, pb[b][n]) for (b, n), v in items]
        for (b, n), v in items: pb[b][n] = v
        rig.update_tag()
        try:
            Rk, Hk = m.pose_of(m.evaluate())
            recs, ROT, DP = m.run_pass(cands, Rk, Hk, height, state_id=sid)
            all_recs += recs; ROTs.append(ROT); DPs.append(DP)
            arrays["H0_state%d" % sid] = Hk.astype(np.float32); arrays["R0_state%d" % sid] = Rk.astype(np.float32)
            live = sorted({r["ctrl"] for r in recs if r["moved"]})
            res.setdefault("live", {})[sid] = live
            print("state", sid, items if st != "ALL" else "ALL(%d)" % len(items), "responses", len(recs), "live controls", len(live))
        finally:
            for b, n, v in saved: pb[b][n] = v
            rig.update_tag(); m.evaluate()
    arrays["rot"] = np.concatenate(ROTs); arrays["dpos"] = np.concatenate(DPs); arrays["H0"] = H0.astype(np.float32); arrays["R0"] = R0.astype(np.float32)
    meta["responses"] = all_recs; meta["states_desc"] = {str(k): (v if v != "ALL" else "all flips") if isinstance(v, str) else [list(a) + [b] for a, b in v.items()] for k, v in STATES.items()}
    meta["switches"] = [dict(s, src=[x if not isinstance(x, tuple) else list(x) for x in s["src"]]) for s in sws]
    np.savez_compressed(OUT + "rv_sky_resp.npz", **arrays)
    json.dump(dict(meta=meta), open(OUT + "rv_sky.json", "w"), default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
    # ---------------- Part B: which ancestor rotation does a bone follow, per switch value
    ev = lambda: rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    def mats(names):
        bpy.context.view_layer.update(); e = ev()
        return {n: np.array(e.pose.bones[n].matrix) for n in names}
    def rotang(A, B):
        Rd = A[:3, :3] @ B[:3, :3].T; c = (np.trace(Rd) - 1) / 2
        return float(np.arccos(np.clip(c, -1, 1)))
    def nudge_rot(ctrl, axis, amt):
        p = pb[ctrl]; s = (tuple(p.rotation_quaternion), tuple(p.rotation_euler)); m._apply(p, "rot", axis, amt); return lambda: (setattr(p, "rotation_quaternion", s[0]), setattr(p, "rotation_euler", s[1]))
    def nudge_loc(ctrl, axis, amt):
        p = pb[ctrl]; s = tuple(p.location); l = list(s); l[axis] += amt; p.location = l; return lambda: setattr(p, "location", s)
    movers = [("master", "rot", 2), ("torso", "rot", 0), ("chest", "rot", 0), ("neck", "rot", 0), ("shoulder.L", "rot", 2), ("spine1", "rot", 0), ("IK_foot.L", "loc", 1), ("IK_hand.L", "loc", 1)]
    def follow_table(watch, prop, values):
        out = {}
        for v in values:
            b, n = prop; old = pb[b][n]; pb[b][n] = v; rig.update_tag()
            base = mats(watch)
            row = {}
            for c, kind, ax in movers:
                undo = nudge_rot(c, ax, 0.1) if kind == "rot" else nudge_loc(c, ax, 0.05)
                cur = mats(watch); undo()
                row["%s %s%d" % (c, kind, ax)] = {w: dict(ang=round(rotang(cur[w], base[w]), 4), disp=round(float(np.linalg.norm(cur[w][:3, 3] - base[w][:3, 3])), 4)) for w in watch}
            pb[b][n] = old; rig.update_tag(); mats(watch)
            out[str(v)] = row
        return out
    B = {}
    B["elbow_pole.L space (1,2,3)"] = follow_table(["elbow_pole.L"], ("elbow_pole.L", "Master / Torso / Chest"), [1, 2, 3])
    B["knee_pole.L space (1,2,3)"] = follow_table(["knee_pole.L"], ("knee_pole.L", "Master / Torso / Foot"), [1, 2, 3])
    B["hips hinge (0,1)"] = follow_table(["hips", "DEF_thigh.L"], ("hips", "hinge"), [0.0, 1.0])
    B["head hinge (0,1)"] = follow_table(["head"], ("head", "hinge"), [0.0, 1.0])
    B["shoulder.L hinge (0,1)"] = follow_table(["shoulder.L"], ("shoulder.L", "hinge"), [0.0, 1.0])
    B["FK_upperarm.L hinge (0,1)"] = follow_table(["DEF_upperarm.L"], ("FK_upperarm.L", "hinge"), [0.0, 1.0])
    # value 2 of a 1..3 switch: what do the influences look like?
    for b, n in (("elbow_pole.L", "Master / Torso / Chest"), ("knee_pole.L", "Master / Torso / Foot")):
        s = [x for x in sws if x["owner"][1] == b and x["name"] == n][0]; old = pb[b][n]; inf = {}
        for v in (1, 2, 3):
            pb[b][n] = v; rig.update_tag(); m.evaluate(); inf[v] = m.influences(s["influences"])
        pb[b][n] = old; rig.update_tag(); m.evaluate()
        B["influences %s[%s]" % (b, n)] = dict(items=s["influences"], per_value={str(k): v for k, v in inf.items()}, ui=dict(lo=s["lo"], hi=s["hi"], value=s["value"], alt=s["alt"]))
    res["follow"] = B
    # ---------------- Part C: poles
    C = {}
    def chain_angles(ctrl, axis, amt, props):
        saved = [(b, n, pb[b][n]) for (b, n), v in props.items()]
        for (b, n), v in props.items(): pb[b][n] = v
        rig.update_tag(); watch = ["DEF_thigh.L", "DEF_shin.L", "DEF_foot.L", "DEF_upperarm.L", "DEF_forearm.L", "DEF_hand.L"]
        base = mats(watch); undo = nudge_loc(ctrl, axis, amt); cur = mats(watch); undo()
        for b, n, v in saved: pb[b][n] = v
        rig.update_tag(); mats(watch)
        return {w: dict(ang=round(rotang(cur[w], base[w]), 5), disp=round(float(np.linalg.norm(cur[w][:3, 3] - base[w][:3, 3])), 5)) for w in watch}
    H = height; ls = H / m.Wscale
    for frac in (0.01, 0.05):
        for ax in (0, 1, 2):
            C["knee_pole.L loc%d %.2fH (legs IK default)" % (ax, frac)] = chain_angles("knee_pole.L", ax, frac * ls, {})
            C["elbow_pole.L loc%d %.2fH (IK_hand.L=1)" % (ax, frac)] = chain_angles("elbow_pole.L", ax, frac * ls, {("IK_hand.L", "IK"): 1.0})
    # distance pole head -> chain (knee / elbow head)
    e = ev()
    for p, j in (("knee_pole.L", "DEF_shin.L"), ("elbow_pole.L", "DEF_forearm.L")):
        C["dist %s-%s (m, world)" % (p, j)] = float((rig.matrix_world @ e.pose.bones[p].head - rig.matrix_world @ e.pose.bones[j].head).length)
    C["height"] = H; C["loc_step_1pct_local"] = 0.01 * ls
    res["poles"] = C
finally:
    m.hide_off(); bpy.context.view_layer.update()
h1, sub1 = MF.state_hash(rig)
res["hash_unchanged"] = h0 == h1; res["hash_parts_changed"] = [k for k in sub0 if sub0[k] != sub1[k]]
res["n_evals"] = m.n_evals
json.dump(res, open(OUT + "live_states.json", "w"), indent=1, default=repr)
print("LIVE DONE unchanged", h0 == h1, res["hash_parts_changed"], "evals", m.n_evals)
