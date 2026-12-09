"""IK/FK switching with and without the add-on, and a generic 'copy the visual pose to the other chain's controls'
method that uses only the rig's own constraints and rest offsets (no add-on code). Also the solver-fit test: take a
target pose of the deform skeleton, reset the controls, fit them, measure the deform error.
usage: snapfit.py <out.json> [on]"""
import bpy, json, math, sys, os, random, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv import *
from mathutils import Vector, Matrix, Quaternion, Euler

A = args(); out = A[0]; ON = "on" in A[1:]
R = {"addon": False}
if ON:
    R["addon"] = enable_addon()
CFG = json.load(open("<work>/engines/mixamo/configs/mixamo__biped_light.json"))
rig = rig_obj(); activate(rig, "POSE"); pb = rig.pose.bones; DEF = deform(rig)
CTRL = {b.name for b in rig.data.bones if any(c.name == "CTRL" for c in b.collections)}
depth = {n: len(rig.data.bones[n].parent_recursive) for n in DEF}
LIMBS = {  # the rig description a kit would own: switch holder, deform chain, deform end
    "leg_L": ("Ctrl_Foot_IK_Left", ["mixamorig:LeftUpLeg", "mixamorig:LeftLeg"], "mixamorig:LeftFoot", "mixamorig:LeftToeBase", "Ctrl_Toe_IK_Left"),
    "leg_R": ("Ctrl_Foot_IK_Right", ["mixamorig:RightUpLeg", "mixamorig:RightLeg"], "mixamorig:RightFoot", "mixamorig:RightToeBase", "Ctrl_Toe_IK_Right"),
    "arm_L": ("Ctrl_Hand_IK_Left", ["mixamorig:LeftArm", "mixamorig:LeftForeArm"], "mixamorig:LeftHand", None, None),
    "arm_R": ("Ctrl_Hand_IK_Right", ["mixamorig:RightArm", "mixamorig:RightForeArm"], "mixamorig:RightHand", None, None),
}


def apply_cfg(vi, f=1.0):
    for c in CFG["variants"][vi]["controls"]:
        p = pb[c["bone"]]; ax = "XYZ".index(c["axis"])
        if c["channel"] == "location":
            l = p.location.copy(); l[ax] += c["amount"] * f; p.location = l
        else:
            e = p.rotation_euler.copy(); e[ax] += math.radians(c["amount"]) * f; p.rotation_euler = e


def switches(v):
    for n in SW:
        pb[n]["ik_fk_switch"] = v
    rig.update_tag(); upd(); upd()


def set_world(p, M, rot_only=False, it=6):
    """armature-space target; corrects matrix_basis assuming the bone's result is K @ basis (parents, Child Of)"""
    for _ in range(it):
        upd(); cur = p.matrix.copy()
        if rot_only:
            M = Matrix.Translation(cur.translation) @ M.to_quaternion().to_matrix().to_4x4()
        b = p.matrix_basis @ cur.inverted() @ M
        loc, rot, sca = b.decompose()
        p.location = loc
        if p.rotation_mode == "QUATERNION":
            p.rotation_quaternion = rot
        else:
            p.rotation_euler = rot.to_euler(p.rotation_mode, p.rotation_euler)
        p.scale = sca
    upd()


def ctrl_of(t):
    b = rig.data.bones[t]
    while b and b.name not in CTRL:
        b = b.parent
    return b.name if b else None


def active_con(d, mode):
    """the constraint that decides deform bone d in this mode (FK: the FK_* constraint if any; IK: IK_* ; else the only copy)"""
    cs = [c for c in pb[d].constraints if c.type in ("COPY_TRANSFORMS", "COPY_ROTATION") and c.subtarget]
    fk = [c for c in cs if c.name.lower().startswith("fk")]
    ik = [c for c in cs if c.name.lower().startswith("ik")]
    if mode == "FK" and fk:
        return fk[0]
    if mode == "IK" and ik:
        return ik[0]
    return cs[0] if cs and not fk and not ik else None


def rest_off(a, b):
    """offset of bone b in the frame of bone a at rest (armature space)"""
    return rig.data.bones[a].matrix_local.inverted() @ rig.data.bones[b].matrix_local


def fit_fk_like(target, mode, only=None):
    """copy the visual pose onto the controls the deform bones copy in this mode (direct copy constraints only)"""
    done = set()
    for d in sorted(DEF, key=lambda n: depth[n]):
        if only and d not in only:
            continue
        c = active_con(d, mode)
        if not c:
            continue
        t = c.subtarget; C = ctrl_of(t)
        if not C or C in done:
            continue
        Tdes = rig.matrix_world.inverted() @ target[d]
        Cdes = Tdes @ rest_off(C, t).inverted()
        set_world(pb[C], Cdes, rot_only=(c.type == "COPY_ROTATION"))
        done.add(C)
    return done


def pole_frame(h, k, a):
    x = (a - h).normalized(); y = (k - h) - x * (k - h).dot(x)
    if y.length < 1e-9:
        return None
    y.normalize(); z = x.cross(y)
    M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = k
    return M


REST = {}


def measure_rest():
    """deform and control matrices at the zero pose, IK mode (offsets for the IK fit)"""
    zero(rig); switches(0.0); upd()
    for n in [b.name for b in pb]:
        REST[n] = pb[n].matrix.copy()


def fit_ik(target):
    W = rig.matrix_world.inverted()
    for lim, (S, chain, end, toe, toectl) in LIMBS.items():
        # pole of this limb: the IK constraint whose chain contains this limb's mechanism bones
        side = S.split("_")[-1]; kind = "Leg" if "Foot" in S else "Arm"
        ikc = [c for b in pb for c in b.constraints if c.type == "IK" and b.name.endswith(side) and kind in b.name][0]
        P = ikc.pole_subtarget
        # end control: offset between the switch holder and the deform end at rest
        O = REST[S].inverted() @ REST[end]
        set_world(pb[S], W @ target[end] @ O.inverted())
        # foot-roll cursor and Ctrl_Foot_01 stay at zero (reset before the fit)
        # pole: same place relative to the hip-knee-ankle frame as at rest
        h0, k0, a0 = (REST[chain[0]].translation, REST[chain[1]].translation, REST[end].translation)
        F0 = pole_frame(h0, k0, a0); local = F0.inverted() @ REST[P].translation
        T = {n: W @ target[n] for n in (chain[0], chain[1], end)}
        F1 = pole_frame(T[chain[0]].translation, T[chain[1]].translation, T[end].translation)
        M = pb[P].matrix.copy(); M.translation = F1 @ local
        set_world(pb[P], M)
        if toe and toectl:
            Ot = REST[toectl].inverted() @ REST[toe]
            set_world(pb[toectl], W @ target[toe] @ Ot.inverted(), rot_only=True)


def rec():
    upd(); return {n: (rig.matrix_world @ pb[n].matrix).copy() for n in DEF}


def limb_err(A_, B_):
    return mdiff(A_, B_)


res = {}
measure_rest()
# ---------- switching
zero(rig); switches(0.0); apply_cfg(0); upd(); IKP = rec()
zero(rig); switches(1.0); apply_cfg(1); upd(); FKP = rec()

# IK -> FK
zero(rig); switches(0.0); apply_cfg(0); upd(); a = rec()
switches(1.0); res["ik_to_fk_plain_flip"] = mdiff(a, rec())
zero(rig); switches(0.0); apply_cfg(0); upd(); a = rec()
if not ON:
    t0 = time.perf_counter(); fit_fk_like(a, "FK"); t1 = time.perf_counter()
    switches(1.0); res["ik_to_fk_generic_copy_then_flip"] = mdiff(a, rec()); res["generic_ik_to_fk_ms"] = round((t1 - t0) * 1000, 2)
# FK -> IK
zero(rig); switches(1.0); apply_cfg(1); upd(); b = rec()
switches(0.0); res["fk_to_ik_plain_flip"] = mdiff(b, rec())
zero(rig); switches(1.0); apply_cfg(1); upd(); b = rec()
if not ON:
    t0 = time.perf_counter(); fit_ik(b); t1 = time.perf_counter()
    switches(0.0); res["fk_to_ik_generic_copy_then_flip"] = mdiff(b, rec()); res["generic_fk_to_ik_ms"] = round((t1 - t0) * 1000, 2)
    res["fk_to_ik_generic_per_bone_mm"] = {k: v for k, v in mdiff_bones(b, rec()).items() if v > 0.01}
    res["fk_to_ik_generic_per_bone_deg"] = {k: v for k, v in rdiff_bones(b, rec()).items() if v > 0.01}

# FK -> IK with the elbows bent the natural way (the config's FK forearm turn bends them backwards, see bend_check)
def fk_natural():
    zero(rig); switches(1.0); apply_cfg(1)
    for n in ("Ctrl_ForeArm_FK_Left", "Ctrl_ForeArm_FK_Right"):
        e = pb[n].rotation_euler.copy(); e.z = -e.z; pb[n].rotation_euler = e
    upd(); return rec()
b = fk_natural(); switches(0.0); res["fk_natural_elbows_to_ik_plain_flip"] = mdiff(b, rec())
res["fk_natural_elbows_to_ik_plain_flip_worst"] = sorted(mdiff_bones(b, rec()).items(), key=lambda kv: -kv[1])[:3]
if not ON:
    b = fk_natural(); fit_ik(b); switches(0.0); res["fk_natural_elbows_to_ik_generic"] = mdiff(b, rec())
zero(rig); switches(1.0); apply_cfg(1); upd(); b = rec(); switches(0.0)
res["fk_config_to_ik_plain_flip_worst"] = sorted(mdiff_bones(b, rec()).items(), key=lambda kv: -kv[1])[:3]
res["fk_config_to_ik_plain_flip_worst_deg"] = sorted(rdiff_bones(b, rec()).items(), key=lambda kv: -kv[1])[:3]

# ---------- solver fit: target poses of the deform skeleton, controls reset, then fitted
if not ON:
    random.seed(7)
    targets = {"config_ik_pose": IKP, "config_fk_pose": FKP}
    # a 'solver-like' pose: FK controls turned on all three axes (knee and elbow twist included) + spine/head
    zero(rig); switches(1.0)
    for p in pb:
        if p.name in CTRL and not p.name.startswith("Ctrl_Master") and "IK" not in p.name and "Pole" not in p.name and "Roll" not in p.name and "Foot_01" not in p.name:
            p.rotation_euler = Euler([random.uniform(-0.35, 0.35) for _ in range(3)])
    pb["Ctrl_Hips"].location = (0.03, 0.05, -0.02); upd(); targets["random_3axis_fk_pose"] = rec()
    # same, but knees/elbows only bend about their hinge axis (X of the FK controls)
    for n in ("Ctrl_Leg_FK_Left", "Ctrl_Leg_FK_Right", "Ctrl_ForeArm_FK_Left", "Ctrl_ForeArm_FK_Right"):
        e = pb[n].rotation_euler.copy(); pb[n].rotation_euler = (e.x, 0, 0) if "Leg" in n else (0, 0, e.z)
    upd(); targets["random_hinge_fk_pose"] = rec()
    fits = {}
    for tn, T in targets.items():
        for mode in ("FK", "IK"):
            zero(rig); switches(1.0 if mode == "FK" else 0.0)
            t0 = time.perf_counter()
            fit_fk_like(T, mode)
            if mode == "IK":
                fit_ik(T)
            ms = (time.perf_counter() - t0) * 1000
            E = rec()
            per = mdiff_bones(T, E)
            worst = sorted(per.items(), key=lambda kv: -kv[1])[:4]
            rot = {k: v for k, v in rdiff_bones(T, E).items() if v > 0.01}
            fits[f"{tn}__fit_{mode}"] = {"err": mdiff(T, E), "worst_bones_mm": worst, "rot_err_deg": rot, "ms": round(ms, 1)}
    res["fit"] = fits
    # bone lengths: does the deform skeleton keep its rest lengths in every pose (no stretch)?
    lens = []
    for T in targets.values():
        for n in DEF:
            b = rig.data.bones[n]
            if b.parent and b.use_connect:
                L0 = (b.head_local - b.parent.head_local).length
                L1 = ((T[n].translation) - (T[b.parent.name].translation)).length
                lens.append(abs(L1 - L0) * 1000)
    res["max_joint_distance_change_mm_over_target_poses"] = round(max(lens), 4) if lens else None
R["res"] = res
dump(R, out)
print("SNAPFIT", json.dumps(res, indent=0, default=str)[:4000])
