"""Review 3 (bodymech): own copy of p2/bodymech/drive.py with extra checks. Nothing saved, writes only to review3/bodymech.
Run through the agent's wrapper:  bforartists.exe -b --factory-startup --disable-autoexec --python p2/bodymech/kw.py -- <abs path of this file> <key> <out.json> <cfg names comma separated>
Configs: the agent's (drive_configs.json) plus the reviewer's below. Modes per config: 'fix' (as drive.py: write, rewrite if stale, NIT residual
iterations) and 'lag' (one update per step: the residual measured after the update is added to the next step's write).
Extra checks per run: deform bone stretch (length vs rest, mm scaled), largest location written into each position control (mm scaled),
per-joint per-step errors for the worst joint, evaluated-vs-original pose bone heads, and an 'extra' pass (one more write + update) to see
whether a leftover is staleness."""
import bpy, sys, os, json, time, math
import numpy as np
P2 = r"C:\3D_Stuff\bfa_spikes\7175-full-body-solver\p2"; SP = os.path.dirname(P2); OUTD = os.path.join(P2, "review3", "bodymech")
sys.path.insert(0, P2); sys.path.insert(0, SP)
from rigio import open_rig, find_armature
from writer import build_skeleton, Writer, make_drag_gen
from skel import Pose
from solvers import M2DLS
from drags import STEPS
from mathutils import Matrix, Vector

a = sys.argv[sys.argv.index("--") + 1:]
key, out, cfg_names = a[0], a[1], a[2].split(",")
NIT = int(os.environ.get("BM_NIT", "1"))
DRAGS = os.environ.get("RV_DRAGS", "D1,D3,D5").split(",")
CONFIGS = json.load(open(os.path.join(P2, "bodymech", "drive_configs.json")))
SPINE_T = [["hips", "torso"], ["spine1", "tweak_spine.001"], ["spine2", "tweak_spine.002"], ["spine3", "tweak_spine.003"], ["neck", "neck"]]
CONFIGS.update({
    # reviewer configs: neck joint on the real 'neck' control instead of the guessed tweak_spine.004
    "rv_gain_neck": {"gain_spine": True, "ctrl": {"neck": "neck"}},
    "rv_gain_pos_neck": {"gain_spine": True, "ctrl": {"neck": "neck"}, "pos": [["hips", "torso"]]},
    "rv_gain_pos3_neck": {"gain_spine": True, "ctrl": {"neck": "neck"}, "pos": [["hips", "torso"], ["spine1", "hips"], ["spine3", "chest"]]},
    "rv_gain_pos5_neck": {"gain_spine": True, "ctrl": {"neck": "neck"}, "pos": [["hips", "torso"], ["spine1", "hips"], ["spine3", "chest"], ["head", "head"]]},
    # tweak controls (Rigify's own per-joint offset controls) place the spine joints; neck control places the neck joint
    "rv_gain_pos3t2_neck": {"gain_spine": True, "ctrl": {"neck": "neck"}, "pos": [["hips", "torso"], ["spine2", "tweak_spine.002"], ["spine3", "chest"]]},
    "rv_gain_pos2_neck": {"gain_spine": True, "ctrl": {"neck": "neck"}, "pos": [["hips", "torso"], ["spine3", "chest"]]},
    "rv_tweak_neck": {"gain_spine": True, "ctrl": {"neck": "neck"}, "pos": SPINE_T},
    "rv_tweak_plain_neck": {"ctrl": {"neck": "neck"}, "pos": SPINE_T},
})
for _k, _v in CONFIGS.items():
    if "pos" in _v: _v["pos"] = [tuple(x) for x in _v["pos"]]

res = dict(key=key, blender=bpy.app.version_string, NIT=NIT)
res["open"] = open_rig(key)
rig = find_armature(); pb = rig.pose.bones; bones = rig.data.bones; vl = bpy.context.view_layer
res["armature"] = rig.name
bpy.context.view_layer.objects.active = rig
run = json.load(open(os.environ.get("RV_RUN") or os.path.join(P2, "results", "run_%s.json" % key)))
res["run_json"] = os.environ.get("RV_RUN") or "results/run_%s.json" % key
final_bone = {j: tuple(v) for j, v in run["final"]["bone"].items()}
sw = run["switch_info"]
for limb, s in sw.items():
    if s.get("fk_value") is not None and "error" not in s: pb[s["bone"]][s["prop"]] = s["fk_value"]
rig.update_tag(); vl.update()
DEF = [b.name for b in bones if b.use_deform]
REST_LEN = {n: bones[n].length for n in DEF}

def reset_pose():
    for p in pb:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)
    vl.update()

def anc_ctrl(c, ctrls):
    b = bones[c].parent
    while b:
        if b.name in ctrls: return b.name
        b = b.parent
    return None

def run_cfg(cfg_name):
    cfg = CONFIGS[cfg_name]
    final_ctrl = dict(run["final"]["ctrl"]); translate = cfg.get("translate", run["final"]["translate"])
    for j, c in cfg.get("ctrl", {}).items(): final_ctrl[j] = c
    reset_pose()
    S, X = build_skeleton(rig, {j: final_bone[j] for j in final_bone}, final_ctrl, os.path.join(OUTD, "skel_%s_%s.json" % (key, cfg_name)))
    X["org"] = {j: S.org[i] for i, j in enumerate(S.names)}; X["org_hips"] = S.org[0]
    S.dof_joints = [i for i in S.dof_joints if S.names[i] not in X["locked"]]; S.total_dof -= 3 * len(X["locked"])
    Mw = X["Mw"]; Minv = np.linalg.inv(Mw); K = X["K"]
    POS = cfg.get("pos", [])

    def joint_arm(ji):
        b = S.org[ji]; h = np.array(pb[b].head)
        if S.names[ji] in X["locked"]: h = (h + np.array(pb[b].tail)) / 2
        return h

    def spine_override(W, pose):
        Rn = X["Rn"]; idx = S.idx
        A, B, C = pose.W[idx["hips"]], pose.W[idx["spine1"]], pose.W[idx["spine3"]]
        T = B @ A.T @ B
        for ctrl_, Wx in ((final_ctrl["hips"], T), (final_ctrl["spine1"], A), (final_ctrl["spine3"], C)):
            W.override[ctrl_] = (Rn.T @ Wx @ Rn @ W.R3[ctrl_], None)

    def stretch():
        """max |posed length - rest length| of deform bones, mm scaled; trunk (DEF-spine*) and all"""
        d = {n: abs(pb[n].length - REST_LEN[n]) * K * 1e3 for n in DEF}
        tr = {n: v for n, v in d.items() if n.startswith("DEF-spine")}
        return max(tr.values()), max(tr, key=tr.get), max(d.values()), max(d, key=d.get)

    def run_drag(dname, mode):
        reset_pose()
        pins, dj, tgs, dinfo = make_drag_gen(S, dname)
        W = Writer(rig, S, X, final_ctrl, translate)
        sol = M2DLS(S, vec=True, drag_clamp=0.10 * dinfo["drag_scale"]); pose = Pose(S)
        corr = {c: np.zeros(3) for _, c in POS}
        ctrls = [c for _, c in POS]; jof = {c: S.idx[j] for j, c in POS}
        E = dict(worst=[], feet=[], drag=[]); Ex = []; T = []; nup = []; jmax = {}; jser = {}
        st = dict(trunk=0.0, trunk_bone="", all=0.0, all_bone="")
        locmax = {c: 0.0 for c in ctrls}
        def residuals():
            r = {}
            for c in ctrls:
                ji = jof[c]; want = (Minv @ np.append(pose.P[ji] / K, 1.0))[:3]; r[c] = want - joint_arm(ji)
            return r
        def apply_res(r):
            for c in ctrls:
                an = anc_ctrl(c, ctrls); d = r[c] - (r[an] if an else 0.0)
                M = np.array(pb[c].matrix); Bm = np.array(pb[c].matrix_basis); base = M @ np.linalg.inv(Bm)
                dl = base[:3, :3].T @ d
                corr[c] = corr[c] + dl
                pb[c].location = Vector(tuple(np.array(pb[c].location) + dl))
        def errs():
            rd = {j: W.read_joint(j) for j in range(S.N) if "_end" not in S.names[j]}
            return rd, {S.names[j]: float(np.linalg.norm(rd[j] - pose.P[j]) * 1e3) for j in rd}
        for k in range(STEPS):
            t0 = time.perf_counter()
            pose = sol.solve(pose, pins, (dj, tgs[k]))
            def write_all():
                if cfg.get("gain_spine"): spine_override(W, pose)
                st_ = W.write(pose)
                # position controls: written base + accumulated correction. Controls the writer does not write (tweaks) get the correction only
                # (drive.py adds corr on top of the previous location there, which accumulates once per write: fixed here).
                for c in ctrls:
                    base_loc = np.array(pb[c].location) if c in W.written else np.zeros(3)
                    pb[c].location = Vector(tuple(base_loc + corr[c]))
                return st_
            def add_res():
                r = residuals()
                for c in ctrls:
                    an = anc_ctrl(c, ctrls); d = r[c] - (r[an] if an else 0.0)
                    M = np.array(pb[c].matrix); Bm = np.array(pb[c].matrix_basis); base = M @ np.linalg.inv(Bm)
                    corr[c] = corr[c] + base[:3, :3].T @ d
            stale = write_all()
            vl.update(); n = 1
            if mode == "fix2" and ctrls:
                apply_res(residuals()); vl.update(); n += 1
            if mode == "fix":
                if stale:
                    write_all(); vl.update(); n += 1
                if ctrls:
                    for it in range(NIT):
                        apply_res(residuals()); vl.update(); n += 1
            if mode == "full":
                # residual folded into each rewrite with fresh parents: write, update, (residual + rewrite, update) x NFULL
                for it in range(int(os.environ.get("RV_NFULL", "2"))):
                    if ctrls: add_res()
                    write_all(); vl.update(); n += 1
            T.append((time.perf_counter() - t0) * 1e3); nup.append(n)
            rd, e = errs()
            E["worst"].append(max(e.values()))
            E["feet"].append(max(np.linalg.norm(rd[j] - p) * 1e3 for j, p in pins if S.names[j].startswith(("foot", "toe"))))
            E["drag"].append(float(np.linalg.norm(rd[dj] - tgs[k]) * 1e3))
            for jn, v in e.items(): jmax[jn] = max(jmax.get(jn, 0.0), v); jser.setdefault(jn, []).append(v)
            s = stretch()
            if s[0] > st["trunk"]: st["trunk"], st["trunk_bone"] = s[0], s[1]
            if s[2] > st["all"]: st["all"], st["all_bone"] = s[2], s[3]
            for c in ctrls:
                # location written into the control, as an animator sees it (bone local), mm scaled
                locmax[c] = max(locmax[c], float(np.linalg.norm(np.array(pb[c].location)) * K * 1e3))
            if mode == "lag" and ctrls:
                # residual for the next step (no extra update now)
                r = residuals()
                for c in ctrls:
                    an = anc_ctrl(c, ctrls); d = r[c] - (r[an] if an else 0.0)
                    M = np.array(pb[c].matrix); Bm = np.array(pb[c].matrix_basis); base = M @ np.linalg.inv(Bm)
                    corr[c] = corr[c] + base[:3, :3].T @ d
            if os.environ.get("RV_EXTRA") == "1":
                # one more write + update with the now fresh parents: does the leftover go away?
                write_all(); vl.update(); _, e2 = errs(); Ex.append(max(e2.values()))
        wj = max(jmax, key=jmax.get); ks = int(np.argmax(jser[wj]))
        r = dict(cfg=cfg_name, drag=dname, mode=mode, updates_per_step=float(np.mean(nup)), step_ms_median=round(float(np.median(T)), 2),
                 worst_max=round(max(E["worst"]), 2), worst_mean=round(float(np.mean(E["worst"])), 2), feet_max=round(max(E["feet"]), 2),
                 drag_max=round(max(E["drag"]), 2), per_joint_max={k_: round(v, 2) for k_, v in sorted(jmax.items(), key=lambda x: -x[1])},
                 worst_joint=wj, worst_step=ks, stretch_mm=dict((k_, (round(v, 2) if isinstance(v, float) else v)) for k_, v in st.items()),
                 loc_written_max_mm={c: round(v, 1) for c, v in locmax.items()})
        if Ex: r["extra_write_worst_max"] = round(max(Ex), 2)
        if dname == "D3": r["series_worst_joint_every10"] = [round(x, 2) for x in jser[wj][::10]]
        return r

    out_ = []
    modes = os.environ.get("RV_MODES", "fix").split(",")
    for dn in DRAGS:
        for m in modes:
            if m == "lag" and not POS: continue
            r = run_drag(dn, m); out_.append(r)
            print("RV %s %-20s %s %-4s upd %.1f ms %.1f worst %.2f (mean %.2f) feet %.2f stretch trunk %.2f %s all %.2f %s loc %s top %s %s" % (
                key, cfg_name, dn, m, r["updates_per_step"], r["step_ms_median"], r["worst_max"], r["worst_mean"], r["feet_max"], r["stretch_mm"]["trunk"], r["stretch_mm"]["trunk_bone"],
                r["stretch_mm"]["all"], r["stretch_mm"]["all_bone"], r["loc_written_max_mm"], list(r["per_joint_max"].items())[:5], ("extra %.2f" % r["extra_write_worst_max"]) if "extra_write_worst_max" in r else ""), flush=True)
    return out_

# sanity: original pose bone heads equal the evaluated object's (errors are read from the evaluated rig)
reset_pose(); pb["chest"].rotation_quaternion = (0.95, 0.31, 0, 0); vl.update()
ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
res["orig_vs_evaluated_head_max"] = max(float((pb[n].head - ev.pose.bones[n].head).length) for n in DEF)
res["matrix_world_identity"] = bool(np.allclose(np.array(rig.matrix_world), np.eye(4)))
print("RV sanity orig vs evaluated heads", res["orig_vs_evaluated_head_max"], "matrix_world identity", res["matrix_world_identity"])
reset_pose()
res["runs"] = []
for c in cfg_names: res["runs"] += run_cfg(c)
json.dump(res, open(out, "w"), indent=1, default=str)
print("done")
