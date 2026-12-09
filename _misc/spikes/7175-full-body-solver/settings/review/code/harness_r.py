"""Unified write-back harness (runs inside Bforartists headless). One rig, one settings set, drags D1..D5.
Run: bforartists -b --factory-startup --disable-autoexec --python harness.py -- <rig key> <settings name> <write mode> <out.json> [drags comma list] [repeats]

settings names: see SETTINGS below (solver limits, drag weight scheme, reach handling).
write modes:
  spike   what the spike (or its reviewers' best per-rig correction) did: write; update; if a constraint-driven parent was read stale,
          write again + update; then the rig's NIT residual updates ('fix') or NFULL write+update rounds ('full').
  order   same passes as spike, but the write list is sorted by dependency depth (bone parents AND constraint targets), not by bone parent depth only.
  stable  rule: sort by dependency depth, then repeat (write -> update) until no parent frame that a write assumed differs from the evaluated one
          by more than tol and (if the rig has position controls) the joint residual is below tol; at most MAXPASS passes.
Measured per step: joint error (deform bone head against the solver pose), error ON THE MESH (rigid prediction of the
vertices that are >= 95 % weighted to one mapped deform bone), pins slip on joints and on the mesh, drag landing on joints and on the mesh,
solver iterations / rejected steps, passes (rig updates), ms per step (solve+write+updates, probes excluded)."""
import bpy, sys, os, json, time, math, traceback
import numpy as np
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__)); P2 = os.path.join(HERE, "p2")
sys.path.insert(0, HERE); sys.path.insert(0, P2)
import rigio
from rigio import open_rig, find_armature
from writer import build_skeleton, Writer
from skel import Pose
from skel2 import Skel2
from solver2 import M2DLS2
from solvers import M2DLS
from drags2 import make_drag_gen2, STEPS

A = sys.argv[sys.argv.index("--") + 1:]
KEY, SETTING, WMODE, OUT = A[0], A[1], A[2], A[3]
DRAGS = (A[4] if len(A) > 4 else "D1,D2,D3,D4,D5").split(",")
REPEATS = int(A[5]) if len(A) > 5 else 1
MAXPASS = 6; TOL_FRAME = float(os.environ.get('TOL_FRAME', '1e-6')); TOL_RES = 0.005      # frame change (matrix abs), residual (scaled mm)
LIB = r"D:\LIBRARY\RIGS"
REVIEW_OUT_EXTRA = {}
SW = os.path.join(HERE, "settings.json")
SETTINGS = json.load(open(SW))[SETTING] if SETTING in json.load(open(SW)) else json.loads(os.environ["REVIEW_SETTINGS"])

# ------------------------------------------------------------------ per-rig knowledge (the part that belongs in the rig description)
RIGS = {
 "rigify":   dict(open=("blend", os.path.join(HERE, "rig.blend")), arm="rig", ctrl_json="skeleton.json", translate="torso", anchor="spine2", ikfk=[("upper_arm_parent.L", "IK_FK", 1.0), ("upper_arm_parent.R", "IK_FK", 1.0), ("thigh_parent.L", "IK_FK", 1.0), ("thigh_parent.R", "IK_FK", 1.0)],
                  before=("fix", 0), mesh_standin=True),
 "sky":      dict(open=("blend", LIB + r"\animation_fundamental_rigs_release_01\sky.blend"), run="run_sky.json", before=("fix", 0)),
 "cartoon":  dict(open=("blend", LIB + r"\Fantasy Cartoon Character CC-BY Shadosk\cartoon_character.blend"), run="run_cartoon.json", pos=[("hips", "torso")], before=("fix", 3)),
 "rain":     dict(open=("blend", LIB + r"\Rain v2\rain_v2.1.blend"), run="run_rain.json", lite=True, translate="MSTR-Pelvis",
                  pos=[("hips", "MSTR-Pelvis"), ("spine2", "STR-Spine2"), ("spine3", "STR-Spine3"), ("neck", "STR-Spine5"), ("head", "STR-Head"), ("clav_L", "MSTR-Clavicle.L"), ("clav_R", "MSTR-Clavicle.R")], before=("fix", 3)),
 "mrb":      dict(open=("blend", LIB + r"\MrBHead-CC0.blend"), run="run_mrb.json", lite=True, translate="bodyRoot", pos=[("hips", "bodyRoot")], before=("fix", 3)),
 "mixamo":   dict(open=("fbx", LIB + r"\Mixamo\xbot.fbx"), run="run_mixamo.json", before=("fix", 0)),
 "bm_meta":  dict(open=("bm", "metarig_jack"), run="run_bodymech2.json", before=("fix", 0)),
 "bm_jack":  dict(open=("bm", "Jack Controls"), run="run_bodymech.json", ctrl={"neck": "neck"}, gain_spine=True, pos=[("hips", "torso"), ("spine2", "tweak_spine.002"), ("spine3", "chest")], before=("full", 2), iso="bodymech"),
 "bm_jill":  dict(open=("bm", "Jill Controls"), run="run_bodymech3.json", ctrl={"neck": "neck"}, gain_spine=True, pos=[("hips", "torso"), ("spine2", "tweak_spine.002"), ("spine3", "chest")], before=("full", 2), iso="bodymech3"),
 "doll_main": dict(open=("bloblib", LIB + r"\woodendoll-characterCC-BY_DUDEgram.blend"), run="run_woodendoll.json", before=("fix", 0)),
 "doll_lib": dict(open=("bloblib", LIB + r"\woodendoll-characterCC-BY_DUDEgram.blend"), run="run_woodendoll.json", lite=True, before=("fix", 0)),
 "rain_lib": dict(open=("bloblib", "D:/LIBRARY/RIGS/Rain v2/rain_v2.1.blend"), run="run_rain.json", translate="MSTR-Pelvis",
                  pos=[("hips", "MSTR-Pelvis"), ("spine2", "STR-Spine2"), ("spine3", "STR-Spine3"), ("neck", "STR-Spine5"), ("head", "STR-Head"), ("clav_L", "MSTR-Clavicle.L"), ("clav_R", "MSTR-Clavicle.R")], before=("fix", 3)),
 "mrb_lib":  dict(open=("bloblib", LIB + r"\MrBHead-CC0.blend"), run="run_mrb.json", translate="bodyRoot", pos=[("hips", "bodyRoot")], before=("fix", 3)),
 "doll":     dict(open=("blend", LIB + r"\woodendoll-characterCC-BY_DUDEgram.blend"), run="run_woodendoll.json", lite=True, before=("fix", 0)),
}
R = RIGS[KEY]
res = dict(key=KEY, setting=SETTING, settings=SETTINGS, write_mode=WMODE, blender=bpy.app.version_string, build=bpy.app.binary_path)

# ------------------------------------------------------------------ open
def open_any():
    kind, p = R["open"]
    if kind == "blend":
        bpy.ops.wm.open_mainfile(filepath=p, load_ui=False, use_scripts=False); return "open_mainfile"
    if kind == "bloblib":      # spike's route for files that did not open: data blocks only (objects, texts) through libraries.load
        with bpy.data.libraries.load(p, link=False) as (src, dst):
            dst.objects = list(src.objects); dst.texts = list(src.texts)
        sc = bpy.context.scene
        for o in bpy.data.objects:
            if len(o.users_collection) == 0:
                try: sc.collection.objects.link(o)
                except RuntimeError: pass
        return "libraries.load (data blocks only)"
    if kind == "fbx":
        rigio.RIGS["mixamo"] = dict(path=p, kind="fbx"); info = open_rig("mixamo"); return info.get("fbx_operator")
    if kind == "bm":
        bpy.ops.wm.open_mainfile(filepath=os.path.join(P2, "work", "bodymech.blend") if os.path.exists(os.path.join(P2, "work", "bodymech.blend")) else r"C:\3D_Stuff\bfa_spikes\7175-full-body-solver\p2\work\bodymech.blend", load_ui=False, use_scripts=False)
        vl = bpy.context.view_layer
        def walk(lc):
            yield lc
            for c in lc.children: yield from walk(c)
        L = {lc.name: lc for lc in walk(vl.layer_collection)}
        if R.get("iso") == "bodymech3":
            for n in ("Jack Model", "Jack Rig"): L[n].exclude = True
            for n in ("Jill Model", "Jill Rig"): L[n].exclude = False
        elif R["open"][1] == "metarig_jack":
            bpy.data.objects["Jack Controls"].hide_viewport = True; bpy.data.objects["Jack"].hide_viewport = True
            bpy.data.objects["metarig_jack"].hide_set(False)
        vl.update(); return "open_mainfile (isolated in memory)"
res["opened_via"] = open_any()
if os.environ.get("MUTE_IK") == "1":
    for o_ in bpy.data.objects:
        if o_.type == 'ARMATURE':
            for p_ in o_.pose.bones:
                for c_ in p_.constraints:
                    if c_.type == 'IK': c_.mute = True
    res["review_mute_ik"] = True
arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
if "arm" in R: rig = bpy.data.objects[R["arm"]]
elif R["open"][0] == "bm": rig = bpy.data.objects[R["open"][1]]
else: rig = find_armature()
res["armature"] = rig.name
bpy.context.view_layer.objects.active = rig
pb = rig.pose.bones; bones = rig.data.bones; vl = bpy.context.view_layer

# ------------------------------------------------------------------ mapping, switches
if "run" in R:
    run = json.load(open(os.path.join(P2, "results", R["run"])))
    final_bone = {j: tuple(v) for j, v in run["final"]["bone"].items()}
    final_ctrl = dict(run["final"]["ctrl"]); translate = run["final"]["translate"]
    ikfk = [(s["bone"], s["prop"], s["fk_value"]) for s in run["switch_info"].values() if s.get("fk_value") is not None and "error" not in s]
else:
    sj = json.load(open(os.path.join(HERE, R["ctrl_json"])))
    final_bone = {n: (sj["org"][i], "head") for i, n in enumerate(sj["names"]) if not ("_end" in n)}
    final_ctrl = {n: sj["ctrl"][i] for i, n in enumerate(sj["names"]) if "_end" not in n}
    final_ctrl["hips"] = "spine_fk"; final_ctrl["spine1"] = "spine_fk.001"; final_ctrl["spine2"] = "spine_fk.002"; final_ctrl["spine3"] = "spine_fk.003"
    final_ctrl["toe_L"] = "toe_fk.L"; final_ctrl["toe_R"] = "toe_fk.R"; final_ctrl["clav_L"] = "shoulder.L"; final_ctrl["clav_R"] = "shoulder.R"
    translate = R["translate"]; ikfk = R["ikfk"]
for j, c in R.get("ctrl", {}).items(): final_ctrl[j] = c
translate = R.get("translate", translate)
POS = R.get("pos", [])
for b, p, v in ikfk: pb[b][p] = v
rig.update_tag(); vl.update()
st0 = {p.name: (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle), tuple(p.scale)) for p in pb}

def reset_pose():
    for p in pb:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)
    vl.update()
reset_pose()

# ------------------------------------------------------------------ skeleton
skel_path = os.path.join(HERE, "..", "tmp", "skel_%s_%s.json" % (KEY, SETTING))
os.makedirs(os.path.dirname(skel_path), exist_ok=True)
if "run" in R:
    S0, X = build_skeleton(rig, {j: final_bone[j] for j in final_bone}, final_ctrl, skel_path)
else:
    import shutil; shutil.copy(os.path.join(HERE, R["ctrl_json"]), skel_path)
    Mw_ = np.array(rig.matrix_world); X = dict(K=1.0, Rn=Mw_[:3, :3], Mw=Mw_, height_raw=1.75, scale=1.0, hinge_how={}, locked=[])
    from skel import Skel
    S0 = Skel(skel_path)
S = Skel2(skel_path, locked=X["locked"], mode=SETTINGS["limits"], ankle_dorsi=SETTINGS.get("ankle_dorsi"), ankle_rest_deg=SETTINGS.get("ankle_rest_deg"))
X["org"] = {j: S.org[i] for i, j in enumerate(S.names)}; X["org_hips"] = S.org[S.idx[R.get("anchor", "hips")]]
ANCHOR = S.idx[R.get("anchor", "hips")]
Mw = X["Mw"]; Minv = np.linalg.inv(Mw); K = X["K"]
res["K"] = K; res["locked_joints"] = X["locked"]

def make_solver(info):
    kw = dict(SETTINGS.get("solver", {}))
    if SETTINGS.get("class", "M2DLS2") == "M2DLS":
        return M2DLS(S, vec=True, drag_clamp=0.10 * info["drag_scale"], **{k: v for k, v in kw.items() if k in ("w_pin", "w_drag", "mu", "lam_min", "max_iter")})
    return M2DLS2(S, vec=True, drag_clamp=0.10 * info["drag_scale"], **kw)

# ------------------------------------------------------------------ dependency depth (bone parents + constraint targets)
def dep_depth():
    memo = {}
    def d(n, stack=()):
        if n in memo: return memo[n]
        if n in stack: return 0
        b = bones[n]; best = 0
        if b.parent: best = d(b.parent.name, stack + (n,)) + 1
        for c in pb[n].constraints:
            t = getattr(c, "target", None); st = getattr(c, "subtarget", "")
            if t == rig and st and st in bones and not c.mute and c.type not in ('IK',):
                best = max(best, d(st, stack + (n,)) + 1)
        memo[n] = best; return best
    for b in bones: d(b.name)
    return memo
DEPTH = dep_depth()

class Writer2(Writer):
    def __init__(self, *a, order="parent", **k):
        super().__init__(*a, **k)
        if order == "dependency": self.items.sort(key=lambda it: DEPTH[it[0]])
        self.stale_m = {}
    def predicted(self, name, M_t):
        if name in M_t: return M_t[name]
        if self.has_cons[name]:
            self.stale_used = True; m = self._stale(name); self.stale_m[name] = m; return m
        par = self.bones[name].parent; local = np.array(self.pb[name].matrix_basis)
        if par is None: return self.R4[name] @ local
        return self.predicted(par.name, M_t) @ np.linalg.inv(self.R4[par.name]) @ self.R4[name] @ local
    def write(self, pose):
        self.stale_m = {}
        if ANCHOR != 0:       # translation control whose pivot is not the hips joint (Rigify gen 1: spine2): translate so that the anchor joint lands
            class PP: pass
            pp = PP(); pp.W = pose.W; pp.P = pose.P.copy(); pp.P[0] = pose.P[ANCHOR]; pose = pp
        return super().write(pose)
    def stale_deviation(self):
        d = 0.0
        for n, m in self.stale_m.items(): d = max(d, float(np.abs(np.array(self.pb[n].matrix) - m).max()))
        return d

# ------------------------------------------------------------------ mesh probe
GENERATIVE = {"SUBSURF", "MIRROR", "MASK", "NODES", "EDGE_SPLIT", "SOLIDIFY", "BEVEL", "DECIMATE", "REMESH", "MULTIRES", "TRIANGULATE", "WELD", "ARRAY", "BOOLEAN", "BUILD", "WIREFRAME", "SCREW", "SKIN"}
class MeshProbe:
    """Mesh error. Every skinned mesh vertex is attributed to the solver joints through its vertex weights: a deform bone belongs to the joint of the
    nearest mapped bone on its parent chain (a twist or corrective bone follows its mapped parent rigidly). Prediction = linear blend skinning with the
    solver's rigid joint transforms (P_j + W_j (x0 - P0_j)). Vertices with more than 10 % weight on bones outside every mapped chain are skipped.
    rigid95 = vertices >= 95 % on one joint: the prediction is exact for them (no model error). 'all' includes the model error of the reduced skeleton."""
    def mods(self, on):
        """topology-changing modifiers are switched off (in memory) while the mesh is probed, so vertices correspond; on again for timing runs"""
        for m in getattr(self, "gen_mods", []): m.show_viewport = on
        bpy.context.view_layer.update()
    def __init__(self, rig, S, final_bone, dj_names=("hips", "hand_R"), cap=3000, seed=1):
        rng = np.random.default_rng(seed); self.S = S; N = S.N
        bone2j = {}
        for j, n in enumerate(S.names):
            if "_end" in n: continue
            b = S.org[j]
            if "run" not in R: b = b.replace("ORG-", "DEF-")
            bone2j.setdefault(b, j)
        segs = [(np.array(bones[bn].head_local), np.array(bones[bn].tail_local), j) for bn, j in bone2j.items() if bn in bones]
        memo = {}
        def rep(name):
            if name in memo: return memo[name]
            b = bones.get(name); r = None
            while b is not None:
                if b.name in bone2j: r = bone2j[b.name]; break
                b = b.parent
            if r is None and name in bones:      # no mapped ancestor (corrective bones under a helper chain): the nearest mapped bone segment
                h = np.array(bones[name].head_local); best = 1e9
                for hh, tt, j in segs:
                    d = tt - hh; t = np.clip(((h - hh) @ d) / max(d @ d, 1e-12), 0, 1); dist = np.linalg.norm(h - (hh + t * d))
                    if dist < best: best, r = dist, j
            memo[name] = r; return r
        self.items = []; self.skipped = []; self.gen_mods = []; self.byj = {}; self.total_verts = 0
        for ob in bpy.data.objects:
            if ob.type != 'MESH' or not ob.visible_get(): continue
            if not any(m.type == 'ARMATURE' and m.object == rig and m.show_viewport for m in ob.modifiers): continue
            for m in ob.modifiers:
                if m.type in GENERATIVE and m.show_viewport: self.gen_mods.append(m); m.show_viewport = False
            vl.update(); dg = bpy.context.evaluated_depsgraph_get()
            ev = ob.evaluated_get(dg); nv = len(ev.data.vertices)
            if nv != len(ob.data.vertices): self.skipped.append((ob.name, nv, len(ob.data.vertices))); continue
            gj = {g.index: rep(g.name) for g in ob.vertex_groups}
            idx = []; rows = []
            for v in ob.data.vertices:
                if not v.groups: continue
                row = np.zeros(N); un = 0.0; tot = 0.0
                for g in v.groups:
                    nm = ob.vertex_groups[g.group].name
                    if nm not in bones: continue          # a group that is not a bone (mask / modifier group): carries no deformation
                    tot += g.weight; j = gj.get(g.group)
                    if j is None: un += g.weight
                    else: row[j] += g.weight
                if tot <= 0 or un / tot > 0.10: continue
                s = row.sum()
                if s <= 0: continue
                idx.append(v.index); rows.append(row / s)
            if not idx: continue
            idx = np.array(idx); A = np.array(rows, dtype=np.float32)
            self.total_verts += len(idx)
            dom = A.argmax(1); share = A.max(1)
            keep = np.zeros(len(idx), bool)
            keep[rng.choice(len(idx), min(cap, len(idx)), replace=False)] = True
            for n_ in ("foot_L", "foot_R", "toe_L", "toe_R", "hand_L", "hand_R") + tuple(dj_names):
                m_ = np.where((dom == S.idx[n_]) & (share >= 0.8))[0]
                keep[m_[:1500] if len(m_) > 1500 else m_] = True
            sel = np.where(keep)[0]
            self.items.append([ob, idx[sel], A[sel], None, np.array(ob.matrix_world)])
        self.nverts = int(sum(len(i[1]) for i in self.items))
    def eval_all(self):
        dg = bpy.context.evaluated_depsgraph_get(); out = []
        for ob, idx, A, x0, Mo in self.items:
            ev = ob.evaluated_get(dg); n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
            co = a.reshape(-1, 3)[idx].astype(float)
            out.append((co @ Mo[:3, :3].T + Mo[:3, 3]) * K)
        return out
    def set_rest(self):
        for it, x in zip(self.items, self.eval_all()): it[3] = x
        self.rest_joint_names = sorted({S.names[j] for it in self.items for j in np.unique(it[2].argmax(1))})
    def measure(self, pose, tg, dj, pins):
        S = self.S; xs = self.eval_all()
        errs = []; rig95 = []; foot = []; hand = []; dragv = []
        foot_j = [S.idx[n] for n in ("foot_L", "foot_R", "toe_L", "toe_R")]; hand_j = [S.idx[n] for n in ("hand_L", "hand_R")]
        pin_hand = any(S.names[j].startswith("hand") for j, _ in pins)
        for it, x in zip(self.items, xs):
            ob, idx, A, x0, Mo = it
            # transformed rest vertex under each joint: (n, N, 3)
            T = pose.P[None, :, :] + np.einsum("jab,njb->nja", pose.W, x0[:, None, :] - S.P0[None, :, :])
            pred = np.einsum("nj,nja->na", A, T)
            e = np.linalg.norm(x - pred, axis=1) * 1e3; errs.append(e)
            dom = A.argmax(1); share = A.max(1)
            r95 = share >= 0.95
            if r95.any():
                rig95.append(e[r95])
                for j in np.unique(dom[r95]): self.byj[j] = max(self.byj.get(j, 0.0), float(e[r95 & (dom == j)].max()))
            fm = np.isin(dom, foot_j) & (share >= 0.8); hm = np.isin(dom, hand_j) & (share >= 0.8)
            if fm.any(): foot.append(np.linalg.norm(x[fm] - x0[fm], axis=1) * 1e3)
            if hm.any(): hand.append(np.linalg.norm(x[hm] - x0[hm], axis=1) * 1e3)
            dm = (dom == dj) & (share >= 0.8)
            if dm.any():
                tgt = tg + np.einsum("ab,nb->na", pose.W[dj], x0[dm] - S.P0[dj])
                dragv.append(np.linalg.norm(x[dm] - tgt, axis=1) * 1e3)
        cat = lambda l: np.concatenate(l) if l else np.zeros(0)
        e = cat(errs); f = cat(foot); h = cat(hand); d = cat(dragv); r = cat(rig95)
        return dict(all_mean=float(e.mean()) if len(e) else 0.0, all_max=float(e.max()) if len(e) else 0.0,
                    rigid_mean=float(r.mean()) if len(r) else None, rigid_max=float(r.max()) if len(r) else None, rigid_n=int(len(r)),
                    foot_slip_max=float(f.max()) if len(f) else None, hand_slip_max=float(h.max()) if len(h) else None,
                    drag_mean=float(d.mean()) if len(d) else None)

probe = None
if os.environ.get("BBONE1") == "1":
    nb_ = 0
    for b_ in rig.data.bones:
        if b_.bbone_segments > 1: b_.bbone_segments = 1; nb_ += 1
    vl.update(); res["review_bbone1_bones"] = nb_
res["review_bbone_deform"] = sorted([(b_.name, b_.bbone_segments) for b_ in rig.data.bones if b_.use_deform and b_.bbone_segments > 1])[:40]
try:
    if R.get("mesh_standin"):
        from meshgen import build_mesh
        ob_, nv_, nf_, nb_ = build_mesh(rig, 40000, "standin", rigid=True)
        vl.update()
    probe = MeshProbe(rig, S, final_bone)
    probe.set_rest()
    res["mesh"] = dict(objects=len(probe.items), vertices_selected=probe.nverts, vertices_attributed=probe.total_verts, skipped_meshes=probe.skipped[:6], n_skipped=len(probe.skipped),
                       joints_with_dominant_vertices=probe.rest_joint_names)
    if probe.nverts == 0: probe = None; res["mesh"]["note"] = "no usable vertices"
except Exception as e:
    res["mesh_error"] = repr(e); res["mesh_trace"] = traceback.format_exc(); probe = None

# ------------------------------------------------------------------ run
def run_drag(dname, with_probe=True):
    reset_pose()
    pins, dj, tgs, dinfo = make_drag_gen2(S, dname)
    mode, nit = R["before"] if WMODE == "spike" else (WMODE, 0)
    W = Writer2(rig, S, X, final_ctrl, translate, order=("parent" if WMODE in ("spike",) else "dependency"))
    sol = make_solver(dinfo); pose = Pose(S)
    ctrls = [c for _, c in POS]; jof = {c: S.idx[j] for j, c in POS}; corr = {c: np.zeros(3) for c in ctrls}
    def anc_ctrl(c):
        b = bones[c].parent
        while b:
            if b.name in ctrls: return b.name
            b = b.parent
        return None
    def joint_arm(ji):
        b = S.org[ji]; h = np.array(pb[b].head)
        if S.names[ji] in X["locked"]: h = (h + np.array(pb[b].tail)) / 2
        return h
    def residuals(pose):
        return {c: (Minv @ np.append(pose.P[jof[c]] / K, 1.0))[:3] - joint_arm(jof[c]) for c in ctrls}
    def add_res(pose, r=None):
        r = r or residuals(pose)
        for c in ctrls:
            an = anc_ctrl(c); d = r[c] - (r[an] if an else 0.0)
            M = np.array(pb[c].matrix); B = np.array(pb[c].matrix_basis); base = M @ np.linalg.inv(B)
            corr[c] = corr[c] + base[:3, :3].T @ d
    def spine_override(pose):
        Rn = X["Rn"]; ix = S.idx
        Aa, Bb, Cc = pose.W[ix["hips"]], pose.W[ix["spine1"]], pose.W[ix["spine3"]]
        T = Bb @ Aa.T @ Bb
        for c_, Wx in ((final_ctrl["hips"], T), (final_ctrl["spine1"], Aa), (final_ctrl["spine3"], Cc)):
            W.override[c_] = (Rn.T @ Wx @ Rn @ W.R3[c_], None)
    def write_all(pose):
        if R.get("gain_spine"): spine_override(pose)
        st = W.write(pose)
        for c in ctrls:
            base_loc = np.array(pb[c].location) if c in W.written else np.zeros(3)
            pb[c].location = Vector(tuple(base_loc + corr[c]))
        return st
    def step(pose):
        n = 0
        if WMODE == "stable" or WMODE.startswith("fixed"):
            lim = MAXPASS if WMODE == "stable" else int(WMODE[5:])
            for it in range(lim):
                if it > 0 and ctrls: add_res(pose)
                write_all(pose); vl.update(); n += 1
                dev = W.stale_deviation()
                resid = max([np.linalg.norm(v) * K * 1e3 for v in residuals(pose).values()] or [0.0])
                if WMODE == "stable" and dev < TOL_FRAME and resid < TOL_RES: break
            return n
        stale = write_all(pose); vl.update(); n = 1
        if mode == "fix":
            if stale: write_all(pose); vl.update(); n += 1
            for it in range(nit):
                if not ctrls: break
                old = {c: corr[c].copy() for c in ctrls}; add_res(pose)
                for c in ctrls: pb[c].location = Vector(tuple(np.array(pb[c].location) + corr[c] - old[c]))
                vl.update(); n += 1
        elif mode == "full":
            for it in range(nit):
                if ctrls: add_res(pose)
                write_all(pose); vl.update(); n += 1
        return n
    T = dict(solve=[], write_update=[], total=[]); passes = []
    E = dict(joint_worst=[], feet=[], drag=[], hand=[], solver_drag=[], solver_feet=[])
    M = dict(all_mean=[], all_max=[], foot=[], hand=[], drag=[], r_mean=[], r_max=[])
    iters = []; rej = []; capped = []; reach = []; jmax = {}; omax = {}; frot = []
    prev = None; jump = 0.0
    base_probe = probe.measure(pose, tgs[0], dj, pins) if (probe and with_probe) else None
    for k in range(STEPS):
        t0 = time.perf_counter()
        pose = sol.solve(pose, pins, (dj, tgs[k])); t1 = time.perf_counter()
        n = step(pose); t2 = time.perf_counter()
        T["solve"].append((t1 - t0) * 1e3); T["write_update"].append((t2 - t1) * 1e3); T["total"].append((t2 - t0) * 1e3); passes.append(n)
        iters.append(pose.iters); rej.append(pose.info.get("rejected", 0)); capped.append(bool(pose.info.get("capped", False)))
        if pose.info.get("reach"): reach.append(max(pose.info["reach"].values()))
        if with_probe:
            rd = {j: W.read_joint(j) for j in range(S.N) if "_end" not in S.names[j]}
            E["joint_worst"].append(max(np.linalg.norm(rd[j] - pose.P[j]) for j in rd))
            E["feet"].append(max(np.linalg.norm(rd[j] - p) for j, p in pins if S.names[j].startswith(("foot", "toe"))))
            E["drag"].append(np.linalg.norm(rd[dj] - tgs[k]))
            E["solver_drag"].append(np.linalg.norm(pose.P[dj] - tgs[k]))
            E["solver_feet"].append(max(np.linalg.norm(pose.P[j] - p) for j, p in pins if S.names[j].startswith(("foot", "toe"))))
            hp = [np.linalg.norm(rd[j] - p) for j, p in pins if S.names[j].startswith("hand")]
            if hp: E["hand"].append(max(hp))
            for j in rd: jmax[S.names[j]] = max(jmax.get(S.names[j], 0.0), float(np.linalg.norm(rd[j] - pose.P[j]) * 1e3))
            Rn_ = X["Rn"]
            for j in rd:
                b_ = S.org[j]; Mp = np.array(pb[b_].matrix)[:3, :3]; Rr = np.array(bones[b_].matrix_local)[:3, :3]
                D_ = Rn_ @ (Mp @ Rr.T) @ Rn_.T
                Rrel = D_.T @ pose.W[j]; a_ = math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(Rrel) - 1) / 2))))
                omax[S.names[j]] = max(omax.get(S.names[j], 0.0), a_)
                if S.names[j].startswith("foot"):
                    a2 = math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(D_) - 1) / 2)))); frot.append(a2)
            if probe:
                m = probe.measure(pose, tgs[k], dj, pins)
                M["all_mean"].append(m["all_mean"]); M["all_max"].append(m["all_max"])
                if m["rigid_max"] is not None: M["r_mean"].append(m["rigid_mean"]); M["r_max"].append(m["rigid_max"])
                if m["foot_slip_max"] is not None: M["foot"].append(m["foot_slip_max"])
                if m["hand_slip_max"] is not None and any(S.names[j].startswith("hand") for j, _ in pins): M["hand"].append(m["hand_slip_max"])
                if m["drag_mean"] is not None: M["drag"].append(m["drag_mean"])
    st = lambda a, s=1.0: dict(mean=round(float(np.mean(a)) * s, 3), p95=round(float(np.percentile(a, 95)) * s, 3), max=round(float(np.max(a)) * s, 3)) if len(a) else None
    out = dict(drag=dname, passes_per_step=round(float(np.mean(passes)), 2), solver_iters=dict(mean=round(float(np.mean(iters)), 2), max=int(max(iters))),
               solver_rejected_mean=round(float(np.mean(rej)), 3), solver_capped_pct=round(100 * float(np.mean(capped)), 1),
               ms=dict(solve_median=round(float(np.median(T["solve"])), 3), write_update_median=round(float(np.median(T["write_update"])), 3), total_median=round(float(np.median(T["total"])), 3), total_p95=round(float(np.percentile(T["total"], 95)), 3)))
    if reach: out["reach_ratio_max"] = round(float(max(reach)), 4)
    if with_probe:
        out["joint_mm"] = dict(worst_joint=st(E["joint_worst"], 1e3 * 1.0), feet_vs_pin=st(E["feet"], 1e3), drag_vs_target=st(E["drag"], 1e3), hands_vs_pin=st(E["hand"], 1e3) if E["hand"] else None,
                               solver_drag_vs_target=st(E["solver_drag"], 1e3), solver_feet_vs_pin=st(E["solver_feet"], 1e3))
        out["worst_joint_name"] = max(jmax, key=jmax.get) if jmax else None
        out["review_joint_mm_max"] = {k: round(v, 3) for k, v in sorted(jmax.items(), key=lambda x: -x[1])[:8]}
        out["review_orient_err_deg_max"] = {k: round(v, 2) for k, v in sorted(omax.items(), key=lambda x: -x[1])[:10]}
        out["review_foot_rot_deg_max"] = round(max(frot), 2) if frot else None
        if probe: out["mesh_worst_joints_mm"] = {S.names[j]: round(v, 2) for j, v in sorted(probe.byj.items(), key=lambda x: -x[1])[:5]}; probe.byj = {}
        if probe:
            out["mesh_mm"] = dict(vs_solver_mean=st(M["all_mean"]), vs_solver_max=st(M["all_max"]), rigid95_mean=st(M["r_mean"]) if M["r_mean"] else None, rigid95_max=st(M["r_max"]) if M["r_max"] else None, foot_slip_max=st(M["foot"]), hand_slip_max=st(M["hand"]) if M["hand"] else None, drag_landing_mean=st(M["drag"]) if M["drag"] else None,
                                  rest_baseline_all_max=None if base_probe is None else round(base_probe["all_max"], 4))
    return out

res["runs"] = []
try:
    tbest = {}
    for dn in DRAGS:
        if probe: probe.mods(False)
        if os.environ.get("NOPROBE") == "1":      # timing-only pass: no read-back, no mesh probe
            if probe: probe.mods(True)
            tms = [run_drag(dn, False) for _ in range(REPEATS)]
            r = tms[0]; r["ms"]["total_median_min_of_runs"] = round(min(t["ms"]["total_median"] for t in tms), 3); r["ms"]["runs"] = len(tms)
            res["runs"].append(r); print(KEY, SETTING, WMODE, dn, "timing only: ms %.2f (min of %d runs)" % (r["ms"]["total_median_min_of_runs"], len(tms)), flush=True); continue
        r = run_drag(dn, True)
        tm = []
        if probe: probe.mods(True)
        for rep in range(REPEATS if dn in ('D1', 'D5') else 1):
            r2 = run_drag(dn, False); tm.append(r2["ms"]["total_median"])
        r["ms"]["total_median_min_of_runs"] = round(min(tm), 3); r["ms"]["runs"] = len(tm)
        res["runs"].append(r)
        jm = r.get("joint_mm", {}); mm = r.get("mesh_mm") or {}
        print(KEY, SETTING, WMODE, dn, "passes %.2f it %.1f ms %.1f | joint worst %.2f | mesh %s | drag %.1f | foot %.2f" % (
            r["passes_per_step"], r["solver_iters"]["mean"], r["ms"]["total_median_min_of_runs"], jm["worst_joint"]["max"], (mm.get("vs_solver_max") or {}).get("max"), jm["drag_vs_target"]["mean"], jm["feet_vs_pin"]["max"]), flush=True)
except Exception as e:
    res["error"] = repr(e); res["trace"] = traceback.format_exc(); print(res["trace"])
json.dump(res, open(OUT, "w"), indent=1, default=str)
print("done")
