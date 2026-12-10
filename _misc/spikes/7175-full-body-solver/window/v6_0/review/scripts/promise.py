"""REVIEW v6.0 item 1: the promise with the default Layer method on a prepared scene. -- <tentacle|steps> <out> [mode=main|playback]
main: entry, holds whole / quarter, pops vs the animation's own step, repeat write-down, one pose inside a contact and one outside (timing, key poses before / after),
removal of every contact (what differs in the animator's action, what the key frames look like afterwards), blend type, track, save + reload orphans.
playback: the scene as saved, with the tool entered, vs the same with the add-on unregistered and its properties removed."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, json, math, time, numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT = A[0], A[1]; OPT = dict(a.split("=", 1) for a in A[2:] if "=" in a); MODE = OPT.get("mode", "main")
t0 = time.perf_counter(); G = rv.init(KIND, OUT, tool=False); C, R, S, E, V60, LAY, B = G["C"], G["R"], G["S"], G["E"], G["V60"], G["LAY"], G["B"]
RES = dict(scene=KIND, mode=MODE); sc = rv.sc(); FR = list(range(sc.frame_start, sc.frame_end + 1)); FQ = sorted(FR + [f + s for f in FR[:-1] for s in (0.25, 0.5, 0.75)])
d_file = rv.adump(); l_file = rv.ldump(); RES["file_layer"] = rv.layer_state(); RES["file_counts"] = rv.count_types(d_file)
t = time.perf_counter(); rv.enter(); RES["entry_s"] = round(time.perf_counter() - t, 3)
RES["entry_changed_animator_values"] = len(rv.adiff(d_file, rv.adump())); RES["entry_changed_layer_values"] = rv.ldiff(l_file, rv.ldump()); RES["entry_rebuild_report"] = getattr(E, "last_enter_rebuild", None) and {k: v for k, v in E.last_enter_rebuild.items() if k in ("ms", "scope")}
cons = E.holding(); RES["contacts"] = [(c["jn"], c["kind"], c["a"], c["b"], c["e"]) for c in cons]
RES["loose_on_entry"] = {str(k): v for k, v in E.loose.items()}
if MODE == "playback":
    V1 = rv.series(FQ); rv.strip_addon(); V2 = rv.series(FQ)
    RES["playback_without_addon_max_mm"] = round(max(float(np.linalg.norm(V1[f] - V2[f], axis=1).max()) * 1e3 for f in FQ), 5)
    rv.dumpj("promise_%s_playback.json" % KIND, RES); rv.log("PROMISE DONE", json.dumps(RES, default=str)[:3000]); raise SystemExit
tr = LAY.layer_parts(C)[0]


def holds(tag):
    out = {}
    for c in E.holding():
        if c["kind"] != "loc": continue
        w, f = rv.joint_hold(c, list(range(c["a"], c["e"] + 1))); wq, fq = rv.joint_hold(c, rv.held_frames(c))
        out["%s %d-%s" % (c["jn"].split(":")[-1], c["a"], c["b"])] = dict(whole=w, at=f, quarter=wq, qat=fq)
    RES["holds_" + tag] = out; return out


def keyframes():
    ks = set()
    for (dp, i), d in rv.adump().items():
        if dp.startswith("pose.bones") and '["contact' not in dp and '["lock_' not in dp: ks |= {f for f in d}
    return sorted(ks)


def pops(Vh, Vr):
    out = {}
    for c in E.holding():
        a, b = c["a"], c["b"]
        def step(V, f): return np.linalg.norm(V[f] - V[f - 1], axis=1) * 1e3
        pin = max([float(np.abs(step(Vh, f) - step(Vr, f)).max()) for f in (a, a + 1) if f - 1 in Vh and f in Vh] or [0.0])
        pout = max([float(np.abs(step(Vh, f) - step(Vr, f)).max()) for f in ((b, b + 1) if b else ()) if f - 1 in Vh and f in Vh] or [0.0])
        j = rv.jidx(c["jn"]); own_out = float(np.linalg.norm(Vh[b][j] - Vh[b - 1][j]) * 1e3) if b and b in Vh else None
        out["%s %d-%s" % (c["jn"].split(":")[-1], a, b)] = dict(pop_in_vs_anim=round(pin, 2), pop_out_vs_anim=round(pout, 2), joint_step_into_off_frame=round(own_out, 2) if own_out is not None else None)
    return out


holds("file")
Vh = rv.series(FR); tr.mute = True; R.vl.update(); Vr = rv.series(FR); tr.mute = False; R.vl.update()
RES["pops_file"] = pops(Vh, Vr)
# ---- repeat write-down: Rebuild all twice
d0 = rv.adump(); l0 = rv.ldump(); t = time.perf_counter(); V60.rebuild_all(C); RES["rebuild1_s"] = round(time.perf_counter() - t, 2)
d1 = rv.adump(); l1 = rv.ldump(); t = time.perf_counter(); V60.rebuild_all(C); RES["rebuild2_s"] = round(time.perf_counter() - t, 2); d2 = rv.adump(); l2 = rv.ldump()
RES["rebuild1_vs_file"] = dict(animator=len(rv.adiff(d0, d1)), layer=rv.ldiff(l0, l1)); RES["rebuild2_vs_rebuild1"] = dict(animator=len(rv.adiff(d1, d2)), layer=rv.ldiff(l1, l2))
holds("after_rebuild")
# ---- the hands-on: Auto key on, a pose inside a contact
rv.autokey(True)
if KIND == "tentacle": FIN, JIN, DIN, FOUT, JOUT = 28, "t08", (0.0, 0.0, 0.03), 50, "t06"
else:
    FIN = 8; JIN = next(n for n in S.names if n.endswith("Spine1")) if any(n.endswith("Spine1") for n in S.names) else S.names[1]; DIN = tuple(np.array(R.fwd) * 0.03); FOUT = 27; JOUT = next(n for n in S.names if n.endswith("LeftHand"))
KF = keyframes(); RES["animator_key_frames"] = KF
def vis_at(frames): return {f: (rv.at(f) or rv.Pw()) for f in frames}
before = vis_at(KF); rv.at(FIN); pre = rv.Pw()
res, dt = rv.drag(JIN, DIN); RES["pose_inside"] = dict(frame=FIN, joint=JIN, finish_incl_writedown_s=round(dt, 2), report_ms=round((C.contact_report or {}).get("ms", 0), 0), scope=(C.contact_report or {}).get("scope"))
rv.at(FIN); post = rv.Pw()
after = vis_at(KF); ch = {f: round(float(np.linalg.norm(after[f] - before[f], axis=1).max()) * 1e3, 2) for f in KF if f != FIN}
RES["pose_inside"]["other_key_poses_changed_mm"] = {f: v for f, v in ch.items() if v > 0.1}; RES["pose_inside"]["worst_other_key_pose_mm"] = max(ch.values() or [0])
holds("after_pose_inside")
before = vis_at(KF); rv.at(FOUT); res, dt = rv.drag(JOUT, (0.0, 0.0, 0.03)); RES["pose_outside"] = dict(frame=FOUT, joint=JOUT, finish_incl_writedown_s=round(dt, 2), scope=(C.contact_report or {}).get("scope"))
after = vis_at(KF); ch = {f: round(float(np.linalg.norm(after[f] - before[f], axis=1).max()) * 1e3, 2) for f in KF if f != FOUT}; RES["pose_outside"]["worst_other_key_pose_mm"] = max(ch.values() or [0])
RES["counts_after_session"] = rv.count_types(); RES["generated_in_animator_action"] = RES["counts_after_session"].get("GENERATED", 0)
# ---- remove every contact (the list's delete buttons), one after the other
KF = keyframes(); seen = vis_at(KF); d_pre = rv.adump(); Vh_pre = rv.series(FQ)
t = time.perf_counter(); n = 0
while E.holding():
    c = E.holding()[0]; V60.delete_contact(C, c); n += 1
    if n > 20: break
RES["removal_s"] = round(time.perf_counter() - t, 2); RES["layer_after_removal"] = rv.layer_state()
d_post = rv.adump(); rows = rv.adiff(d_pre, d_post)
RES["removal_animator_rows"] = dict(n=len(rows), non_contact=[r for r in rows if '["contact' not in r[1] and '["lock_' not in r[1]][:10])
rows_f = rv.adiff(d_file, d_post); RES["after_removal_vs_file"] = dict(n=len(rows_f), by_kind={k: sum(1 for r in rows_f if r[0] == k) for k in ("ADDED", "REMOVED", "VALUE", "HANDLE")})
after = vis_at(KF); kp = {f: round(float(np.linalg.norm(after[f] - seen[f], axis=1).max()) * 1e3, 1) for f in KF}
RES["key_poses_after_removal_vs_seen_mm"] = kp
# a frame the animator keyed while the layer was there: raw key + nothing below
# ---- save + reload: orphans
sp = os.path.join(os.environ["TEMP"], "after_removal.blend"); bpy.ops.wm.save_as_mainfile(filepath=sp, copy=True)
with bpy.data.libraries.load(sp) as (df, dt_): names = list(df.actions)
RES["saved_actions"] = names
rv.dumpj("promise_%s.json" % KIND, RES); rv.log("PROMISE DONE", json.dumps(RES, default=str)[:6000])
