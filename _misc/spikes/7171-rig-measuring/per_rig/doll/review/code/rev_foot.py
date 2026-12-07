"""REVIEW follow-up of the write-back test: why do the doll's feet and toes not reach the targets through the rule-R controls?
Left leg only. Cases (each 3 random seeds):
  F1  legs at rest, foot and toe get a random relative rotation (10 / 20 / 30 deg), unknowns: heelroll (+ foot own twist), Bone.013 (+ toe own twist)
  F2  thigh and shin rotated 20 deg (posed through lap.L / leg.L), foot and toe keep their rest orientation relative to the shin
  F3  as F2, plus the foot IK control's location (footcontrol.L, 3 unknowns) as an extra unknown for the foot
Also: hierarchy and head positions of the foot-roll bones against the ankle.
usage: bforartists -b --factory-startup --python rev_foot.py -- <out.json>"""
import sys, os, json, math, random
sys.dont_write_bytecode = True
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/code")
import bpy, numpy as np
from mathutils import Matrix, Quaternion, Vector
import rigload
OUT = rigload.args()[0]
rigload.open_rig("doll"); rig = rigload.find_armature()
for o in bpy.data.objects:
    if o.type == 'MESH':
        try: o.hide_viewport = True
        except Exception: pass
vl = bpy.context.view_layer; PB = rig.pose.bones
SC = float(np.mean([rig.matrix_world.to_scale()[i] for i in range(3)]))
def mats(names):
    vl.update(); e = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()); return {n: e.pose.bones[n].matrix.copy() for n in names}
def norm3(M):
    R = M.to_3x3(); return Matrix([R.col[i].normalized() for i in range(3)]).transposed()
def rotvec(Ra, Rb):
    q = (Ra @ Rb.transposed()).to_quaternion(); ax, an = q.to_axis_angle()
    if an > math.pi: an -= 2 * math.pi
    return np.array(ax) * an
def getR(p): return p.rotation_quaternion.to_matrix() if p.rotation_mode == 'QUATERNION' else p.rotation_euler.to_matrix()
def setR(p, R):
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = R.to_quaternion()
    else: p.rotation_euler = R.to_euler(p.rotation_euler.order, p.rotation_euler)
SAVED = {p.name: (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler)) for p in PB}
def restore():
    for p in PB: s = SAVED[p.name]; p.location = s[0]; p.rotation_quaternion = s[1]; p.rotation_euler = s[2]
res = {}
chain = []; b = rig.data.bones["IKfoot.L"]
while b: chain.append(b.name); b = b.parent
res["IKfoot.L_parents"] = chain
chain = []; b = rig.data.bones["IKtoe.L"]
while b: chain.append(b.name); b = b.parent
res["IKtoe.L_parents"] = chain
restore(); M0 = mats([p.name for p in PB])
ank = M0["foot.L"].translation
res["dist_to_ankle_mm"] = {n: round(1000 * SC * (M0[n].translation - ank).length, 1) for n in ("heelroll.L", "toeroll.L", "footroll.L", "heelsidel.L", "heelsider.L", "footcontrol.L", "IKfoot.L", "IKtoe.L", "Bone.013", "Toe.L")}
res["ankle_to_IKfoot_vs_foot_tail_mm"] = round(1000 * SC * (M0["IKfoot.L"].translation - (M0["foot.L"] @ Vector((0, rig.data.bones["foot.L"].length, 0, 1))).to_3d()).length, 2)

def solve(joints, T, unknowns, iters=25, sweeps=4):
    def resid(b):
        m = mats([b])[b]; return np.array(list(rotvec(norm3(T[b]), norm3(m))))
    def get(u): p = PB[u[0]]; return p.location.copy() if u[1] == "loc" else getR(p).copy()
    def put(u, base, x):
        p = PB[u[0]]
        if u[1] == "loc": p.location = base + Vector(x) / SC * 0.1        # 1 unit = 10 cm
        else:
            n = float(np.linalg.norm(x)); setR(p, base @ (Quaternion(Vector(x / n), n).to_matrix() if n > 1e-12 else Matrix.Identity(3)))
    for sw in range(sweeps):
        for b in joints:
            U = unknowns[b]
            for it in range(iters):
                r = resid(b)
                if np.linalg.norm(r) < 1e-6: break
                bases = [get(u) for u in U]; J = []
                for k, u in enumerate(U):
                    for a in range(3):
                        x = np.zeros(3); x[a] = 1e-3; put(u, bases[k], x); J.append((resid(b) - r) / 1e-3); put(u, bases[k], np.zeros(3))
                J = np.array(J).T
                dx = np.linalg.lstsq(J.T @ J + 1e-6 * np.eye(J.shape[1]), -J.T @ r, rcond=None)[0]
                step = 1.0; ok = False
                while step > 1e-4:
                    for k, u in enumerate(U): put(u, bases[k], step * dx[3 * k:3 * k + 3])
                    if np.linalg.norm(resid(b)) < np.linalg.norm(r): ok = True; break
                    step *= 0.5
                if not ok:
                    for k, u in enumerate(U): put(u, bases[k], np.zeros(3))
                    break
    m = mats(joints); out = {b: round(math.degrees(float(np.linalg.norm(rotvec(norm3(T[b]), norm3(m[b]))))), 3) for b in joints}
    return out

def run(case, seed, deg):
    restore(); rnd = random.Random(seed)
    def rax(): return Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
    if case in ("F2", "F3"):        # pose the leg through its FK controls first
        for c in ("lap.L", "leg.L"): setR(PB[c], getR(PB[c]) @ Quaternion(rax(), math.radians(20)).to_matrix())
    M = mats(["leg.L", "foot.L", "Toe.L"]); M0_ = M0
    rf = Matrix.Rotation(math.radians(deg), 4, rax()) if case == "F1" else Matrix.Identity(4)
    rt = Matrix.Rotation(math.radians(deg), 4, rax()) if case == "F1" else Matrix.Identity(4)
    T = {}
    T["foot.L"] = M["leg.L"] @ M0_["leg.L"].inverted() @ M0_["foot.L"] @ rf
    T["Toe.L"] = T["foot.L"] @ M0_["foot.L"].inverted() @ M0_["Toe.L"] @ rt
    out = {}
    for nm, U in (("R", {"foot.L": [("heelroll.L", "rot")], "Toe.L": [("Bone.013", "rot")]}),
                  ("R+twist", {"foot.L": [("heelroll.L", "rot"), ("foot.L", "rot")], "Toe.L": [("Bone.013", "rot"), ("Toe.L", "rot")]}),
                  ("R+twist+footIK", {"foot.L": [("heelroll.L", "rot"), ("foot.L", "rot"), ("footcontrol.L", "loc")], "Toe.L": [("Bone.013", "rot"), ("Toe.L", "rot")]})):
        if case != "F3" and nm == "R+twist+footIK": continue
        if case == "F3" and nm != "R+twist+footIK": continue
        saved_leg = {c: getR(PB[c]).copy() for c in ("lap.L", "leg.L")}
        for c in ("heelroll.L", "foot.L", "Bone.013", "Toe.L", "footcontrol.L"): s = SAVED[c]; PB[c].location = s[0]; PB[c].rotation_quaternion = s[1]; PB[c].rotation_euler = s[2]
        out[nm] = solve(["foot.L", "Toe.L"], T, U)
    restore()
    return out
F = {}
for case in ("F1", "F2", "F3"):
    for deg in ((10, 20, 30) if case == "F1" else (0,)):
        for seed in (1, 2, 3):
            o = run(case, seed, deg); F["%s|%d|%d" % (case, deg, seed)] = o
            print(case, deg, seed, o, flush=True)
res["F"] = F
json.dump(res, open(OUT, "w"), indent=1)
print(json.dumps({k: res[k] for k in res if k != "F"}, indent=1))
