"""REVIEW live probes on the wooden doll (Blender, headless). Nothing is saved; the library file is only read (data blocks, as rigload does).
A  constraints and drivers (what the rig really holds)
B  foot / toe controls: rotate each candidate about its 3 local axes at 0.05 / 0.2 / 0.4 / 0.8 rad; world angle of the foot and toe bones,
   ratio, twist part (about the bone's own Y) and head displacement. Tests 'foot only twists', 'heelroll flexes', 'ratio 1.12/1.21', linearity.
C  switches found generically from the driver graph: flip each source alone; which deform bones lose their 1:1 FK response, which move,
   which constraint influences change; translate the IK targets to see whether the IK works (incl. the right arm).
D  write-back test ("would a solver work"): random 22-joint target poses (FK on the truth skeleton, 20 deg per joint, hips moved),
   reached only through the controls each variant names (truth, V0, V1, R, LOO pick, R + own-axis twist on foot and toe),
   by Gauss-Newton on finite differences of the evaluated rig. Reports the orientation (deg) and head position (mm) left per joint.
usage: bforartists -b --factory-startup --python rev_live.py -- <picks.json> <out.json>"""
import sys, os, json, math, time, random
sys.dont_write_bytecode = True
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/code")
import bpy, numpy as np
from mathutils import Matrix, Quaternion, Vector
import rigload
args = rigload.args(); picks = json.load(open(args[0])); OUT = args[1]
info = rigload.open_rig("doll"); rig = rigload.find_armature()
for o in bpy.data.objects:
    if o.type == 'MESH':
        try: o.hide_viewport = True
        except Exception: pass
vl = bpy.context.view_layer; PB = rig.pose.bones
SC = float(np.mean([rig.matrix_world.to_scale()[i] for i in range(3)]))
res = dict(info=info, armature=rig.name, scale=SC)
def ev():
    vl.update(); e = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()); return e
def mats(names):
    e = ev(); return {n: e.pose.bones[n].matrix.copy() for n in names}
def norm3(M):
    R = M.to_3x3(); return Matrix([R.col[i].normalized() for i in range(3)]).transposed()
def rotvec(Ra, Rb):            # rotation taking Rb to Ra, world (armature) frame, as a rotation vector
    q = (Ra @ Rb.transposed()).to_quaternion(); ax, an = q.to_axis_angle()
    if an > math.pi: an -= 2 * math.pi
    return np.array(ax) * an
def getR(p):
    if p.rotation_mode == 'QUATERNION': return p.rotation_quaternion.to_matrix()
    if p.rotation_mode == 'AXIS_ANGLE': a = p.rotation_axis_angle; return Quaternion(Vector(a[1:]), a[0]).to_matrix()
    return p.rotation_euler.to_matrix()
def setR(p, R):
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = R.to_quaternion()
    elif p.rotation_mode == 'AXIS_ANGLE': ax, an = R.to_quaternion().to_axis_angle(); p.rotation_axis_angle = (an, ax[0], ax[1], ax[2])
    else: p.rotation_euler = R.to_euler(p.rotation_euler.order, p.rotation_euler)
def reset_pose():
    for p in PB:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)
# the file's own pose: keep it (switch sliders etc. may sit at a value); record and restore it instead of zeroing
SAVED = {p.name: (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle), tuple(p.scale)) for p in PB}
def restore():
    for p in PB:
        s = SAVED[p.name]; p.location = s[0]; p.rotation_quaternion = s[1]; p.rotation_euler = s[2]; p.rotation_axis_angle = s[3]; p.scale = s[4]
res["nonrest_in_file"] = {n: s for n, s in SAVED.items() if any(abs(x) > 1e-6 for x in s[0]) or any(abs(a - b) > 1e-6 for a, b in zip(s[1], (1, 0, 0, 0)))}

# ---------------- A
cons = []
for p in PB:
    for c in p.constraints:
        d = dict(bone=p.name, type=c.type, name=c.name, influence=round(c.influence, 4), mute=c.mute)
        for a in ("subtarget", "pole_subtarget", "chain_count", "use_tail", "use_rotation", "use_stretch", "target_space", "owner_space", "mix_mode"):
            if hasattr(c, a): d[a] = getattr(c, a)
        cons.append(d)
res["constraints"] = cons
drv = []
if rig.animation_data:
    for fc in rig.animation_data.drivers:
        dr = fc.driver
        drv.append(dict(path=fc.data_path, type=dr.type, expr=dr.expression, vars=[dict(name=v.name, type=v.type, targets=[dict(bone=t.bone_target, ttype=t.transform_type, space=t.transform_space, path=t.data_path) for t in v.targets]) for v in dr.variables]))
res["drivers"] = drv

# ---------------- B
DEF_FOOT = ["foot.L", "Toe.L", "leg.L", "foot.R", "toe.R", "leg.R.001"]
CANDS = ["foot.L", "Toe.L", "heelroll.L", "Bone.013", "toeroll.L", "footroll.L", "heelsidel.L", "heelsider.L", "footcontrol.L", "IKfoot.L",
         "foot.R", "toe.R", "heelroll.R.001", "Bone.014"]
CANDS = [c for c in CANDS if c in PB]
restore(); M0 = mats(DEF_FOOT)
B = []
for c in CANDS:
    p = PB[c]; R0 = getR(p).copy()
    for ax in range(3):
        for a in (0.05, 0.2, 0.4, 0.8):
            setR(p, R0 @ Quaternion(Vector([1.0 if i == ax else 0.0 for i in range(3)]), a).to_matrix())
            M = mats(DEF_FOOT); setR(p, R0)
            row = dict(ctrl=c, axis="XYZ"[ax], angle=a)
            for b in DEF_FOOT:
                rv = rotvec(norm3(M[b]), norm3(M0[b])); ang = float(np.linalg.norm(rv))
                ylocal = norm3(M0[b]).col[1]; tw = float(np.dot(rv, np.array(ylocal)))
                dh = (M[b].translation - M0[b].translation).length * SC
                row[b] = dict(deg=round(math.degrees(ang), 2), ratio=round(ang / a, 3), twist_deg=round(math.degrees(tw), 2), head_mm=round(1000 * dh, 2))
            B.append(row)
restore(); ev()
res["B_foot"] = B

# ---------------- C  switches, generic: sources = bone transform channels read by drivers
srcs = sorted({(t["bone"], t["ttype"]) for d in drv for v in d["vars"] for t in v["targets"] if t["bone"]})
res["switch_sources"] = srcs
DEFB = [b.name for b in rig.data.bones if b.use_deform]
RPICK = {picks["bones"][j]: picks["R"][j] for j in picks["bones"] if picks["R"][j]}
def own_response(state_fn):
    """for each joint bone: ratio of its world rotation to a 0.05 rad nudge of its rule-R control, median over the 3 axes"""
    out = {}
    for b, c in RPICK.items():
        state_fn(); M0_ = mats([b]); R0 = getR(PB[c]).copy(); rr = []
        for ax in range(3):
            setR(PB[c], R0 @ Quaternion(Vector([1.0 if i == ax else 0.0 for i in range(3)]), 0.05).to_matrix())
            M = mats([b]); setR(PB[c], R0)
            rr.append(float(np.linalg.norm(rotvec(norm3(M[b]), norm3(M0_[b])))) / 0.05)
        out[b] = sorted(rr)
    restore(); return out
def infl():
    e = ev(); return {(p.name + ":" + c.name): round(e.pose.bones[p.name].constraints[c.name].influence, 3) for p in PB for c in p.constraints}
base_resp = own_response(restore); base_inf = infl(); restore(); base_m = mats(DEFB)
C = []
for bone, ttype in srcs:
    ch = {"LOC_X": ("location", 0), "LOC_Y": ("location", 1), "LOC_Z": ("location", 2)}.get(ttype)
    if not ch: C.append(dict(src=bone, ttype=ttype, note="not a location channel, not flipped")); continue
    def flip(bone=bone, ch=ch):
        restore(); v = list(getattr(PB[bone], ch[0])); v[ch[1]] = 1.0; setattr(PB[bone], ch[0], v)
    flip(); fi = infl(); m = mats(DEFB)
    moved = sorted(b for b in DEFB if (m[b].translation - base_m[b].translation).length * SC > 1e-4 or float(np.linalg.norm(rotvec(norm3(m[b]), norm3(base_m[b])))) > 1e-3)
    r = own_response(flip)
    lost = sorted(b for b in r if abs(np.median(r[b]) - np.median(base_resp[b])) > 0.2 or abs(max(r[b]) - max(base_resp[b])) > 0.2)
    C.append(dict(src=bone, ttype=ttype, influence_changed={k: (base_inf[k], v) for k, v in fi.items() if abs(v - base_inf[k]) > 1e-3},
                  deform_bones_moved_by_flip=moved, fk_response_changed={b: (base_resp[b], r[b]) for b in lost}))
restore()
res["C_switch"] = C
res["C_base_resp"] = base_resp
# IK targets: translate by 5 cm (armature units / scale) in the default state and with each switch at 1
TGT = [t for t in ("handIK.L", "elbow.L", "handIK.R.001", "elbow.R.001", "Bone.004", "kneetarget.L", "footcontrol.L") if t in PB]
def move_test(state_fn):
    out = {}
    for t in TGT:
        state_fn(); m0 = mats(DEFB); p = PB[t]; l0 = p.location.copy()
        best = {}
        for ax in range(3):
            v = l0.copy(); v[ax] += 0.05 / SC; p.location = v; m = mats(DEFB); p.location = l0
            for b in DEFB:
                d = max((m[b].translation - m0[b].translation).length * SC * 1000, math.degrees(float(np.linalg.norm(rotvec(norm3(m[b]), norm3(m0[b]))))))
                if d > 0.5: best[b] = max(best.get(b, 0), round(d, 1))
        out[t] = best
    restore(); return out
res["C_ik_default"] = move_test(restore)
for bone, ttype in srcs:
    def flip(bone=bone):
        restore(); v = list(PB[bone].location); v[0] = 1.0; PB[bone].location = v
    res["C_ik_%s_on" % bone] = move_test(flip)
restore()

# ---------------- D  write-back
skel = json.load(open("D:/bfa_spikes_work/7175-settings/tmp/skel_doll_after.json"))
JN = skel["names"]; JP = skel["parent"]; BONE = dict(zip(JN, skel["org"]))
JOINTS = [j for j in JN if picks["truth"].get(j) is not None or j in ("hips",)]
JOINTS = [j for j in JN if j in picks["bones"] and picks["bones"][j] and not (j == "spine3")]
allb = sorted({BONE[j] for j in JOINTS})
def solve(variant, targets, iters=12, sweeps=3, log=None):
    restore()
    ctl = {j: picks[variant][j] for j in JOINTS} if variant in picks else None
    plus = variant.endswith("+twist"); base = variant.replace("+twist", "")
    ctl = {j: picks[base][j] for j in JOINTS}
    body = picks["body"][base]
    T = targets; neval = [0]
    def unknowns(j):
        u = []
        if j == "hips": u.append((body, "loc"))
        if ctl[j]: u.append((ctl[j], "rot"))
        if plus and j.startswith("foot"): u.append((BONE[j], "rot"))       # foot.L / foot.R own-axis twist
        if plus and j.startswith("toe"): u.append((BONE[j], "rot"))
        return [x for i, x in enumerate(u) if x not in u[:i]]
    def resid(j):
        b = BONE[j]; m = mats([b])[b]; neval[0] += 1
        r = list(rotvec(norm3(T[b]), norm3(m)))
        if j == "hips": r += list((np.array(T[b].translation) - np.array(m.translation)) * SC / 0.05)   # 5 cm counts like 1 rad
        return np.array(r)
    def get(u):
        p = PB[u[0]]; return (p.location.copy() if u[1] == "loc" else getR(p).copy())
    def put(u, base_, x):
        p = PB[u[0]]
        if u[1] == "loc": p.location = base_ + Vector(x) / SC
        else:
            n = float(np.linalg.norm(x)); setR(p, base_ @ (Quaternion(Vector(x / n), n).to_matrix() if n > 1e-12 else Matrix.Identity(3)))
    for sw in range(sweeps):
        for j in JOINTS:
            U = unknowns(j)
            if not U: continue
            for it in range(iters):
                r = resid(j)
                if np.linalg.norm(r) < 1e-5: break
                bases = [get(u) for u in U]; J = []
                for k, u in enumerate(U):
                    for a in range(3):
                        x = np.zeros(3); x[a] = 1e-3; put(u, bases[k], x); J.append((resid(j) - r) / 1e-3); put(u, bases[k], np.zeros(3))
                J = np.array(J).T
                dx = np.linalg.lstsq(J.T @ J + 1e-6 * np.eye(J.shape[1]), -J.T @ r, rcond=None)[0]
                step = 1.0; ok = False
                while step > 1e-3:
                    for k, u in enumerate(U): put(u, bases[k], step * dx[3 * k:3 * k + 3])
                    if np.linalg.norm(resid(j)) < np.linalg.norm(r): ok = True; break
                    step *= 0.5
                if not ok:
                    for k, u in enumerate(U): put(u, bases[k], np.zeros(3))
                    break
    m = mats(allb); out = {}
    for j in JOINTS:
        b = BONE[j]
        out[j] = dict(ctrl=ctl[j], deg=round(math.degrees(float(np.linalg.norm(rotvec(norm3(T[b]), norm3(m[b]))))), 3),
                      mm=round(1000 * SC * (T[b].translation - m[b].translation).length, 3))
    restore()
    return out, neval[0]
def make_target(seed, deg=20.0, move=(0.04, 0.02, -0.05)):
    rnd = random.Random(seed); restore(); M0_ = mats(allb); T = {}
    for i, j in enumerate(JN):
        if j not in JOINTS: continue
        b = BONE[j]
        ax = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized(); Rl = Matrix.Rotation(math.radians(deg), 4, ax)
        if j == "hips": T[b] = Matrix.Translation(Vector(move) / SC) @ M0_[b] @ Rl; continue
        p = JP[i]
        while JN[p] not in JOINTS: p = JP[p]
        pb = BONE[JN[p]]
        T[b] = T[pb] @ M0_[pb].inverted() @ M0_[b] @ Rl
    return T
D = {}
for seed in (1, 2, 3):
    T = make_target(seed)
    for v in ("truth", "V0", "V1", "R", "LOO_a", "R+twist", "truth+twist"):
        if v == "truth+twist":
            # truth controls plus the foot-roll controls that rule R found (what an animator would need on top of the truth table)
            picks["truthroll"] = dict(picks["truth"]); picks["body"]["truthroll"] = "waist.001"
            for j in ("foot_L", "toe_L", "foot_R", "toe_R"): picks["truthroll"][j] = picks["R"][j]
            vv = "truthroll+twist"
        else: vv = v
        t0 = time.time(); o, n = solve(vv, T)
        bad = {j: x for j, x in o.items() if x["deg"] > 1.0 or x["mm"] > 1.0}
        D["%s|seed%d" % (v, seed)] = dict(per_joint=o, n_bad=len(bad), bad=bad, evals=n, sec=round(time.time() - t0, 1))
        print("D", v, seed, "joints off (>1 deg or >1 mm):", len(bad), {j: (x["ctrl"], x["deg"], x["mm"]) for j, x in bad.items()}, flush=True)
res["D_writeback"] = D
json.dump(res, open(OUT, "w"), indent=1, default=str)
print("done")
