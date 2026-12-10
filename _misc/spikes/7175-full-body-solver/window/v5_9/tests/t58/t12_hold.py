"""V58 item 12: (c) a drag inside a holder range moves as freely as without the holder (holders muted during the tool's own drag), hold goes out of date, release shows what Refresh shows; (e) T12 recommendation and in-range difference per frame,
holder (end keys) vs bake; (f) random sequences of hold / edit keys / refresh / change method / go back: curves, constraints, objects, collections back to before, except the animator's own keys (kept and listed).
-- <code> <plain|tube|rigify> <out> <tag> [part=c|e|f] [seeds=6]"""
import sys, os, json, math, random
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/tests/scripts"))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]; OPT = dict(x.split("=", 1) for x in A[4:] if "=" in x); PART = OPT.get("part", "cef"); SEEDS = int(OPT.get("seeds", 6))
B.init(CODE, KIND, OUT); C, R, S, J, CT, V57, PW = G["C"], G["R"], G["S"], G["J"], G["CT"], G["V57"], G["PW"]
TUBE = KIND == "tube"; body = CT["body"]; PINJ = [J["tip"]] if TUBE else [J["foot_L"], J["foot_R"]]; j0 = S.idx[PINJ[0]]; a, b = 6, 16; FR = list(range(1, 41)); res = {}
def scene(pins=True):
    B.reset("fk"); B.keyctrl(body, 1); B.at(24); r5.move(body, (B.lat() * 0.25) if TUBE else (B.lat() * 0.30 - R.up * 0.15)); B.keyctrl(body, 24)
    B.at(40); r5.move(body, (B.lat() * 0.10) if TUBE else (B.lat() * 0.10 + R.up * 0.05)); B.keyctrl(body, 40); B.at(1)
    if pins:
        for jn in PINJ: B.pin_range(jn, a, b)
    B.autokey(False); B.at(1)
def cons_state():
    return (sorted(o.name for o in bpy.data.objects), sorted(c.name for c in bpy.data.collections), sorted((pb.name, c.name) for pb in R.ob.pose.bones for c in pb.constraints), sorted(a_.name for a_ in bpy.data.actions))
if "c" in PART:
    out = {}
    drag_j = S.idx[J["hips"]] if not TUBE else S.idx["t06"]; dj = S.names[drag_j]
    def do_drag(frame, autokey):
        B.at(frame); C.check_pins("press"); o = r5.drag(dj, B.lat() * 0.10, n=8, autokey=autokey); return o
    def stats(o):
        P0, P1 = o["P_before"], o["P_after"]; tgt = P0[drag_j] + B.lat() * 0.10
        return dict(miss_of_dragged_joint_mm=round(B.mm(P1[drag_j], tgt), 2), unfollowed=[(u["joint"], u["mm"]) for u in (o["result"] or {}).get("unfollowed", [])][:3], feet_moved_mm=[round(B.mm(P1[S.idx[k]], P0[S.idx[k]]), 2) for k in PINJ])
    scene(); ref = do_drag(10, False); out["no_hold"] = stats(ref)
    scene(); [C.holds.__setitem__(jn, dict(method="HOLDER", sig=None, blend=0)) for jn in PINJ]; V57.apply_all(C, 4, 1); B.at(10)
    o = do_drag(10, False); out["holder_muted_during_drag"] = stats(o); out["first_step_mm_max_joint_with_holder_vs_without"] = (round(float(o["first_step_mm"].max()), 2), round(float(ref["first_step_mm"].max()), 2))
    out["holders_muted_after_end"] = [c.mute for pb in R.ob.pose.bones for c in pb.constraints if c.name.startswith("Puppet Hold")]
    out["hold_state_after_drag"] = {jn: V57.hold_state(C, jn) for jn in PINJ}
    scene(); [C.holds.__setitem__(jn, dict(method="HOLDER", sig=None, blend=0)) for jn in PINJ]; V57.apply_all(C, 4, 1); B.at(10); _m = V57.mute_holders; V57.mute_holders = lambda core, on: 0
    o = do_drag(10, False); V57.mute_holders = _m; out["holder_NOT_muted_during_drag"] = stats(o)
    # release shows what Refresh shows (auto key on: the drag keys the FK pose at frame 10)
    scene(); [C.holds.__setitem__(jn, dict(method="HOLDER", sig=None, blend=0)) for jn in PINJ]; V57.apply_all(C, 4, 1); B.autokey(True); do_drag(10, True); B.autokey(False)
    B.at(10); Prel = r5.rigP_world(); V57.apply_all(C, 4, 1); B.at(10); Pref2 = r5.rigP_world()
    out["release_vs_after_refresh_max_joint_mm"] = round(float(np.linalg.norm(Prel - Pref2, axis=1).max()) * 1e3, 3); out["state_after_refresh"] = {jn: V57.hold_state(C, jn) for jn in PINJ}
    res["c"] = out; B.log(TAG, "c", out)
if "e" in PART:
    out = {}; scene(); anim = B.series(FR)
    C.refresh_offers(); info = C.offers[PINJ[0]]["info"]; out["classify"] = dict(chain=info["chain"], recommend=info["recommend"], kind=info["kind"], blocked=info["blocked"])
    MID = [S.idx[n] for n in (["t04", "t06", "t09", "t11"] if TUBE else [S.names[S.parent[j0]]])]
    ser = {}
    for m in ("BAKE", "HOLDER"):
        scene(); C.holds = {jn: dict(method=m, sig=None, blend=0) for jn in PINJ}; V57.apply_all(C, 4, 1); ser[m] = B.series(FR)
    out["in_range_difference_holder_vs_bake_per_frame"] = {str(f): dict(all_joints_mm=round(float(np.linalg.norm(ser["HOLDER"][f] - ser["BAKE"][f], axis=1).max()) * 1e3, 1), middle_joints_mm=round(float(np.linalg.norm(ser["HOLDER"][f][MID] - ser["BAKE"][f][MID], axis=1).max()) * 1e3, 1)) for f in range(a, b + 1)}
    out["holder_vs_bake_max_all_mm"] = max(v["all_joints_mm"] for v in out["in_range_difference_holder_vs_bake_per_frame"].values()); out["holder_vs_bake_max_middle_mm"] = max(v["middle_joints_mm"] for v in out["in_range_difference_holder_vs_bake_per_frame"].values())
    out["bake_vs_animation_max_mm"] = round(max(float(np.linalg.norm(ser["BAKE"][f] - anim[f], axis=1).max()) for f in range(a, b + 1)) * 1e3, 1)
    res["e"] = out; B.log(TAG, "e", out)
if "f" in PART:
    out = dict(seeds=[]); mm_ = ["HOLDER", "BAKE"] if not TUBE else ["HOLDER", "BAKE"]
    for seed in range(SEEDS):
        rng = random.Random(seed); scene(); pre = B.curves(full=True); pre_cons = cons_state(); mine = set(); log = []
        ctrl = [c for c in R.pb.keys() if any(('pose.bones["%s"].' % c) in k for k in B.curves())][:6] or [body]
        for step_ in range(8):
            op = rng.choice(["hold", "hold", "edit", "refresh", "change", "goback"]); jn = rng.choice(PINJ); log.append(op)
            try:
                if op == "hold" and jn not in C.holds: C.holds[jn] = dict(method=rng.choice(mm_), sig=None, blend=0); V57.apply_all(C, 4, 1)
                elif op == "edit":
                    c = rng.choice(ctrl); f = rng.randint(2, 38); pbn = R.pb[c]; B.at(f); pbn.location[0] += 0.01 * rng.random(); pbn.keyframe_insert("location", index=0, frame=f); mine.add(('pose.bones["%s"].location|0' % c, f))
                elif op == "refresh" and jn in C.holds: V57.apply_all(C, 4, 1)
                elif op == "change" and jn in C.holds: C.holds.pop(jn); C.holds[jn] = dict(method=rng.choice(mm_), sig=None, blend=0); V57.apply_all(C, 4, 1)
                elif op == "goback": C.holds.pop(jn, None); V57.apply_all(C, 4, 1)
            except Exception as e: log.append("ERR " + repr(e)[:120])
        C.holds = {}; rep = V57.apply_all(C, 4, 1); post = B.curves(full=True)
        missing = []; extra = []
        for k in set(pre) | set(post):
            p0 = {x[0]: x for x in pre.get(k, [])}; p1 = {x[0]: x for x in post.get(k, [])}
            for fr_, v in p0.items():
                if fr_ not in p1 or abs(p1[fr_][1] - v[1]) > 1e-5: missing.append((k, fr_))
            for fr_ in p1:
                if fr_ not in p0 and (k, int(fr_)) not in mine: extra.append((k, fr_))
        changed_mine = [(k, f) for k, f in mine]
        out["seeds"].append(dict(seed=seed, ops=log, original_keys_lost_or_changed=len(missing), unexpected_extra_keys=len(extra), examples=(missing + extra)[:3], constraints_objects_collections_actions_equal=cons_state() == pre_cons, kept_listed=rep["removed"].get("kept_edited"), animator_keys=len(mine)))
    out["all_clean"] = all(s_["original_keys_lost_or_changed"] == 0 and s_["unexpected_extra_keys"] == 0 and s_["constraints_objects_collections_actions_equal"] for s_ in out["seeds"])
    res["f"] = out; B.log(TAG, "f", out)
B.dump("t12_hold_%s_%s.json" % (KIND, TAG), res); print("DONE", TAG)
