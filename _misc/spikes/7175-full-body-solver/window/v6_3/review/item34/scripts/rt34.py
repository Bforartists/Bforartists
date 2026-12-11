"""V62 copy of the review script rt61.py (round trips puppet / normal mode) with the V62 measures added (bone-level spring-back, explicit record, message); REVIEW v6.1, round trips puppet / normal mode in Live (and with a bake). -- <out> <kind> <scenario> [seed]
kind: tentacle | steps.  scenario: inside | outside | first | multi | baked | stale | random
Every scrub visits every quarter frame; each visit is logged with the 'key version' (bumped whenever keys change). Measured:
 - repeat: the same frame shown twice with the same keys (any order, any mode) -> largest difference (must be ~0)
 - hold: contact joint vs its plant over the held frames (Live)
 - free: frames outside every contact vs the animator's raw keys (live off) (must be 0)
 - jump_after_key: what the bone / body shows right after the animator's own rotate, vs after the key and the 0.2 s tick (the handler's re-solve)
The final state is saved (out/final_<scenario>.blend) so that rt61_ref.py can evaluate it in a fresh process."""
import sys, os, json, math, time, random
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/item34/scripts"))  # V62: the review harness (rv.py) is reused from review/scripts
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND, SCN = A[0], A[1], A[2]; SEED = int(A[3]) if len(A) > 3 else 1
G = rv.init(KIND, OUT); C, R, S, V60, LAY, PW = G["C"], G["R"], G["S"], G["V60"], G["LAY"], G["PW"]
import puppet_v61_live as LIVE, puppet_v62_edit as EDIT  # V62 (item 1)
rs = random.Random(SEED)
sc = bpy.context.scene; FR = [f / 4 for f in range(sc.frame_start * 4, sc.frame_end * 4 + 1)]
VER = [0]; VIS = {}; LOG = []; res = dict(kind=KIND, scenario=SCN, seed=SEED, steps=[])
def cons(): return C.contacts.holding()
def bump(): VER[0] += 1
def tick(n=1):
    for _ in range(n): PW.tool_sync()
def scrub(label, order=None, mode=""):
    fr = list(order or FR); worst = (0.0, None)
    for f in fr:
        rv.at(f); tick(0); P = rv.Pw().copy(); k = (VER[0], f)
        if k in VIS:
            d = float(np.linalg.norm(VIS[k][0] - P, axis=1).max() * 1e3)
            if d > worst[0]: worst = (d, f, VIS[k][1])
        else: VIS[k] = (P, label)
    return worst
def raw_pose(f):
    """the animator's own keys at f: the live solve switched off, the channels it wrote over given back"""
    LIVE.S["on"] = False; LIVE.undo_writes(C); rv.at(f); P = rv.Pw().copy(); LIVE.S["on"] = True; rv.at(f); return P
def holds(label):
    out = {}; bad = 0.0
    for c in cons():
        j = rv.jidx(c["jn"]); pl = C.contacts.plants.get(c.key())
        if pl is None: continue
        plw = R.to_world(pl["loc"]); w = 0.0
        for f in rv.held_frames(c):
            k = (VER[0], f)
            P = VIS[k][0] if k in VIS else (rv.at(f) or rv.Pw())
            if c["kind"] == "loc": w = max(w, float(np.linalg.norm(P[j] - plw) * 1e3))
        out["%s %d-%d" % (c["jn"].split(":")[-1], c["a"], c["e"])] = round(w, 3); bad = max(bad, w)
    return out, bad
def free_check():
    held = set()
    for c in cons():
        for f in FR:
            if c["a"] <= f <= c["e"] + 1: held.add(f)
    fr = [f for f in FR if f not in held][::3]; w = (0.0, None)
    for f in fr:
        Pr = raw_pose(f); Pl = VIS.get((VER[0], f), (None,))[0]
        if Pl is None: rv.at(f); Pl = rv.Pw()
        d = float(np.linalg.norm(Pr - Pl, axis=1).max() * 1e3)
        if d > w[0]: w = (d, f)
    return w
def chain_ctrl(c, up=2):
    """a control of the held chain: the bone `up` parents above the contact joint's bone, if it is a control"""
    ctrls = [it[0] for it in R.plan(C.mode)]; b = R.pb.get(V60.joint_bone(R, c["jn"])) if V60.joint_bone(R, c["jn"]) else None
    for _ in range(up):
        if b is not None and b.parent is not None: b = b.parent
    if b is not None and b.name in ctrls: return b.name
    return [x for x in ctrls if x != ctrls[0]][len(ctrls) // 3]
def other_ctrl():
    ctrls = [it[0] for it in R.plan(C.mode)]; return ctrls[-1]
def note(**k): res["steps"].append(k); rv.log("STEP", SCN, json.dumps(k, default=str))
def puppet_drag(f, jn=None, mag=0.05):
    rv.enter(); rv.autokey(True); rv.at(f); tick()
    jn = jn or S.names[S.N // 2]; v = np.array([rs.uniform(-1, 1), rs.uniform(-1, 1), rs.uniform(-0.5, 0.5)]); v = v / np.linalg.norm(v) * mag * R.height_world
    t0 = time.perf_counter(); rv.drag(jn, v, ak=True); dt = time.perf_counter() - t0; bump(); tick(2)
    note(step="puppet drag", frame=f, joint=jn, s=round(dt, 2), state=LIVE.S["state"], scrub_puppet=scrub("puppet after drag"))
def tail(ctrl): return np.array(rv.arm().matrix_world @ R.pb[ctrl].tail)  # V62 (item 1)
def contact_err(f):  # V62 (item 1): worst distance (mm) of a held joint from its plant on this frame
    w = 0.0
    for c in cons():
        if c["kind"] == "loc" and c["a"] <= f <= c["e"]:
            pl = C.contacts.plants.get(c.key())
            if pl is not None: w = max(w, float(np.linalg.norm(rv.Pw()[rv.jidx(c["jn"])] - R.to_world(pl["loc"])) * 1e3))
    return round(w, 3)
def normal_key(f, ctrl, deg, axis=(1, 0, 0), how="autokey"):
    rv.leave(); rv.at(f); tick(); P_seen = rv.Pw().copy(); rv.rot_ctrl(ctrl, axis, deg); P_rot = rv.Pw().copy(); CH_ROT = R.channel_value(ctrl).copy(); TAIL_ROT = tail(ctrl)  # V62 (item 1)
    dirty0 = LIVE.S["dirty"]
    if how == "autokey": rv.key_bone(ctrl, f)
    else: rv.key_all(f)
    R.vl.update(); dirty1 = LIVE.S["dirty"]; P_key = rv.Pw().copy(); bump()
    tick(); P_tick = rv.Pw().copy(); tick(); P_tick2 = rv.Pw().copy()
    pb = R.pb[ctrl];
    d = lambda a, b: round(float(np.linalg.norm(a - b, axis=1).max() * 1e3), 3)
    ctrl_diff = float(np.abs(R.channel_value(ctrl) - CH_ROT).max()); tail_after = tail(ctrl); tail_spring = round(float(np.linalg.norm(tail_after - TAIL_ROT) * 1e3), 3)  # V62 (item 1)
    cerr = contact_err(f); active_ = (ctrl, float(f)) in EDIT.X["active"]; brk = dict(LIVE.S["breaks"]); line = LIVE.overlay_line(C)[0]  # V62 (item 1)
    inside = any(c["a"] <= f <= c["e"] for c in cons())
    note(step="normal key", how=how, frame=f, ctrl=ctrl, deg=deg, inside_contact=inside, handler_flagged_dirty=bool(dirty1 and not dirty0) or dirty1,
         rotate_moved=d(P_rot, P_seen), right_after_key_vs_rotated=d(P_key, P_rot), after_tick_vs_rotated=d(P_tick, P_rot), second_tick_vs_first=d(P_tick2, P_tick), state=LIVE.S["state"],
         ctrl_value_diff=round(ctrl_diff, 9), bone_tail_springback_mm=tail_spring, explicit_active=active_, contact_err_mm=cerr, breaks=brk, line=line, scrub_normal=scrub("normal after key", mode="normal"))  # V62 (item 1)
    return P_rot, P_tick
def reenter_and_scrub(label):
    rv.enter(); tick(2); w1 = scrub(label + " puppet fwd"); w2 = scrub(label + " puppet back", list(reversed(FR))); rv.leave(); tick(); w3 = scrub(label + " normal random", rs.sample(FR, len(FR)))
    hd, hb = holds(label); fr = free_check()
    note(step="re-enter + scrub", label=label, repeat_fwd=w1, repeat_back=w2, repeat_normal_random=w3, holds=hd, hold_worst=round(hb, 3), free_vs_raw=fr, state=LIVE.S["state"])
# ------------------------------------------------------------------------------------------------------------------------------------------------------
if os.environ.get("RT_PRE"):   # RV63: contacts made with the new pie entries first (End contact here, Key contact here, End again)
    c_ = cons()[0]; a_ = c_["a"]; rv.autokey(False); rv.at(a_ + 4); note(step="pre End", msg=C.pie_do(c_["jn"], "END_CONTACT"))
    e_ = max(c["e"] for c in cons()) + 4; rv.at(e_); note(step="pre Key", msg=C.pie_do(c_["jn"], "KEY_CONTACT_LOC")); rv.at(e_ + 3); note(step="pre End2", msg=C.pie_do(c_["jn"], "END_CONTACT")); bump(); tick(2)
cs = cons(); c0 = cs[0]; a, e = c0["a"], c0["e"]; mid = (a + e) // 2
res["contacts"] = [(c["jn"], c["kind"], c["a"], c["e"]) for c in cs]
note(step="start", state=LIVE.S["state"], scrub=scrub("start"))
ctrl = chain_ctrl(c0); res["ctrl"] = ctrl
if SCN == "inside":
    puppet_drag(mid); normal_key(mid, ctrl, 15); reenter_and_scrub("A")
elif SCN == "outside":
    fo = min(sc.frame_end - 2, max(c["e"] for c in cs) + 6); puppet_drag(fo); normal_key(fo, ctrl, 15); reenter_and_scrub("A")
elif SCN == "first":
    puppet_drag(mid); normal_key(a, ctrl, 10); reenter_and_scrub("A")
elif SCN == "wholepose":
    puppet_drag(mid); normal_key(mid, ctrl, 15, how="whole"); reenter_and_scrub("A"); normal_key(mid, ctrl, 0.0, how="whole"); reenter_and_scrub("B")
elif SCN == "multi":
    for k in range(3):
        f1 = rs.randint(a, e); puppet_drag(f1); reenter_and_scrub("P%d" % k)
        f2 = rs.choice([rs.randint(a, e), rs.randint(sc.frame_start, sc.frame_end)]); normal_key(f2, rs.choice([ctrl, other_ctrl()]), rs.uniform(-15, 15)); reenter_and_scrub("N%d" % k)
elif SCN in ("baked", "stale"):
    puppet_drag(mid); t0 = time.perf_counter(); ok, b = LIVE.bake_blocking(C); bump(); tick(2)
    note(step="bake", s=round(time.perf_counter() - t0, 2), state=LIVE.S["state"], layer=rv.layer_state())
    reenter_and_scrub("baked")
    if SCN == "stale":
        normal_key(mid, ctrl, 15); reenter_and_scrub("after key (stale)")
        fl = e - 1; normal_key(fl, ctrl, 8); reenter_and_scrub("after key near end (stale)")
    else:
        # key in normal mode while the bake is up to date: Blender keys relative to the layer (NLA remap); then the state turns stale, layer muted, Live
        fl = e - 1; P_rot, P_tick = normal_key(fl, ctrl, 8); reenter_and_scrub("after key under bake")
        rv.at(fl); res["keyed_under_bake_shown_now_vs_rotated_mm"] = round(float(np.linalg.norm(rv.Pw() - P_rot, axis=1).max() * 1e3), 3)
elif SCN == "random":
    for k in range(6):
        r = rs.random(); f = rs.randint(sc.frame_start, sc.frame_end)
        if r < 0.4: puppet_drag(f)
        elif r < 0.8: normal_key(f, rs.choice([ctrl, other_ctrl()]), rs.uniform(-12, 12), how=rs.choice(["autokey", "autokey", "whole"]))
        else: ok, b = LIVE.bake_blocking(C); bump(); tick(2); note(step="bake", state=LIVE.S["state"])
        reenter_and_scrub("R%d" % k)
# summary
rep = [s for s in res["steps"] if s["step"] == "re-enter + scrub"]
res["worst_repeat_mm"] = max([max(s["repeat_fwd"][0], s["repeat_back"][0], s["repeat_normal_random"][0]) for s in rep] or [0])
res["worst_hold_mm"] = max([s["hold_worst"] for s in rep] or [0]); res["worst_free_vs_raw_mm"] = max([s["free_vs_raw"][0] for s in rep] or [0])
nk = [s for s in res["steps"] if s["step"] == "normal key"]
res["worst_jump_after_key_mm"] = max([s["after_tick_vs_rotated"] for s in nk] or [0])
res["worst_ctrl_value_diff"] = max([s["ctrl_value_diff"] for s in nk] or [0]); res["worst_bone_tail_springback_mm"] = max([s["bone_tail_springback_mm"] for s in nk] or [0])  # V62 (item 1)
rv.at(sc.frame_start); rv.leave(); tick()
# keep the final state for the fresh-process reference: the visited poses of the last key version
fin = {str(f): VIS[(VER[0], f)][0].tolist() for f in FR if (VER[0], f) in VIS}
json.dump(fin, open(os.path.join(OUT, "final_poses_%s.json" % SCN), "w"))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "final_%s.blend" % SCN), copy=True)
rv.log("RT61", json.dumps({k: res[k] for k in ("kind", "scenario", "ctrl", "contacts", "worst_repeat_mm", "worst_hold_mm", "worst_free_vs_raw_mm", "worst_jump_after_key_mm", "worst_ctrl_value_diff", "worst_bone_tail_springback_mm")}, default=str))
rv.dumpj("rt61_%s.json" % SCN, res)
