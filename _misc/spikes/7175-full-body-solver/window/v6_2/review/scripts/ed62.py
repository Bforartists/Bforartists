"""REVIEW v6.2 (A.1, A.2, A.3): ONE normal-mode edit of a held-limb control inside a contact, as the animator makes it; what moves after the key, how far, and the pops around it.
args (after --): out kind ctrl frame deg axis how
  kind: tentacle | steps | blind_plain | blind_rigify      how: autokey (that bone's loc/rot/scale keyed) | whole (every control keyed, I key on all) | ikey_sel (the rotated bone only, I key)
env PUPPET_CODE = code under test; PUPPET_RV62_RULE (patched code only) = a | b | c | d
Raw: <out>/ed.json"""
import sys, os, json, math, time, random
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/tests/p62"))
import h62
from h62 import *
import puppet_v62_edit as EDIT

OUT, KIND, CTRL, F, DEG, AXIS, HOW = A[0], A[1], A[2], float(A[3]), float(A[4]), A[5], A[6]
open_scene(KIND, OUT); rv.autokey(False); f = int(F)
S_ = R().S; RES_ = dict(kind=KIND, ctrl=CTRL, frame=f, deg=DEG, axis=AXIS, how=HOW, rule=os.environ.get("PUPPET_RV62_RULE", "delivered"), code=rv.CODE)
items = R().plan(C().mode); jn = [it[2] for it in items if it[0] == CTRL]; jn = jn[0] if jn else None
RES_["joint"] = jn
if jn not in S_.idx: jn = None
je = S_.idx[jn] if jn else None
desc = set()
if je is not None:
    for i in range(S_.N):
        k = int(S_.parent[i])
        while k >= 0:
            if k == je: desc.add(i); break
            k = int(S_.parent[k])
body = [i for i in range(S_.N) if i not in desc]
RES_["n_distal"] = len(desc); RES_["distal"] = [S_.names[i] for i in sorted(desc)]
held = [(c["jn"], c["a"], c["e"]) for c in cons()]; RES_["contacts"] = held
RES_["inside"] = any(a <= f <= e for _, a, e in held)


def split(Pa, Pb):
    d = np.linalg.norm(Pa - Pb, axis=1) * 1e3
    bd = [(round(float(d[i]), 2), S_.names[i]) for i in body]; bd.sort(reverse=True)
    dd = [(round(float(d[i]), 2), S_.names[i]) for i in desc]; dd.sort(reverse=True)
    return dict(all=round(float(d.max()), 2), body=bd[0][0] if bd else 0.0, body_top=bd[:4], body_n_over_1mm=sum(1 for x, _ in bd if x > 1.0), distal=dd[0][0] if dd else 0.0, distal_top=dd[:2], root=round(float(d[0]), 2))


rv.enter(); tick(2)
ts = [f - 4 + k * 0.25 for k in range(33)]
SER0 = [pose_at(t) for t in ts]
rv.leave(); tick(2); rv.at(f); tick(2)
P_seen = rv.Pw().copy(); err_seen = contact_err(f)
ax = dict(x=(1, 0, 0), y=(0, 1, 0), z=(0, 0, 1))[AXIS]
rv.rot_ctrl(CTRL, ax, DEG); P_rot = rv.Pw().copy(); ch_rot = R().channel_value(CTRL).copy(); err_rot = contact_err(f)
if HOW in ("autokey", "ikey_sel"): rv.key_bone(CTRL, f)
elif HOW == "whole": rv.key_all(f)
R().vl.update(); P_key = rv.Pw().copy(); A_key = rv.adump()
t0 = time.perf_counter(); tick(1); dt1 = (time.perf_counter() - t0) * 1e3; P_t1 = rv.Pw().copy(); tick(1); P_t2 = rv.Pw().copy()
ch2 = R().channel_value(CTRL)
RES_["after_key"] = dict(key_changes_display_mm=dmax(P_key, P_rot), first_tick_ms=round(dt1, 1), moved_after_key=split(P_t2, P_rot), moved_vs_seen_before_edit=split(P_t2, P_seen),
                         second_tick_extra_mm=dmax(P_t2, P_t1), ctrl_value_diff=float(np.abs(ch2 - ch_rot).max()), contact_err_seen=err_seen, contact_err_at_release=err_rot, contact_err_after=contact_err(f),
                         explicit=sorted([list(map(str, k)) for k in EDIT.X["active"]]), breaks=dict(LIVE.S["breaks"]), line=LIVE.overlay_line(C())[0])
rv.log("AFTER", json.dumps(RES_["after_key"], default=str))
RES_["ctrl_key_frames"] = sorted({x for (cc, _, _), d in (EDIT.X["keysnap"] or {}).items() if cc == CTRL for x in d})
RES_["pre"] = {str(k): v for k, v in (EDIT.X.get("pre", {}).get((CTRL, float(f))) or {}).items()} if "pre" in EDIT.X else None
# same pose on every visit (the window around the edit, three orders, both modes)
fr = ts; rs = random.Random(7)
V1 = scrub_poses(fr); rv.enter(); tick(2); V2 = scrub_poses(list(reversed(fr))); V3 = scrub_poses(rs.sample(fr, len(fr))); rv.leave(); tick(2)
RES_["repeat_mm"] = max(max(dmax(V1[t], V2[t]), dmax(V1[t], V3[t])) for t in fr)
SER1 = [V1[t] for t in ts]
SERR = [raw_at(t) for t in ts]   # the animator's keys alone (after the edit), the live solve off
pops = {}
for nm, k in (("whole", 4), ("half", 2), ("quarter", 1)):
    L0 = SER0[::k]; L1 = SER1[::k]; T = ts[::k]; LR = SERR[::k]
    pops.setdefault(nm, {})["jerk_raw_after_edit"] = jerk(LR)
    steps1 = [(dmax(L1[i], L1[i + 1]), T[i]) for i in range(len(L1) - 1)]; steps0 = [(dmax(L0[i], L0[i + 1]), T[i]) for i in range(len(L0) - 1)]
    pops[nm].update(jerk_before=jerk(L0), jerk_after=jerk(L1), max_step_before=max(steps0)[0], max_step_after=max(steps1), worst_step_increase=max((round(steps1[i][0] - steps0[i][0], 2), T[i]) for i in range(len(steps1))))
RES_["pops"] = pops
RES_["changed_vs_before_by_time"] = {str(t): split(V1[t], SER0[i])["all"] for i, t in enumerate(ts) if abs(t * 2 - round(t * 2)) < 1e-9}
RES_["contact_err_after_by_frame"] = {str(t): (rv.at(t), tick(0), contact_err(t))[2] for t in ts if abs(t - round(t)) < 1e-9}
ch, added = action_rows_changed(A_key); RES_["animator_rows_changed"] = len(ch); RES_["rows_added"] = len(added)
# cost of the first and second visit of the window after the edit (cache cleared by a fresh read)
LIVE.S["dirty"] = True; tick(1); c1 = []; c2 = []
for t in ts:
    rv.at(t); c1.append(LIVE.S["last_ms"])
for t in ts:
    rv.at(t); c2.append(LIVE.S["last_ms"])
RES_["cost_ms"] = dict(first_mean=round(float(np.mean(c1)), 1), first_max=round(float(np.max(c1)), 1), second_mean=round(float(np.mean(c2)), 2))
json.dump(RES_, open(os.path.join(OUT, "ed.json"), "w"), indent=1, default=str)
rv.log("DONE", json.dumps({k: RES_[k] for k in ("repeat_mm", "animator_rows_changed", "cost_ms")}))
