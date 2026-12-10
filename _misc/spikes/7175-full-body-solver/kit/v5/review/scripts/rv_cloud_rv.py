"""Review harness (own code). Imports the puppet kit under test from <code dir> and drives it the way the kit's operator does (press with the read pose,
moves with a write and one update each, release = fit), on the review's copy of the CloudRig light biped. Measures on the rig itself.

bforartists -b --factory-startup rig_copy.blend --python rv.py -- <code dir> <map.json> <test> <out.json> [k=v ...]

tests: regress  drags from own starts in every spine state (hand, chest, hips, foot; 0.06 H, 2 mm, 1 mm, 0.1 mm)
       moves    the same hand drag split into 1, 2, 5, 10, 20, 40 moves (shows whether the error compounds per write)
       anim     keyed animation, drags at keys and between keys, the key step, every frame compared
       switch   Spine_ik keyed 1 -> 0 over time: drags at frames in each state and in between, every frame compared
       fit      kit-style FK fit (reach 0.5), spine in FK state
measurement bones: the deform bones of the tester's map T (the same for every map), so the maps are measured alike.
"""
import sys, os, json, math, time
A = sys.argv[sys.argv.index("--") + 1:]
CODE, MAP, TEST, OUT = A[0].replace("\\", "/"), A[1], A[2], A[3]
OPT = dict(a.split("=", 1) for a in A[4:] if "=" in a)
for p in (CODE + "/solver", CODE):
    if p not in sys.path: sys.path.insert(0, p)
import bpy
import numpy as np
from mathutils import Euler, Vector, Matrix, Quaternion
import puppet as pp

sc = bpy.context.scene
R = pp.Rig(MAP, os.environ.get("TEMP", "."))
S = R.S; ob = R.ob; PB = ob.pose.bones; H = R.height; K = R.K
SLV = R.make_solver()
MESH = [bpy.data.objects[n] for n in R.map["meshes"]]
# fixed measurement points: the tester's map T joint bones (deform bones), independent of the map under test
MEAS = {}
for j, (b, e) in dict(hips=("DEF-Hips", "head"), spine1=("DEF-Spine", "head"), spine2=("DEF-Chest", "head"), neck=("DEF-Neck", "head"), head=("DEF-Head", "head"),
                      head_end=("DEF-Head", "tail"), clav_L=("DEF-Shoulder.L", "head"), uarm_L=("DEF-UpperArm_1.L", "head"), farm_L=("DEF-Forearm_1.L", "head"),
                      hand_L=("DEF-Hand.L", "head"), hand_end_L=("DEF-Hand.L", "tail"), thigh_L=("DEF-Thigh_1.L", "head"), shin_L=("DEF-Knee_1.L", "head"),
                      foot_L=("DEF-Foot.L", "head"), toe_L=("DEF-Toes.L", "head"), toe_end_L=("DEF-Toes.L", "tail")).items():
    MEAS[j] = (b, e)
    if j.endswith("_L"): MEAS[j[:-2] + "_R"] = (b.replace(".L", ".R"), e)
JN = list(MEAS.keys())
FWD, LAT, UP = R.fwd, R.lat, R.up
SPINE_FK = ["FK-Spine", "FK-Chest", "FK-Hips"]


def log(*a): print(*a, flush=True)


def rigP():
    Mw = np.array(ob.matrix_world)
    out = {}
    for j, (b, e) in MEAS.items():
        p = PB[b]; v = np.array(p.head if e == "head" else p.tail); out[j] = Mw[:3, :3] @ v + Mw[:3, 3]
    return out


def bone_rot(b):
    M = np.array(PB[b].matrix)[:3, :3]; return M / np.linalg.norm(M, axis=0)


def mesh():
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in MESH:
        ev = o.evaluated_get(dg); n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
        Mo = np.array(o.matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
    return np.concatenate(out)


def channels():
    d = {}
    for p in PB:
        d[p.name] = np.concatenate([np.array(p.location), np.array(p.matrix_basis.to_quaternion()), np.array(p.scale)])
    return d


def basis_angle(b):
    return math.degrees(PB[b].matrix_basis.to_quaternion().angle)


def qang(a, b):
    d = abs(float(np.dot(a, b)) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12)); return math.degrees(2 * math.acos(min(1.0, d)))


# ---------------------------------------------------------------------------------------------------------------- starts
PROPS0 = {k: PB["Properties"][k] for k in PB["Properties"].keys() if isinstance(PB["Properties"][k], (int, float))}


def reset():
    R.clear_animation()
    for p in PB:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)
    for k, v in PROPS0.items(): PB["Properties"][k] = v
    sc.frame_set(1); R.vl.update()


def apply(ops):
    """ops: ('rot', bone, 'X'|'Y'|'Z', deg) adds to the Euler channel; ('loc', bone, (x,y,z) m in the bone's basis); ('prop', name, value)"""
    for op in ops:
        if op[0] == "rot":
            p = PB[op[1]]; e = list(p.rotation_euler); e["XYZ".index(op[2])] += math.radians(op[3]); p.rotation_euler = e
        elif op[0] == "loc":
            p = PB[op[1]]; p.location = Vector(p.location) + Vector(op[2])
        elif op[0] == "wloc":            # world move of a control in metres, converted to its basis
            p = PB[op[1]]; M = np.array(p.matrix); Bm = np.array(p.matrix_basis); base = M @ np.linalg.inv(Bm)
            d = np.linalg.inv(base[:3, :3]) @ np.array(op[2]); p.location = Vector(np.array(p.location) + d)
        elif op[0] == "prop":
            PB["Properties"][op[1]] = op[2]
    ob.update_tag(); R.vl.update()          # a custom property set from Python does not tag the object: without the tag the switch drivers keep their old value


IKALL = [("prop", "ik_left_arm", 1.0), ("prop", "ik_right_arm", 1.0), ("prop", "ik_left_leg", 1.0), ("prop", "ik_right_leg", 1.0)]
FKALL = [("prop", "ik_left_arm", 0.0), ("prop", "ik_right_arm", 0.0), ("prop", "ik_left_leg", 0.0), ("prop", "ik_right_leg", 0.0)]
SIK = lambda v: [("prop", "Spine_ik", v)]
mm = 1e-3
STARTS = {
    # stored IK spine state (Spine_ik 1, limbs IK as stored)
    "ik_rest": SIK(1.0),
    "ik_chst_x15_z-10": SIK(1.0) + [("rot", "CHST-Spine", "X", 15), ("rot", "CHST-Spine", "Z", -10)],
    "ik_hip_y12_torso_down30": SIK(1.0) + [("rot", "HIP-Spine", "Y", 12), ("wloc", "TORSO-Spine", (0, 0, -0.030))],
    "ik_ikchest_fwd20": SIK(1.0) + [("wloc", "IK-Chest", (0, -0.020, 0))],
    "ik_hipslower_x-10": SIK(1.0) + [("rot", "HipsLower-Spine", "X", -10)],
    # both spine sets posed at once (the FK values sit under the override in the IK state)
    "both_ik": SIK(1.0) + [("rot", "FK-Spine", "X", 20), ("rot", "FK-Chest", "Y", 15), ("rot", "CHST-Spine", "X", -10), ("rot", "CHST-Spine", "Z", 8)],
    "both_fk": SIK(0.0) + [("rot", "FK-Spine", "X", 20), ("rot", "FK-Chest", "Y", 15), ("rot", "CHST-Spine", "X", -10), ("rot", "CHST-Spine", "Z", 8)],
    # the switch in between (a blend, as on the frames of a keyed switch)
    "mid03_both": SIK(0.3) + [("rot", "FK-Spine", "X", 12), ("rot", "CHST-Spine", "X", -8)],
    "mid05_both": SIK(0.5) + [("rot", "FK-Spine", "X", 12), ("rot", "CHST-Spine", "X", -8)],
    "mid07_both": SIK(0.7) + [("rot", "FK-Spine", "X", 12), ("rot", "CHST-Spine", "X", -8)],
    "mid05_rest": SIK(0.5),
    # FK spine state
    "fk_rest": SIK(0.0),
    "fk_spine_x12_chest_z8": SIK(0.0) + [("rot", "FK-Spine", "X", 12), ("rot", "FK-Chest", "Z", 8)],
    # body control turned and tilted
    "turn40_tilt12_ik": SIK(1.0) + [("rot", "TORSO-Spine", "Z", 40), ("rot", "TORSO-Spine", "X", 12)],
    "turn40_tilt12_fk": SIK(0.0) + [("rot", "TORSO-Spine", "Z", 40), ("rot", "TORSO-Spine", "X", 12)],
    "turn-120_tilt-8_fk": SIK(0.0) + [("rot", "TORSO-Spine", "Z", -120), ("rot", "TORSO-Spine", "Y", -8)],
    # moved control locations
    "loc_fk": SIK(0.0) + FKALL + [("loc", "FK-UpperArm.R", (0, 0.025, 0.01)), ("loc", "FK-Forearm.R", (0.0, 0.0, 0.015)), ("loc", "FK-Thigh.L", (0.0, 0.0, 0.035)),
                                   ("loc", "FK-Spine", (0.02, 0, 0)), ("loc", "FK-Neck", (0, 0, 0.015))],
    "loc_knee_up40": SIK(0.0) + FKALL + [("wloc", "FK-Knee.R", (0, 0, 0.040))],
    "loc_foot_fwd30": SIK(0.0) + FKALL + [("wloc", "FK-Foot.L", tuple(-np.array([0, 1.0, 0]) * 0.030))],
    "loc_ik": SIK(1.0) + [("wloc", "IK-Hand.R", (0.02, -0.05, 0.03)), ("wloc", "POLE-Arm.R", (0, 0.08, 0)), ("wloc", "IK-Foot.L", (0.0, -0.04, 0.0)),
                          ("wloc", "CHST-Spine", (0.0, -0.015, 0.0))],
    # IK and FK limbs mixed
    "mixed_ikspine": SIK(1.0) + [("prop", "ik_left_arm", 0.0), ("prop", "ik_right_leg", 0.0), ("rot", "FK-UpperArm.L", "X", 25), ("rot", "FK-Forearm.L", "X", 30),
                                 ("rot", "FK-Thigh.R", "X", -20), ("rot", "FK-Knee.R", "X", 25), ("wloc", "IK-Hand.R", (0.0, -0.06, 0.05)), ("wloc", "IK-Foot.L", (0.0, -0.05, 0.0))],
    "mixed_fkspine": SIK(0.0) + [("prop", "ik_left_arm", 0.0), ("prop", "ik_right_leg", 0.0), ("rot", "FK-UpperArm.L", "X", 25), ("rot", "FK-Forearm.L", "X", 30),
                                 ("rot", "FK-Thigh.R", "X", -20), ("rot", "FK-Knee.R", "X", 25), ("wloc", "IK-Hand.R", (0.0, -0.06, 0.05)), ("wloc", "IK-Foot.L", (0.0, -0.05, 0.0)),
                                 ("rot", "FK-Spine", "Z", 10)],
    # several controls changed together
    "many_ik": SIK(1.0) + [("rot", "TORSO-Spine", "Z", 25), ("rot", "TORSO-Spine", "X", 8), ("rot", "HIP-Spine", "X", 10), ("rot", "CHST-Spine", "Y", 12),
                           ("rot", "FK-Neck", "Y", 20), ("rot", "FK-Shoulder.R", "Z", 10), ("wloc", "IK-Foot.L", (0, -0.05, 0)), ("wloc", "POLE-Leg.R", (0.05, 0, 0)),
                           ("wloc", "IK-Hand.R", (0, -0.04, 0.02))],
    "many_fk": SIK(0.0) + FKALL + [("rot", "TORSO-Spine", "Z", 25), ("rot", "TORSO-Spine", "X", 8), ("rot", "HIP-Spine", "X", 10), ("rot", "FK-Spine", "Y", 12),
                                   ("rot", "FK-Chest", "X", 10), ("rot", "FK-Neck", "Y", 20), ("rot", "FK-Shoulder.R", "Z", 10), ("rot", "FK-UpperArm.R", "Z", 30),
                                   ("rot", "FK-Forearm.R", "X", 40), ("rot", "FK-Thigh.L", "X", -25), ("rot", "FK-Knee.L", "X", 30), ("loc", "FK-UpperArm.L", (0, 0.02, 0))],
}


def start(name):
    reset(); apply(STARTS[name])


# ---------------------------------------------------------------------------------------------------------------- drag
ROLE = dict(hand="hand_R", handL="hand_L", chest="spine2", hips="hips", foot="foot_L")


def drag(role, disp_m, n=20, mode="keep", trace=False):
    """one drag of the role's joint by disp_m (world metres), n moves, release. Measured on the rig."""
    jn = ROLE[role]; j = S.idx[jn]
    pins = list(R.map["pins"]["default"])
    if role == "foot": pins = [p for p in pins if p != R.part_of(jn)]
    pose = R.read_pose()[0]; P0 = rigP(); X0 = mesh(); C0 = channels(); Dfoot0 = {f: bone_rot(MEAS[f][0]) for f in ("foot_L", "foot_R")}
    sess = pp.DragSession(R, SLV, mode, pinned=pins).press(pose.copy(), j); t0 = pose.P[j].copy()
    tr = []
    for k in np.linspace(0, 1, n + 1)[1:]:
        sess.move(t0 + np.asarray(disp_m) * K * k); sess.write_step()
        if trace:
            P = rigP(); tr.append(dict(k=float(k), miss_mm=float(np.linalg.norm(P[jn] - (P0[jn] + np.asarray(disp_m) * k)) * 1e3),
                                       fk_spine_basis_deg=basis_angle("FK-Spine"), fk_chest_basis_deg=basis_angle("FK-Chest")))
    sess.release()
    P1 = rigP(); X1 = mesh(); C1 = channels()
    miss = float(np.linalg.norm(P1[jn] - (P0[jn] + np.asarray(disp_m))) * 1e3)
    pinned_j = [x for pid in pins if pid != sess.released for x in R.map["pins"]["parts"][pid]]
    pinned_j += [x.replace("toe_", "toe_end_") for x in pinned_j if x.startswith("toe_")]
    pin_mv = max([float(np.linalg.norm(P1[x] - P0[x]) * 1e3) for x in pinned_j] or [0.0])
    pin_or = max([pp.rot_angle_deg(bone_rot(MEAS[f][0]), Dfoot0[f]) for f in Dfoot0 if f in pinned_j] or [0.0])
    ctrl = set(sess.controls)
    unw = 0.0; unw_name = None
    for b in C0:
        if b in ctrl: continue
        d = float(np.abs(C1[b] - C0[b]).max())
        if d > unw: unw, unw_name = d, b
    # written controls that a constraint overrides right now (any Copy Transforms / Copy Rotation with influence > 0): how far their hidden basis turned
    over = {}
    for c in ctrl:
        ks = [k for k in PB[c].constraints if k.type in ("COPY_TRANSFORMS", "COPY_ROTATION") and not k.mute and k.influence > 0]
        if ks: over[c] = dict(influence=round(max(k.influence for k in ks), 3), basis_turn_deg=qang(C0[c][3:7], C1[c][3:7]))
    # IK targets and poles of pinned feet: should not move
    tgt_mv = {}
    for c in ("IK-Foot.L", "IK-Foot.R"):
        tgt_mv[c] = float(np.linalg.norm(C1[c][:3] - C0[c][:3]) * 1e3)
    dmesh = np.linalg.norm(X1 - X0, axis=1) * 1e3
    puppet_miss = float(np.linalg.norm(sess.pose.P[j] - (pose.P[j] + np.asarray(disp_m) * K)) / K * 1e3)
    rig_vs_puppet = max(float(np.linalg.norm(P1[x] - sess.pose.P[S.idx[x]] / K) * 1e3) for x in JN if x in S.idx)
    return dict(role=role, drag_mm=float(np.linalg.norm(disp_m) * 1e3), n=n, miss_mm=miss, puppet_miss_mm=puppet_miss, pinned_moved_mm=pin_mv, pinned_orient_deg=pin_or,
                mesh_max_mm=float(dmesh.max()), rig_vs_puppet_mm=rig_vs_puppet, unwritten_channel_change=unw, unwritten_worst=unw_name, written=sorted(ctrl),
                overridden_written=over, pinned_ik_target_moved_mm=tgt_mv, trace=tr)


def disp(role, size_h=None, size_mm=None):
    """the kit's drag vectors (hand 0.06 H forward, chest 0.05 H forward 0.02 H down, hips 0.05 H down, foot 0.06 H forward 0.02 H up); size_h scales the
    hand-length 0.06 H to another fraction of H; size_mm gives the same direction with that length. World metres."""
    d = dict(hand=FWD * 0.06, handL=FWD * 0.06, chest=FWD * 0.05 - UP * 0.02, hips=-UP * 0.05, foot=FWD * 0.06 + UP * 0.02)[role] * H / K
    if size_mm is not None: return d / np.linalg.norm(d) * size_mm * 1e-3
    return d * (size_h / 0.06 if size_h is not None else 1.0)


def safe(f, *a, **k):
    try: return f(*a, **k)
    except Exception as ex:
        import traceback; traceback.print_exc(); return dict(error=repr(ex))


# ---------------------------------------------------------------------------------------------------------------- tests
res = dict(code=CODE, map=os.path.basename(MAP), test=TEST, opt=OPT, height_m=H / K, puppet_sha=__import__("hashlib").sha256(open(pp.__file__, "rb").read()).hexdigest())

if TEST == "regress":
    names = OPT.get("starts", ",".join(STARTS)).split(",")
    rows = []
    for st in names:
        for role in ("hand", "handL", "chest", "hips", "foot"):
            sizes = [("0.06H", dict(size_h=0.06))] if role != "hand" else [("0.06H", dict(size_h=0.06)), ("2mm", dict(size_mm=2.0)), ("1mm", dict(size_mm=1.0)), ("0.1mm", dict(size_mm=0.1))]
            for lab, kw in sizes:
                start(st)
                n = 20 if lab == "0.06H" else 5
                r = safe(drag, role, disp(role, **kw), n=n)
                r.update(start=st, size=lab); rows.append(r)
                if "error" in r: log("REG %-24s %-5s %-6s ERROR %s" % (st, role, lab, r["error"])); continue
                log("REG %-24s %-5s %-6s miss %8.2f (puppet %6.2f) | pinned %7.2f mm %5.2f deg | mesh %8.2f | unwritten %.2e %s | over %s" % (
                    st, role, lab, r["miss_mm"], r["puppet_miss_mm"], r["pinned_moved_mm"], r["pinned_orient_deg"], r["mesh_max_mm"], r["unwritten_channel_change"], r["unwritten_worst"],
                    {k: round(v["basis_turn_deg"], 1) for k, v in r["overridden_written"].items()}))
    res["rows"] = rows

elif TEST == "moves":
    rows = []
    for st in OPT.get("starts", "ik_rest,fk_rest,mid05_rest").split(","):
        for n in [int(x) for x in OPT.get("ns", "1,2,5,10,20,40").split(",")]:  # REVIEW
            start(st); r = safe(drag, "hand", disp("hand", size_h=float(OPT.get("size_h", "0.06"))), n=n, trace=True); r.update(start=st); rows.append(r)  # REVIEW
            if "error" not in r:
                log("MOVES %-12s n=%2d miss %8.2f  FK-Spine basis %7.1f deg  FK-Chest %7.1f deg  trace miss %s" % (st, n, r["miss_mm"], basis_angle("FK-Spine"), basis_angle("FK-Chest"),
                    [round(t["miss_mm"], 1) for t in r["trace"]][:12]))
    res["rows"] = rows

elif TEST in ("anim", "switch"):
    # keyed animation: keys at frames 1, 11, 21, 31 on several controls of both spine sets, arms, body control; switch test keys Spine_ik 1,1,0,0
    KF = [1, 11, 21, 31]; FR = list(range(1, 32))
    def build(kind):
        reset()
        poses = {
            1: [("rot", "TORSO-Spine", "Z", 0), ("rot", "CHST-Spine", "X", 0), ("rot", "FK-Spine", "X", 0), ("rot", "FK-Chest", "Z", 0)],
            11: [("rot", "TORSO-Spine", "Z", 30), ("rot", "CHST-Spine", "X", 12), ("rot", "FK-Spine", "X", 15), ("rot", "FK-Chest", "Z", 10), ("rot", "HIP-Spine", "X", 6)],
            21: [("rot", "TORSO-Spine", "Z", 60), ("rot", "CHST-Spine", "X", -6), ("rot", "FK-Spine", "X", -10), ("rot", "FK-Chest", "Z", -12), ("rot", "HIP-Spine", "X", -4)],
            31: [("rot", "TORSO-Spine", "Z", 20), ("rot", "CHST-Spine", "Z", 10), ("rot", "FK-Spine", "Y", 10), ("rot", "FK-Chest", "X", 8)],
        }
        names = ["TORSO-Spine", "CHST-Spine", "FK-Spine", "FK-Chest", "HIP-Spine"] + [it[0] for it in R.plan("keep")]
        names = list(dict.fromkeys(names))
        if OPT.get("keyset") == "minimal": names = ["TORSO-Spine", "CHST-Spine"]       # only two controls carry curves; the written ones have none
        spik = {1: 1.0, 11: 1.0, 21: 0.0, 31: 0.0} if kind == "switch" else {f: float(OPT.get("spine_ik", 1.0)) for f in KF}
        for f in KF:
            for p in PB:
                p.location = (0, 0, 0); p.rotation_euler = (0, 0, 0)
            apply(poses[f]); PB["Properties"]["Spine_ik"] = spik[f]
            for c in names:
                p = PB[c]
                for dp in ("location", "rotation_euler"): p.keyframe_insert(data_path=dp, frame=f, group=c)
            PB["Properties"].keyframe_insert(data_path='["Spine_ik"]', frame=f, group="Properties")
        if OPT.get("interp"):
            for fc in R._fcurves():
                for kp in fc.keyframe_points: kp.interpolation = OPT["interp"]
                fc.update()
        sc.frame_set(1); ob.update_tag(); R.vl.update()
    def frames_state():
        out = {}
        for f in FR:
            sc.frame_set(f); R.vl.update(); out[f] = (mesh(), rigP(), PB["FK-Spine"].constraints["Copy Transform (IK)"].influence)       # the switch as evaluated (driver output)
        return out
    rows = []
    kind = TEST
    build(kind); base = frames_state()
    for f in [int(x) for x in OPT.get("frames", "1,6,11,14,16,18,21,26,31").split(",")]:
        for lab, kw in (("0.04H", dict(size_h=0.04)), ("1mm", dict(size_mm=1.0))):
            build(kind); sc.frame_set(f); R.vl.update()
            sik = float(PB["FK-Spine"].constraints["Copy Transform (IK)"].influence)
            r = safe(drag, "hand", disp("hand", **kw), n=(20 if lab == "0.04H" else 5))
            if "error" in r: rows.append(dict(frame=f, size=lab, error=r["error"])); continue
            n_keyed = R.key_controls(r["written"], f, switch_props=False)
            after = frames_state()
            lo = max([k for k in KF if k < f] or [KF[0]]); hi = min([k for k in KF if k > f] or [KF[-1]])
            per = {g: float(np.linalg.norm(after[g][0] - base[g][0], axis=1).max() * 1e3) for g in FR}
            P0 = base[f][1]; P1 = after[f][1]; jn = ROLE["hand"]
            miss_keyed = float(np.linalg.norm(P1[jn] - (P0[jn] + disp("hand", **kw))) * 1e3)
            outside = max([per[g] for g in FR if g < lo or g > hi] or [0.0])
            # FK frames (Spine_ik <= 0.001) other than f: how much did they change (keys written under the override show up there)
            fkfr = [g for g in FR if after[g][2] <= 1e-3 and g != f]
            fk_change = max([per[g] for g in fkfr] or [0.0])
            row = dict(frame=f, spine_ik=sik, size=lab, miss_mm=r["miss_mm"], miss_after_key_mm=miss_keyed, pinned_moved_mm=r["pinned_moved_mm"], mesh_outside_neighbour_keys_mm=outside,
                       neighbour_keys=[lo, hi], fk_state_frames_changed_mm=fk_change, per_frame_mesh_mm=per, overridden_written=r["overridden_written"], keyed_channels=n_keyed,
                       unwritten_channel_change=r["unwritten_channel_change"])
            rows.append(row)
            log("%s f=%2d Spine_ik %.2f %-5s miss %7.2f, after key %7.2f | pinned %6.2f | outside keys %s %7.2f mm | FK frames changed %7.2f | worst frame %d %.1f mm | over %s" % (
                kind.upper(), f, sik, lab, r["miss_mm"], miss_keyed, r["pinned_moved_mm"], [lo, hi], outside, fk_change, max(per, key=per.get), max(per.values()),
                {k: round(v["basis_turn_deg"], 1) for k, v in r["overridden_written"].items()}))
    res["rows"] = rows

elif TEST == "k180":
    # keys past 180 degrees on a written control, every written control keyed (so a new key is never the only key of a curve); real drags of the hand
    # at a key and between keys; spin = the largest turn of any written control between neighbouring frames, before against after
    KF = [1, 6, 11, 16, 21]; FR = list(range(1, 22)); DEG = [0, 100, 200, 100, 0]
    def build(kind):
        reset(); apply([("prop", "ik_right_arm", 0.0), ("prop", "ik_left_arm", 0.0)])
        for p in PB:
            if p.name in ROT0: p.rotation_mode = ROT0[p.name]
        names = [it[0] for it in R.plan("keep")]
        c = {"euler": "FK-Hand.R", "quat": "FK-UpperArm.R", "axis": "FK-UpperArm.R"}[kind]
        if kind == "quat": PB[c].rotation_mode = 'QUATERNION'
        if kind == "axis": PB[c].rotation_mode = 'AXIS_ANGLE'
        ax = np.array([0.3, 0.5, 0.81]); ax = ax / np.linalg.norm(ax)
        for f, d in zip(KF, DEG):
            for n in names:
                p = PB[n]
                rp = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(p.rotation_mode, "rotation_euler")
                if n == c:
                    if kind == "euler": p.rotation_euler = (math.radians(d), 0, 0)
                    elif kind == "quat": p.rotation_quaternion = Quaternion(Vector(ax), math.radians(d * 1.2))
                    else: p.rotation_axis_angle = (math.radians(d * 1.2), *ax)
                for dp in ("location", rp): p.keyframe_insert(data_path=dp, frame=f, group=n)
        if OPT.get("interp"):
            for fc in R._fcurves():
                for kp in fc.keyframe_points: kp.interpolation = OPT["interp"]
                fc.update()
        sc.frame_set(1); ob.update_tag(); R.vl.update()
        return c, names
    def state():
        out = {}
        for f in FR:
            sc.frame_set(f); R.vl.update()
            out[f] = (mesh(), {n: np.array(PB[n].matrix_basis.to_quaternion()) for n in WR}, tuple(PB[CTL].rotation_euler) if PB[CTL].rotation_mode not in ("QUATERNION", "AXIS_ANGLE") else None)
        return out
    def steps(st):
        return max(qang(st[f][1][n], st[f + 1][1][n]) for f in FR[:-1] for n in WR)
    ROT0 = {p.name: p.rotation_mode for p in PB}
    rows = []
    for kind in ("euler", "quat", "axis"):
        CTL, WR = build(kind); base = state(); s0 = steps(base)
        for f in (11, 13):
            for lab, kw in (("0.04H", dict(size_h=0.04)), ("1mm", dict(size_mm=1.0)), ("0.1mm", dict(size_mm=0.1))):
                build(kind); sc.frame_set(f); ob.update_tag(); R.vl.update()
                r = safe(drag, "hand", disp("hand", **kw), n=(20 if lab == "0.04H" else 5))
                if "error" in r: rows.append(dict(kind=kind, frame=f, size=lab, error=r["error"])); continue
                R.key_controls(r["written"], f, switch_props=False)
                after = state(); s1 = steps(after)
                lo = max(k for k in KF if k < f); hi = min(k for k in KF if k > f)
                per = {g: float(np.linalg.norm(after[g][0] - base[g][0], axis=1).max() * 1e3) for g in FR}
                outside = max([per[g] for g in FR if g < lo or g > hi] or [0.0])
                ev = after[11][2]
                rows.append(dict(kind=kind, frame=f, size=lab, miss_mm=r["miss_mm"], step_before_deg=s0, step_after_deg=s1, outside_mm=outside, per_frame_mesh_mm=per,
                                 control=CTL, euler_at_11_after_deg=[math.degrees(x) for x in ev] if ev else None))
                log("K180 %-5s f=%2d %-5s miss %7.2f | largest turn of a written control between neighbouring frames %.1f -> %.1f deg | mesh outside keys [%d,%d] %.2f mm | worst frame %d %.1f | %s at 11 after: %s" % (
                    kind, f, lab, r["miss_mm"], s0, s1, lo, hi, outside, max(per, key=per.get), max(per.values()), CTL, [round(math.degrees(x), 1) for x in ev] if ev else "-"))
    res["rows"] = rows

elif TEST == "twist":
    # upper arm / thigh rolled 30 deg and elbow / knee bent 60 deg (FK limbs): how far the puppet's read pose is from the rig (forward kinematics of the read
    # rotations against the measured joints), then a hand drag and a foot drag
    rows = []
    for name, ops in (("arm_roll30_elbow60", [("rot", "FK-UpperArm.R", "Y", 30), ("rot", "FK-Forearm.R", "X", 60)]),
                      ("leg_roll30_knee60", [("rot", "FK-Thigh.L", "Y", 30), ("rot", "FK-Knee.L", "X", 60)]),
                      ("arm_roll-45_elbow90", [("rot", "FK-UpperArm.R", "Y", -45), ("rot", "FK-Forearm.R", "X", 90)])):
        STARTS["_t"] = SIK(0.0) + FKALL + ops; start("_t")
        pose = R.read_pose()[0]; P = rigP()
        err = max(float(np.linalg.norm(pose.P[S.idx[x]] / K - P[x]) * 1e3) for x in JN if x in S.idx)
        worst = max((x for x in JN if x in S.idx), key=lambda x: float(np.linalg.norm(pose.P[S.idx[x]] / K - P[x])))
        rh = safe(drag, "hand", disp("hand")); start("_t"); rf = safe(drag, "foot", disp("foot"))
        rows.append(dict(start=name, read_error_mm=err, read_error_joint=worst, hand_miss_mm=rh.get("miss_mm"), foot_miss_mm=rf.get("miss_mm"), foot_pinned_mm=rf.get("pinned_moved_mm")))
        log("TWIST %-20s read error %.3f mm (%s) | hand drag miss %.2f | foot drag miss %.2f" % (name, err, worst, rh.get("miss_mm", -1), rf.get("miss_mm", -1)))
    res["rows"] = rows

elif TEST == "gap":
    # how far each IK limb's target is from the limb end at the start (beyond reach when > 1 mm), and the rig-alone body lowering test
    rows = []
    pairs = dict(arm_L=("IK-Hand.L", "DEF-Hand.L"), arm_R=("IK-Hand.R", "DEF-Hand.R"), leg_L=("IK-Foot.L", "DEF-Foot.L"), leg_R=("IK-Foot.R", "DEF-Foot.R"))
    for st in STARTS:
        start(st); g = {}
        for ln, (c, d) in pairs.items():
            g[ln] = float(np.linalg.norm(np.array(PB[c].head) - np.array(PB[d].head)) * 1e3)
        # the rig alone: lower the body control 0.05 H, how far the feet move
        P0 = rigP(); apply([("wloc", "TORSO-Spine", tuple(-UP * 0.05 * H / K))]); P1 = rigP()
        alone = {f: float(np.linalg.norm(P1[f] - P0[f]) * 1e3) for f in ("foot_L", "foot_R")}
        rows.append(dict(start=st, ik_target_to_end_mm=g, rig_alone_body_down_feet_moved_mm=alone))
        log("GAP %-24s target to limb end mm %s | rig alone, body 0.05 H down: feet moved %s" % (st, {k: round(v, 1) for k, v in g.items()}, {k: round(v, 1) for k, v in alone.items()}))
    res["rows"] = rows

elif TEST == "clamp":
    # the puppet's joint limits: a control turned 200 deg (knee or shoulder), drag with the clamped read (as the kit does) and with the unclamped read
    rows = []
    cases = [("knee200+", SIK(0.0) + FKALL + [("rot", "FK-Knee.R", "X", 200)], "hips"), ("knee200-", SIK(0.0) + FKALL + [("rot", "FK-Knee.R", "X", -200)], "hips"),
             ("shoulder200+", SIK(0.0) + FKALL + [("rot", "FK-Shoulder.R", "X", 200)], "hand"), ("shoulder200-", SIK(0.0) + FKALL + [("rot", "FK-Shoulder.R", "X", -200)], "hand"),
             ("knee_hyper15", SIK(0.0) + FKALL + [("rot", "FK-Knee.R", "X", -15)], "hips")]
    for name, ops, role in cases:
        for clamp in (True, False):
            STARTS["_c"] = ops; start("_c")
            orig = R.read_pose
            if not clamp: R.read_pose = lambda clamp=True, _o=orig: _o(clamp=False)
            u = orig(clamp=False)[0]; c = orig(clamp=True)[0]; cl = float(np.degrees(np.linalg.norm(u.rv - c.rv, axis=1)).max())
            r = safe(drag, role, disp(role)); R.read_pose = orig
            r.update(case=name, clamped_read=clamp, clamp_deg=cl); rows.append(r)
            log("CLAMP %-14s %-5s clamped read %-5s (limits change the read by %.1f deg): miss %.2f mm, pinned moved %.2f mm" % (name, role, clamp, cl, r.get("miss_mm", -1), r.get("pinned_moved_mm", -1)))
    res["rows"] = rows

elif TEST == "hidden":
    # what the animator sees of the FK spine after a drag in the IK spine state: switch Spine_ik to 0 after the drag, compare with the same switch without the drag
    rows = []
    for st in ("ik_rest", "ik_chst_x15_z-10", "both_ik", "many_ik", "mid05_both"):
        SP = ("spine2", "neck", "head", "head_end", "clav_L", "clav_R")       # chest and everything on it except the arms (the drag moves an arm on purpose)
        start(st); q0 = {c: np.array(PB[c].matrix_basis.to_quaternion()) for c in ("FK-Spine", "FK-Chest")}; apply(SIK(0.0)); Pa = rigP(); Ca = bone_rot("Chest")
        start(st); r = safe(drag, "hand", disp("hand")); q1 = {c: np.array(PB[c].matrix_basis.to_quaternion()) for c in ("FK-Spine", "FK-Chest")}
        apply(SIK(0.0)); Pb = rigP(); Cb = bone_rot("Chest")
        d = max(float(np.linalg.norm(Pb[x] - Pa[x]) * 1e3) for x in SP); ca = pp.rot_angle_deg(Ca, Cb)
        turn = {c: qang(q0[c], q1[c]) for c in q0}
        rows.append(dict(start=st, fk_state_chest_points_change_mm=d, fk_state_chest_turn_deg=ca, drag_miss_mm=r.get("miss_mm"), fk_controls_turned_by_drag_deg=turn))
        log("HIDDEN %-18s hand drag in this state, then spine switched to FK: chest bone turned %.1f deg, chest/neck/head/shoulder points %.1f mm, against the same switch without the drag; FK controls turned by the drag %s" % (
            st, ca, d, {k: round(v, 1) for k, v in turn.items()}))
    res["rows"] = rows

elif TEST == "fit":
    rows = []
    for st in ("fk_rest", "ik_rest"):
        for size in (0.25, 0.5):
            start(st)
            scn = R.scenario("reach", size)
            pose = R.read_pose()[0]
            sess = pp.DragSession(R, SLV, "keep", pinned=scn["pinned"]).press(pose.copy(), scn["drag_joint"])
            for t in scn["targets"]: sess.move(t); sess.write_step()
            sess.release()
            P = rigP(); d = max(float(np.linalg.norm(P[x] - sess.pose.P[S.idx[x]] / K) * 1e3) for x in JN)
            rows.append(dict(start=st, size=size, rig_vs_puppet_mm=d)); log("FIT %s reach %.2f: rig vs puppet joint max %.2f mm" % (st, size, d))
    res["rows"] = rows

json.dump(res, open(OUT, "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
log("DONE", OUT)
