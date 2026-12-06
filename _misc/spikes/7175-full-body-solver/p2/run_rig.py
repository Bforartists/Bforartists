"""Part 2 driver for one rig. Read only on the library file (nothing saved).
Run: bforartists.exe -b --factory-startup --disable-autoexec --python run_rig.py -- <key> <stage> <out.json> [armature name]
stages: guess (inventory-light + guess only), full (guess, overrides, cost, write-back, nothing-added check)
"""
import bpy, sys, os, json, time, math, traceback
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from rigio import open_rig, find_armature, args
import guess as G
from writer import *
from solvers import M2DLS
from common import stats

key, stage, out = args()[0], args()[1], args()[2]
prefer = args()[3] if len(args()) > 3 else None
res = dict(key=key, stage=stage, blender=bpy.app.version_string)
t0 = time.time()
res["open"] = open_rig(key)
rig = find_armature(prefer)
if rig is None:
    res["blocker"] = "no armature"; json.dump(res, open(out, "w"), indent=1); sys.exit(0)
res["armature"] = rig.name
bpy.context.view_layer.objects.active = rig
pb = rig.pose.bones; bones = rig.data.bones; vl = bpy.context.view_layer

def fingerprint():
    return dict(bones=len(bones), pose_bones=len(pb), constraints=sum(len(p.constraints) for p in pb),
                drivers=sum(len(o.animation_data.drivers) for o in (rig, rig.data) if o.animation_data),
                bone_names=sorted(b.name for b in bones), pose_bone_custom_props={p.name: sorted(p.keys()) for p in pb},
                object_props=sorted(rig.keys()), armature_props=sorted(rig.data.keys()),
                constraint_names=sorted("%s/%s" % (p.name, c.name) for p in pb for c in p.constraints),
                collections=len(rig.data.collections_all))
fp0 = fingerprint()
def pose_state():
    return {p.name: (tuple(p.location), p.rotation_mode, tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle), tuple(p.scale)) for p in pb}
def restore_state(st):
    for p in pb:
        loc, mode, q, e, aa, sc = st[p.name]
        p.location = loc; p.rotation_quaternion = q; p.rotation_euler = e; p.rotation_axis_angle = aa; p.scale = sc
def prop_state():
    return {(p.name, k): p[k] for p in pb for k in p.keys() if isinstance(p[k], (int, float))}
st0 = pose_state(); props0 = prop_state()

# ---------------------------------------------------------------- guess
tg = time.perf_counter()
gu, info = G.guess(rig)
res["guess_seconds"] = time.perf_counter() - tg
sk = gu["skeleton"]; C = gu["controls"]
res["guess"] = dict(skeleton={j: v for j, v in sk.items()}, controls={j: dict(control=c["control"], path=c["path"], kind=c["kind"], ik=c["ik"], aim=c["aim"], chosen=c["chosen"],
                    switches=[dict(bone=s["bone"], constraint=s["constraint"], target=s["target"], vars=s["vars"]) for s in c["switches"]]) for j, c in C.items()},
                    switches=gu["switches"], root=gu["root"], notes=gu["notes"])
res["unresolved"] = [j for j in G.JOINTS_BODY if j not in sk]
if stage == "guess":
    json.dump(res, open(out, "w"), indent=1, default=str)
    print("guess", key, "resolved", len(sk), "of", len(G.JOINTS_BODY), "unresolved", res["unresolved"])
    for j in G.JOINTS_BODY:
        if j in sk: print("  %-9s %-28s %-9s ctrl=%-24s via=%s" % (j, sk[j]["bone"], sk[j]["how"], C[j]["control"], C[j]["kind"]))
    print("  switches", gu["switches"]); print("  root", gu["root"]); print("  notes", gu["notes"][:6])
    sys.exit(0)

# ---------------------------------------------------------------- overrides
from overrides import OVERRIDES
ov = OVERRIDES.get(key, {})
final_bone = {j: (v["bone"], v["end"]) for j, v in sk.items()}
final_ctrl = {j: C[j]["control"] for j in sk}
corrections = []
for j, (val, kind) in ov.get("bone", {}).items():
    new = val if isinstance(val, tuple) else (val, "head")
    corrections.append(dict(joint=j, what="deform bone", guessed=final_bone.get(j), final=new, kind=kind)); final_bone[j] = new
    if j not in final_ctrl: final_ctrl[j] = new[0]
for j, (val, kind) in ov.get("ctrl", {}).items():
    corrections.append(dict(joint=j, what="control", guessed=final_ctrl.get(j), final=val, kind=kind)); final_ctrl[j] = val
for c in corrections: c["why"] = ov.get("why", {}).get(c["joint"], "")
translate = gu["root"]["translation_control"] if gu["root"] else None
if "translate" in ov:
    corrections.append(dict(joint="hips", what="translation control", guessed=translate, final=ov["translate"][0], kind=ov["translate"][1])); translate = ov["translate"][0]
switches = {l: dict(v) for l, v in gu["switches"].items()}
for limb, (b, p, v, kind) in ov.get("switch", {}).items():
    corrections.append(dict(joint=limb, what="switch property", guessed=switches.get(limb), final=(b, p), kind=kind)); switches[limb] = dict(bone=b, prop=p, votes=0, override=True)
joints_ok = [j for j in G.JOINTS_BODY if j in sk and not any(c["joint"] == j and c["what"] in ("deform bone", "control") for c in corrections)]
res["score"] = dict(joints_total=len(G.JOINTS_BODY), joints_guessed_without_help=len(joints_ok), joints_unresolved_by_guesser=len([j for j in G.JOINTS_BODY if j not in sk]),
                    corrections=corrections, ok_joints=joints_ok,
                    by_kind={k: sum(1 for c in corrections if c["kind"] == k) for k in sorted(set(c["kind"] for c in corrections))})
res["final"] = dict(bone=final_bone, ctrl=final_ctrl, translate=translate, switches=switches)
missing = [j for j in G.JOINTS_BODY if j not in final_bone]
if missing:
    res["blocker"] = "joints missing after overrides: %s" % missing
    json.dump(res, open(out, "w"), indent=1, default=str); print("BLOCKED", missing); sys.exit(0)

# ---------------------------------------------------------------- IK/FK switches: which value is FK, what is the default
sw_info = {}
for limb, s in switches.items():
    b, p = s["bone"], s["prop"]
    if b not in pb or p not in pb[b].keys(): sw_info[limb] = dict(error="property not found", **s); continue
    orig = pb[b][p]
    # constraints along the traced paths of this limb whose influence is driven by this property
    side_ = limb.split("_")[1]; part = ("uarm", "farm", "hand") if limb.startswith("arm") else ("thigh", "shin", "foot")
    driven = {}
    for j, c in C.items():
        if not (j.endswith("_" + side_) and j.split("_")[0] in part): continue
        for sw in c["switches"]:
            if any(("[\"%s\"]" % p) in (v[1] or "") for v in sw["vars"]): driven[(sw["bone"], sw["constraint"])] = sw["target"]
    if not driven:      # fallback: every constraint of the rig whose influence driver reads this property, limited to bones of this side and limb by name
        for (cb, cn), dl in G.influence_drivers(rig).items():
            t_, sd_ = G.clean_tokens(cb)
            if sd_ != side_ or not any(("[\"%s\"]" % p) in (v[1] or "") for d in dl for v in d["vars"]): continue
            if not (set(t_) & ({"arm", "upper", "forearm", "hand", "shoulder", "clavicle"} if limb.startswith("arm") else {"leg", "thigh", "shin", "calf", "foot", "toe"})): continue
            driven[(cb, cn)] = pb[cb].constraints[cn].subtarget if hasattr(pb[cb].constraints[cn], "subtarget") else ""
    chosen = sorted(driven)[:6]
    vals = {}
    for v in (0.0, 1.0):
        pb[b][p] = v; rig.update_tag(); vl.update()
        dg_ = bpy.context.evaluated_depsgraph_get(); rev = rig.evaluated_get(dg_)
        vals[v] = [rev.pose.bones[cb].constraints[cn].influence for cb, cn in chosen]
    pb[b][p] = orig; rig.update_tag(); vl.update()
    fk = None
    if chosen:
        score = {0.0: 0.0, 1.0: 0.0}
        for (cb, cn), i0, i1 in zip(chosen, vals[0.0], vals[1.0]):
            is_ik = "ik" in set(G.toks(driven[(cb, cn)])) and "fk" not in set(G.toks(driven[(cb, cn)]))
            d = (i1 - i0) * (-1.0 if is_ik else 1.0)          # > 0: value 1 is more FK
            score[1.0] += d; score[0.0] -= d
        fk = 1.0 if score[1.0] > 0 else 0.0
    sw_info[limb] = dict(bone=b, prop=p, original=float(orig), chosen_constraints=chosen, driven_targets=[driven[k] for k in chosen], influence_at_0=vals[0.0], influence_at_1=vals[1.0], fk_value=fk,
                         default_is_fk=(fk is not None and abs(orig - fk) < 0.5))
    if "switch" in ov and limb in ov["switch"]: sw_info[limb]["fk_value"] = ov["switch"][limb][2]; sw_info[limb]["default_is_fk"] = abs(orig - ov["switch"][limb][2]) < 0.5
res["switch_info"] = sw_info

res["switch_info"] = sw_info
def set_limbs(mode):
    """mode 'fk': set every switch property to its FK value (property values only)."""
    for limb, s in sw_info.items():
        if s.get("fk_value") is not None and "error" not in s:
            pb[s["bone"]][s["prop"]] = s["fk_value"] if mode == "fk" else s["original"]
    rig.update_tag(); vl.update()

def reset_pose():
    """All pose bone transforms to rest (the true rest pose the skeleton was built from); the file's own pose is restored at the end."""
    for p in pb:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)
    vl.update()

# ---------------------------------------------------------------- cost of one pose update
res["file_pose_is_rest"] = all(max(abs(x) for x in st0[p.name][0]) < 1e-9 and max(abs(st0[p.name][2][i] - (1.0 if i == 0 else 0.0)) for i in range(4)) < 1e-9 for p in pb if p.rotation_mode == 'QUATERNION')
set_limbs("fk"); reset_pose()
char_meshes = []
for mo in bpy.data.objects:
    if mo.type != 'MESH': continue
    if any(m.type == 'ARMATURE' and m.object == rig for m in mo.modifiers) or mo.parent == rig: char_meshes.append(mo)
res["char_meshes"] = [m.name for m in char_meshes]
# the control that is changed: the hand control of the guess
hand_ctrl = final_ctrl.get("hand_L") or final_ctrl.get("hand_R")
def time_updates(n=300, touch=None):
    ts = []; p = pb[hand_ctrl]
    mode0 = p.rotation_mode
    for k in range(n):
        a = 0.02 * math.sin(k * 0.7)
        if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = (math.cos(a / 2), math.sin(a / 2), 0, 0)
        else: p.rotation_euler = (a, 0, 0)
        t = time.perf_counter(); vl.update()
        if touch: touch()
        ts.append((time.perf_counter() - t) * 1e3)
    return ts
def eval_touch():
    dg = bpy.context.evaluated_depsgraph_get()
    for mo in char_meshes:
        if mo.visible_get(): mo.evaluated_get(dg).data.vertices[0].co[0]
# with meshes
cost = {}
visible_before = {mo.name: mo.hide_get() for mo in char_meshes}
vl.update(); _ = time_updates(20, eval_touch)
ts = time_updates(300, eval_touch); cost["with_meshes"] = stats(ts)
for mo in char_meshes: mo.hide_set(True)
vl.update(); _ = time_updates(20)
ts = time_updates(300); cost["armature_only"] = stats(ts)
for mo in char_meshes: mo.hide_set(visible_before[mo.name])
reset_pose()
dg = bpy.context.evaluated_depsgraph_get()
verts = 0
for mo in char_meshes:
    if mo.visible_get():
        ev = mo.evaluated_get(dg); me = ev.to_mesh(); verts += len(me.vertices); ev.to_mesh_clear()
# does the evaluation really deform the character meshes? compare evaluated vertices at rest and after a big rotation of the hand control
def eval_coords():
    dg_ = bpy.context.evaluated_depsgraph_get(); out_ = []
    for mo in char_meshes:
        if not mo.visible_get(): continue
        ev = mo.evaluated_get(dg_); me = ev.to_mesh(); a = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get("co", a); out_.append(a.reshape(-1, 3).copy()); ev.to_mesh_clear()
    return out_
c0_ = eval_coords(); pp = pb[hand_ctrl]
sv = (tuple(pp.rotation_quaternion), tuple(pp.rotation_euler))
if pp.rotation_mode == 'QUATERNION': pp.rotation_quaternion = (math.cos(0.5), math.sin(0.5), 0, 0)
else: pp.rotation_euler = (1.0, 0, 0)
vl.update(); c1_ = eval_coords()
shift = max((np.abs(a - b).max() for a, b in zip(c0_, c1_)), default=0.0)
pp.rotation_quaternion = sv[0]; pp.rotation_euler = sv[1]; vl.update()
res["deform_check_max_vertex_shift"] = float(shift)
res["cost"] = dict(update_ms=cost, control_changed=hand_ctrl, char_mesh_objects=len(char_meshes), char_mesh_visible_evaluated_verts=verts, note="headless: no drawing; view_layer.update() plus first vertex access of every visible character mesh")

# ---------------------------------------------------------------- skeleton and write-back
mapping = {j: final_bone[j] for j in G.JOINTS_BODY}
try:
    S, X = build_skeleton(rig, mapping, final_ctrl, os.path.join(os.path.dirname(out), "skel_%s.json" % key))
except Exception as e:
    res["blocker"] = "skeleton build failed: " + repr(e); res["trace"] = traceback.format_exc()
    json.dump(res, open(out, "w"), indent=1, default=str); sys.exit(0)
X["org"] = {j: S.org[i] for i, j in enumerate(S.names)}; X["org_hips"] = S.org[0]
S.dof_joints = [i for i in S.dof_joints if S.names[i] not in X["locked"]]; S.total_dof -= 3 * len(X["locked"])
res["skeleton_build"] = dict(K=X["K"], height_raw=X["height_raw"], object_scale=X["scale"], hinge_checks={}, hinge_how=X["hinge_how"])
for jn in ("farm_L", "farm_R", "shin_L", "shin_R"):
    i = S.idx[jn]; res["skeleton_build"]["hinge_checks"][jn] = dict(rest_bend_deg=float(math.degrees(S.bend0[i])), flex_sign=float(S.flex_sign[i]))

def run_drag(dname, with_mesh, mode="fk"):
    reset_pose(); set_limbs(mode); vl.update()
    pins, dj, tgs, dinfo = make_drag_gen(S, dname)
    W = Writer(rig, S, X, final_ctrl, translate)
    sol = M2DLS(S, vec=True, drag_clamp=0.10 * dinfo["drag_scale"])
    pose = Pose(S)
    base = {n: float(np.linalg.norm(W.read_joint(S.idx[n]) - S.P0[S.idx[n]]) * 1e3) for n in S.names if "_end" not in n}
    T = dict(solve=[], write=[], update=[], total=[]); E = dict(pins=[], drag=[], worst=[], hand_pins=[]); nupd = []; jmax = {}
    for k in range(STEPS):
        ts = time.perf_counter()
        pose = sol.solve(pose, pins, (dj, tgs[k])); t1 = time.perf_counter()
        stale = W.write(pose); t2 = time.perf_counter()
        if with_mesh:
            vl.update(); eval_touch()
        else: vl.update()
        t3 = time.perf_counter(); n = 1
        if stale:
            W.write(pose); t3b = time.perf_counter()
            vl.update()
            if with_mesh: eval_touch()
            t3 = time.perf_counter(); n = 2
        te = time.perf_counter()
        T["solve"].append((t1 - ts) * 1e3); T["write"].append((t2 - t1) * 1e3); T["update"].append((t3 - t2) * 1e3); T["total"].append((t3 - ts) * 1e3); nupd.append(n)
        rd = {j: W.read_joint(j) for j in range(S.N) if "_end" not in S.names[j]}
        E["pins"].append(max(np.linalg.norm(rd[j] - p) for j, p in pins if S.names[j].startswith(("foot", "toe"))))
        if dj in rd and dj != 0: E["drag"].append(np.linalg.norm(rd[dj] - tgs[k]))
        elif dj == 0: E["drag"].append(np.linalg.norm(rd[0] - tgs[k]))
        E["worst"].append(max(np.linalg.norm(rd[j] - pose.P[j]) for j in rd))
        for j in rd: jmax[S.names[j]] = max(jmax.get(S.names[j], 0.0), float(np.linalg.norm(rd[j] - pose.P[j]) * 1e3))
        hp = [np.linalg.norm(rd[j] - p) for j, p in pins if S.names[j].startswith("hand")]
        if hp: E["hand_pins"].append(max(hp))
    mm = lambda a: dict(mean=float(np.mean(a) * 1e3), median=float(np.median(a) * 1e3), p95=float(np.percentile(a, 95) * 1e3), max=float(np.max(a) * 1e3))
    r = dict(drag=dname, with_mesh=with_mesh, mode=mode, rig_updates_per_step=float(np.mean(nupd)), rest_baseline_mm_max=max(base.values()), rest_baseline_mm_worst_joint=max(base, key=base.get),
             ms={k: stats(np.array(v)) for k, v in T.items()}, steps_per_second_median=float(1e3 / np.median(T["total"])),
             err_mm=dict(pinned_feet_and_toes=mm(E["pins"]), dragged=mm(E["drag"]), worst_joint_vs_solver=mm(E["worst"]), **({"pinned_hands": mm(E["hand_pins"])} if E["hand_pins"] else {})),
             per_joint_max_mm={k: round(v, 3) for k, v in jmax.items()}, solver_target_err_mm_mean=float(np.mean([np.linalg.norm(pose.P[dj] - tgs[k]) for k in [STEPS - 1]]) * 1e3), drag_info=dinfo)
    return r

# ---------------------------------------------------------------- IK mode: write to the IK controls and pole targets of the limbs
REST4 = {b.name: np.array(b.matrix_local) for b in bones}
def control_of(bone):
    """the bone itself or the first ancestor with a custom shape (the thing the animator moves)"""
    b = bones[bone]
    while b is not None:
        if pb[b.name].custom_shape is not None: return b.name
        b = b.parent
    return bone
def find_ik_limbs():
    out = {}
    Mw_ = X["Mw"]
    for p in pb:
        for c in p.constraints:
            if c.type != 'IK' or c.mute or getattr(c, "target", None) != rig or not c.subtarget: continue
            tipw = (Mw_[:3, :3] @ np.array(p.bone.tail_local if c.use_tail else p.bone.head_local) + Mw_[:3, 3]) * X["K"]
            best = min(("hand_L", "hand_R", "foot_L", "foot_R", "hand_end_L", "hand_end_R", "toe_L", "toe_R"), key=lambda n: np.linalg.norm(S.P0[S.idx[n]] - tipw))
            d = np.linalg.norm(S.P0[S.idx[best]] - tipw)
            if d < 0.06 * X["K"] + 0.03: out.setdefault(best, []).append(dict(tip=p.name, target=c.subtarget, pole=c.pole_subtarget, chain=c.chain_count, use_rotation=c.use_rotation, use_tail=c.use_tail, pole_angle=c.pole_angle, dist=float(d)))
    return out
IKL = {}
try: IKL = find_ik_limbs()
except Exception as e: res["ik_find_error"] = repr(e)
res["ik_limbs_found"] = {k: v for k, v in IKL.items()}
def run_drag_ik(dname, with_mesh=True):
    """limbs in IK (switch properties set to the IK value), spine/neck/head/clavicles still written to their FK controls, hands and feet through the IK controls"""
    reset_pose()
    for limb, s in sw_info.items():
        if s.get("fk_value") is not None and "error" not in s: pb[s["bone"]][s["prop"]] = 1.0 - s["fk_value"]
    rig.update_tag(); vl.update()
    ctrl2 = dict(final_ctrl)
    for j in ("uarm", "farm", "hand", "thigh", "shin", "foot"):
        for sd in "LR": ctrl2[j + "_" + sd] = None
    extra = []; targets = {}
    for jn, lst in IKL.items():
        if not jn.startswith(("hand_", "foot_")) or jn.endswith("_end"): continue
        ik = lst[0]; cb = control_of(ik["target"]); extra.append(cb)
        pc = control_of(ik["pole"]) if ik["pole"] else None
        if pc: extra.append(pc)
        targets[jn] = (ik, cb, pc)
    pins, dj, tgs, dinfo = make_drag_gen(S, dname)
    Wr = Writer(rig, S, X, ctrl2, translate, extra=extra); sol = M2DLS(S, vec=True, drag_clamp=0.10 * dinfo["drag_scale"]); pose = Pose(S)
    Rn, Mw_, Minv, Kinv = X["Rn"], X["Mw"], np.linalg.inv(X["Mw"]), 1.0 / X["K"]
    T = dict(solve=[], write=[], update=[], total=[]); E = dict(pins=[], drag=[], worst=[], hand_pins=[]); nupd = []; jmax = {}
    for k in range(STEPS):
        ts = time.perf_counter()
        pose = sol.solve(pose, pins, (dj, tgs[k])); t1 = time.perf_counter()
        Wr.override = {}
        for jn, (ik, cb, pc) in targets.items():
            ji = S.idx[jn]; sd = jn.split("_")[1]
            end_p = (Minv @ np.append(pose.P[ji] * Kinv, 1.0))[:3]
            tgt = ik["target"]
            Rt = Rn.T @ pose.W[ji] @ Rn @ Wr.R3[tgt]
            Rc = Rt @ Wr.R3[tgt].T @ Wr.R3[cb]
            off = Wr.R3[cb].T @ (np.array(bones[tgt].head_local) - np.array(bones[cb].head_local))
            Wr.override[cb] = (Rc, end_p - Rc @ off)
            if pc:
                mid = S.idx[("farm_" if jn.startswith("hand") else "shin_") + sd]; rt = S.idx[("uarm_" if jn.startswith("hand") else "thigh_") + sd]
                a, m, e = pose.P[rt], pose.P[mid], pose.P[ji]
                ln = (e - a) / np.linalg.norm(e - a); v = (m - a) - ((m - a) @ ln) * ln
                v = v / (np.linalg.norm(v) + 1e-9)
                d_rest = np.linalg.norm(np.array(bones[ik["pole"]].head_local) - np.array(bones[("forearm" if False else bones[ik["tip"]].name)].head_local)) if False else np.linalg.norm((Mw_[:3, :3] @ np.array(bones[ik["pole"]].head_local) + Mw_[:3, 3]) * X["K"] - S.P0[mid])
                pole_w = m + v * d_rest
                Wr.override[pc] = (None, (Minv @ np.append(pole_w * Kinv, 1.0))[:3])
        stale = Wr.write(pose); t2 = time.perf_counter()
        vl.update()
        if with_mesh: eval_touch()
        t3 = time.perf_counter(); n = 1
        if stale:
            Wr.write(pose); vl.update()
            if with_mesh: eval_touch()
            t3 = time.perf_counter(); n = 2
        T["solve"].append((t1 - ts) * 1e3); T["write"].append((t2 - t1) * 1e3); T["update"].append((t3 - t2) * 1e3); T["total"].append((t3 - ts) * 1e3); nupd.append(n)
        rd = {j: Wr.read_joint(j) for j in range(S.N) if "_end" not in S.names[j]}
        E["pins"].append(max(np.linalg.norm(rd[j] - p) for j, p in pins if S.names[j].startswith(("foot", "toe"))))
        E["drag"].append(np.linalg.norm(rd[dj] - tgs[k]))
        E["worst"].append(max(np.linalg.norm(rd[j] - pose.P[j]) for j in rd))
        for j in rd: jmax[S.names[j]] = max(jmax.get(S.names[j], 0.0), float(np.linalg.norm(rd[j] - pose.P[j]) * 1e3))
        hp = [np.linalg.norm(rd[j] - p) for j, p in pins if S.names[j].startswith("hand")]
        if hp: E["hand_pins"].append(max(hp))
    mm = lambda a: dict(mean=float(np.mean(a) * 1e3), median=float(np.median(a) * 1e3), p95=float(np.percentile(a, 95) * 1e3), max=float(np.max(a) * 1e3))
    return dict(drag=dname, mode="ik", with_mesh=with_mesh, rig_updates_per_step=float(np.mean(nupd)), ik_targets={j: dict(control=v[1], pole_control=v[2], tip=v[0]["tip"], pole_angle=v[0]["pole_angle"], use_rotation=v[0]["use_rotation"]) for j, v in targets.items()},
                ms={k: stats(np.array(v)) for k, v in T.items()}, steps_per_second_median=float(1e3 / np.median(T["total"])),
                err_mm=dict(pinned_feet_and_toes=mm(E["pins"]), dragged=mm(E["drag"]), worst_joint_vs_solver=mm(E["worst"]), **({"pinned_hands": mm(E["hand_pins"])} if E["hand_pins"] else {})),
                per_joint_max_mm={k: round(v, 3) for k, v in jmax.items()})

res["writeback"] = []
try:
    for dn in ("D1", "D3", "D5"):
        r = run_drag(dn, True); res["writeback"].append(r)
        e = r["err_mm"]; print(key, dn, "mesh step %.1f ms (%d upd) pins %.2f/%.2f drag %.2f/%.2f worst %.2f/%.2f mm" % (r["ms"]["total"]["median"], r["rig_updates_per_step"], e["pinned_feet_and_toes"]["mean"], e["pinned_feet_and_toes"]["max"],
              e["dragged"]["mean"], e["dragged"]["max"], e["worst_joint_vs_solver"]["mean"], e["worst_joint_vs_solver"]["max"]), flush=True)
    r = run_drag("D1", False); res["writeback"].append(r)
    r = run_drag("D5", False); res["writeback"].append(r)
    res["writeback_ik"] = []
    if len(IKL) >= 2 and any(k.startswith(("hand_", "foot_")) for k in IKL) and os.environ.get("SKIP_IK") != "1":
        for dn in ("D1", "D3", "D5"):
            r = run_drag_ik(dn); res["writeback_ik"].append(r); e = r["err_mm"]
            print(key, "IK", dn, "step %.1f ms (%d upd) pins %.2f/%.2f drag %.2f/%.2f worst %.2f/%.2f mm" % (r["ms"]["total"]["median"], r["rig_updates_per_step"], e["pinned_feet_and_toes"]["mean"], e["pinned_feet_and_toes"]["max"], e["dragged"]["mean"], e["dragged"]["max"], e["worst_joint_vs_solver"]["mean"], e["worst_joint_vs_solver"]["max"]), flush=True)
except Exception as e:
    res["writeback_error"] = repr(e); res["trace"] = traceback.format_exc(); print(res["trace"])

# ---------------------------------------------------------------- restore + nothing added
set_limbs("restore"); restore_state(st0); vl.update()
for (bn, k), v in props0.items():
    if pb[bn][k] != v: pb[bn][k] = v
fp1 = fingerprint()
res["nothing_added"] = dict(before={k: fp0[k] for k in ("bones", "constraints", "drivers", "collections")}, after={k: fp1[k] for k in ("bones", "constraints", "drivers", "collections")},
                            identical={k: fp0[k] == fp1[k] for k in fp0}, props_restored=(prop_state() == props0))
res["seconds"] = time.time() - t0
json.dump(res, open(out, "w"), indent=1, default=str)
print("done", key, "%.0f s" % res["seconds"])
