"""Review helpers (own code, not the tester's). Imports the frozen puppet kit named by PUPPET_CODE (v3 or v4.1 byte copy) and measures what a drag
does to the rig: at the drag frame and at every frame of a keyed range. Units: mm and degrees."""
import os, sys, json, math
CODE = os.environ["PUPPET_CODE"]
for _p in (CODE + "/solver", CODE):
    if _p not in sys.path: sys.path.insert(0, _p)
import bpy
import numpy as np
from mathutils import Matrix, Euler, Quaternion, Vector
import puppet as pp

OUT = os.environ["RV_OUT"]; VER = os.environ["RV_VER"]; TAG = os.environ["RV_TAG"]
R = pp.Rig(os.environ["RV_MAP"], os.environ["RV_TMP"]); S = R.S; ob = R.ob; PB = ob.pose.bones; sc = bpy.context.scene; H = R.height
SLV = R.make_solver()
MESH = [bpy.data.objects[n] for n in R.map["meshes"]]
ROTMODE0 = {p.name: p.rotation_mode for p in PB}
PROPS0 = {(p.name, k): p[k] for p in PB for k in p.keys() if isinstance(p[k], (int, float))}

FKC = [e["control"] for e in R.map["fk"].values()]
BODY = R.map["translate"]["control"]; HFREE = R.map["fk"]["hips"]["control"]
IKT = {ln: lm["ik"]["target"]["control"] for ln, lm in R.limbs.items()}
POLES = {ln: lm["ik"]["pole"]["control"] for ln, lm in R.limbs.items()}
CTRL = [p.name for p in PB if p.name.startswith("Ctrl_")]
MECH = [n for n in ("Foot_IK_target_Left", "Foot_IK_target_Right") if n in PB]
WATCH = CTRL + MECH
FOOTJ = [S.idx[j] for j in ("foot_L", "toe_L", "foot_R", "toe_R")]
LEGJ = [S.idx[j] for j in ("thigh_L", "shin_L", "foot_L", "toe_L", "toe_end_L", "thigh_R", "shin_R", "foot_R", "toe_R", "toe_end_R")]


def log(*a): print(*a, flush=True)


def dump(name, d):
    pp.dumpj(os.path.join(OUT, name), d)


# ---------------------------------------------------------------- state ------------------------------------------------------------------
def mesh_mm():
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in MESH:
        ev = o.evaluated_get(dg); n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
        M = np.array(o.matrix_world); co = a.reshape(-1, 3).astype(float); out.append(co @ M[:3, :3].T + M[:3, 3])
    return np.concatenate(out) * 1e3


def chan(p):
    return np.concatenate([np.array(p.location), np.array(p.rotation_euler), np.array(p.rotation_quaternion), np.array(p.rotation_axis_angle), np.array(p.scale)])


def cap():
    R.vl.update()
    P, D = R.joint_world()
    Mw = np.array(ob.matrix_world)
    return dict(P=P * 1e3 / R.K, D=D, mesh=mesh_mm(), M={c: Mw @ np.array(PB[c].matrix) for c in WATCH}, ch={p.name: chan(p) for p in PB},
                B={c: np.array(PB[c].matrix_basis) for c in CTRL}, props={k: PB[k[0]][k[1]] for k in PROPS0})


def ang(A, B):
    A = A[:3, :3] / np.linalg.norm(A[:3, :3], axis=0); B = B[:3, :3] / np.linalg.norm(B[:3, :3], axis=0)
    c = (np.trace(A.T @ B) - 1) / 2; return float(math.degrees(math.acos(max(-1.0, min(1.0, c)))))


def cdiff(a, b, c):
    """world move (mm) and turn (deg) of control c between two states"""
    return float(np.linalg.norm(a["M"][c][:3, 3] - b["M"][c][:3, 3]) * 1e3), ang(a["M"][c], b["M"][c])


def compare(a, b, written=None):
    """what changed between two states (same frame)"""
    out = dict(mesh_mm=float(np.linalg.norm(a["mesh"] - b["mesh"], axis=1).max()),
               joints_mm=float(np.linalg.norm(a["P"] - b["P"], axis=1).max()),
               feet_mm=float(np.linalg.norm(a["P"][FOOTJ] - b["P"][FOOTJ], axis=1).max()),
               legs_mm=float(np.linalg.norm(a["P"][LEGJ] - b["P"][LEGJ], axis=1).max()))
    out["feet_turn_deg"] = max(ang(a["D"][j], b["D"][j]) for j in (S.idx["foot_L"], S.idx["foot_R"]))
    out["body_turn_deg"] = ang(a["B"][BODY], b["B"][BODY])
    out["body_move_mm"] = float(np.linalg.norm(a["B"][BODY][:3, 3] - b["B"][BODY][:3, 3]) * 1e3)
    out["hfree_move_mm"], out["hfree_turn_deg"] = cdiff(a, b, HFREE)
    out["poles_mm"] = {ln: cdiff(a, b, c)[0] for ln, c in POLES.items()}
    out["iktargets_mm"] = {ln: cdiff(a, b, c)[0] for ln, c in IKT.items()}
    out["iktargets_deg"] = {ln: cdiff(a, b, c)[1] for ln, c in IKT.items()}
    out["mech_mm"] = {c: cdiff(a, b, c)[0] for c in MECH}
    # location channel change of every FK control (mm, local units) and rotation change of each control basis (deg)
    out["fk_loc_change_mm"] = max(float(np.linalg.norm(a["ch"][c][:3] - b["ch"][c][:3]) * 1e3) for c in FKC)
    out["fk_loc_change_ctl"] = max(FKC, key=lambda c: float(np.linalg.norm(a["ch"][c][:3] - b["ch"][c][:3])))
    out["basis_turn_deg"] = {c: ang(a["B"][c], b["B"][c]) for c in CTRL}
    out["chan_changed"] = sorted(c for c in CTRL if np.abs(a["ch"][c] - b["ch"][c]).max() > 1e-9)
    out["props_changed"] = sorted("%s[%s]" % k for k in PROPS0 if a["props"][k] != b["props"][k])
    if written is not None:
        un = [c for c in CTRL if c not in written]
        out["unwritten_chan_max"] = max([float(np.abs(a["ch"][c] - b["ch"][c]).max()) for c in un] or [0.0])
        out["unwritten_chan_ctl"] = [c for c in un if np.abs(a["ch"][c] - b["ch"][c]).max() > 1e-9]
    return out


# ---------------------------------------------------------------- starts -----------------------------------------------------------------
def reset(mode="fk"):
    R.clear_animation()
    for p in PB:
        if p.rotation_mode != ROTMODE0[p.name]: p.rotation_mode = ROTMODE0[p.name]
    for k, v in PROPS0.items(): PB[k[0]][k[1]] = v
    R.reset_pose(None); R.set_mode(mode); sc.frame_set(1); R.vl.update()


def apply(ops):
    """ops: ('loc', bone, (x,y,z) m) | ('rot', bone, (x,y,z) deg Euler) | ('prop', bone, prop, v) | ('key', bone, path, index|-1, [(frame, value), ...], interp)
    index -1 keys every component with value tuples; for rotation_euler values are in degrees"""
    for op in ops:
        k = op[0]
        if k == "loc": PB[op[1]].location = op[2]
        elif k == "rot": PB[op[1]].rotation_euler = [math.radians(v) for v in op[2]]
        elif k == "prop": PB[op[1]][op[2]] = op[3]
        elif k == "rmode": PB[op[1]].rotation_mode = op[2]
        elif k == "key":
            _, b, path, idx, kv, interp = op; p = PB[b]
            for f, v in kv:
                if path == "rotation_euler": v = [math.radians(x) for x in v] if idx < 0 else math.radians(v)
                if idx < 0: setattr(p, path, v); p.keyframe_insert(data_path=path, frame=f, group=b)
                else:
                    arr = list(getattr(p, path)); arr[idx] = v; setattr(p, path, arr); p.keyframe_insert(data_path=path, index=idx, frame=f, group=b)
            for fc in R._fcurves():
                if fc.data_path == 'pose.bones["%s"].%s' % (b, path):
                    for kp in fc.keyframe_points: kp.interpolation = interp
                    fc.update()
        else: raise ValueError(k)
    R.vl.update()


def key_table():
    out = {}
    for fc in R._fcurves(): out[(fc.data_path, fc.array_index)] = [(kp.co.x, kp.co.y, kp.handle_left.y, kp.handle_right.y) for kp in fc.keyframe_points]
    return out


def key_diff(a, b, frame):
    """new curves, keys added, and the largest change (value or handle) of a key at another frame than the drag frame"""
    newc = sum(1 for k in b if k not in a); added = 0; chg = 0.0
    for k in b:
        ka = {round(x[0], 3): x for x in a.get(k, [])}; kb = {round(x[0], 3): x for x in b[k]}
        added += sum(1 for f in kb if f not in ka)
        for f in kb:
            if f in ka and abs(f - frame) > 1e-6: chg = max(chg, max(abs(u - v) for u, v in zip(ka[f][1:], kb[f][1:])))
    return dict(new_curves=newc, keys_added=added, other_key_change=chg)


def clamp_loss():
    u = R.read_pose(clamp=False)[0]; c = R.read_pose(clamp=True)[0]
    d = np.degrees(np.linalg.norm(u.rv - c.rv, axis=1)); k = int(d.argmax()); return float(d[k]), S.names[k]


# ---------------------------------------------------------------- drag -------------------------------------------------------------------
ROLE = dict(hand="hand_R", hips="hips", chest="spine3", foot="foot_L", handL="hand_L")


def role_disp(role, scale=1.0):
    d = dict(hand=R.fwd * 0.06 * H, handL=R.fwd * 0.06 * H, hips=-R.up * 0.05 * H, chest=(R.fwd * 0.05 - R.up * 0.02) * H, foot=(R.fwd * 0.06 + R.up * 0.02) * H)[role]
    return d * scale


def role_dir(role):
    d = role_disp(role); return d / np.linalg.norm(d)


def drag(role, disp, n=20, mode="keep", key=False, mem=None):
    """one drag as the operator does it: pose from memory if the rig is unchanged, press, n moves with a write each, release (fit), key step (auto key).
    disp in puppet units. Returns result dict, the remembered pose, the written set"""
    j = S.idx[ROLE[role]]
    pinned = None if role != "foot" else [p for p in R.map["pins"]["default"] if p != R.part_of(S.names[j])]
    items = R.plan(mode); ctr = [it[0] for it in items]
    k = R.state_key(ctr)
    from_mem = bool(mem is not None and mem[1].shape == k.shape and np.abs(mem[1] - k).max() < 1e-9)
    pose = mem[0].copy() if from_mem else R.read_pose()[0]
    P0, D0 = R.joint_world()
    sess = pp.DragSession(R, SLV, mode, pinned=pinned).press(pose, j, key=k)
    flipped = R.set_mode(mode) if mode != "keep" else []
    if flipped: R.update()
    t0 = pose.P[j].copy()
    for s in np.linspace(0, 1, n + 1)[1:]: sess.move(t0 + disp * s); sess.write_step()
    fr = sess.release()
    nk = R.key_controls(sess.controls, sc.frame_current, switch_props="changed", changed_switches=flipped) if key else 0
    P1, D1 = R.joint_world()
    pins = [pj for pj, _ in sess.pins]
    res = dict(role=role, disp_mm=float(np.linalg.norm(disp) * 1e3 / R.K), from_memory=from_mem, updates=fr["updates"], settled=fr["settled"],
               miss_mm=float(np.linalg.norm(P1[j] - (P0[j] + disp)) * 1e3 / R.K),
               moved_mm=float(np.linalg.norm(P1[j] - P0[j]) * 1e3 / R.K),
               skel_miss_mm=float(np.linalg.norm(sess.pose.P[j] - (t0 + disp)) * 1e3 / R.K),
               pinned_mm=max([float(np.linalg.norm(P1[p] - P0[p]) * 1e3 / R.K) for p in pins] or [0.0]),
               pinned_deg=max([ang(D1[p], D0[p]) for p in pins if S.names[p].startswith("foot")] or [0.0]),
               flipped=[c["bone"] for c in flipped], key_calls=nk, written=sorted(getattr(R, "changed", set())) if VER != "v3" else None)
    return res, (sess.pose.copy(), sess.key_end), ctr


def frames_cap(frames):
    out = {}
    for f in frames: sc.frame_set(f); out[f] = cap()
    return out


def frames_compare(A, B, frames, df, written):
    """per frame: mesh, legs, unwritten channels, poles, IK targets, hips free, control turns; spin = a control turns more at another frame than at the drag frame"""
    rows = {}
    for f in frames: rows[f] = compare(A[f], B[f], written)
    dfr = rows[df]; other = [f for f in frames if f != df]
    ctl_other = {c: max(rows[f]["basis_turn_deg"][c] for f in other) for c in CTRL}
    spin = {c: ctl_other[c] - dfr["basis_turn_deg"][c] for c in CTRL}
    worst_spin = max(spin, key=spin.get)

    def steps(X, c):
        q = [X[f]["B"][c] for f in frames]; return max(ang(q[i], q[i + 1]) for i in range(len(q) - 1))
    step_before = max(steps(A, c) for c in CTRL); step_after = max(steps(B, c) for c in CTRL)
    o = dict(mesh_drag_frame=dfr["mesh_mm"], mesh_other_max=max(rows[f]["mesh_mm"] for f in other),
             legs_other_max=max(rows[f]["legs_mm"] for f in other), feet_other_max=max(rows[f]["feet_mm"] for f in other),
             legs_drag_frame=dfr["legs_mm"],
             unwritten_chan_max_all=max(rows[f].get("unwritten_chan_max", 0.0) for f in frames),
             unwritten_ctl_all=sorted(set(sum([rows[f].get("unwritten_chan_ctl", []) for f in frames], []))),
             poles_max_all=max(max(rows[f]["poles_mm"].values()) for f in frames), poles_drag_frame=max(dfr["poles_mm"].values()),
             ik_max_all=max(max(rows[f]["iktargets_mm"].values()) for f in frames), ik_drag_frame=max(dfr["iktargets_mm"].values()),
             hfree_turn_max_all=max(rows[f]["hfree_turn_deg"] for f in frames), hfree_turn_drag_frame=dfr["hfree_turn_deg"],
             body_turn_max_all=max(rows[f]["body_turn_deg"] for f in frames), body_turn_drag_frame=dfr["body_turn_deg"],
             spin_excess_deg=spin[worst_spin], spin_ctl=worst_spin, ctl_turn_other_max=ctl_other[worst_spin],
             step_before_deg=step_before, step_after_deg=step_after,
             per_frame_mesh={f: rows[f]["mesh_mm"] for f in frames})
    return o


def run_case(name, start_fn, role, scale=1.0, n=20, mode="keep", frames=None, df=None, key=None, repeat=1):
    """start, drag(s), measure. Returns a result row and arrays for the v3/v4.1 comparison"""
    start_fn()
    if df is not None: sc.frame_set(df)
    key = (frames is not None) if key is None else key
    A = frames_cap(frames) if frames else None
    if df is not None: sc.frame_set(df)
    cl = clamp_loss()
    a = cap(); kt0 = key_table(); nk0 = R.count_keys()
    mem = None; res = None
    for r in range(repeat):
        res, mem, ctr = drag(role, role_disp(role, scale), n=n, mode=mode, key=key, mem=mem)
    b = cap()
    written = set(ctr)
    row = dict(case=name, scale=scale, n=n, mode=mode, frame=sc.frame_current, clamp_deg=cl[0], clamp_joint=cl[1], **res)
    row["at_frame"] = {k: v for k, v in compare(a, b, written).items() if k != "basis_turn_deg"}
    row["keys"] = key_diff(kt0, key_table(), sc.frame_current); row["nkeys_before"] = nk0; row["nkeys_after"] = R.count_keys()
    arrays = dict(mesh=b["mesh"], P=b["P"])
    if frames:
        Bf = frames_cap(frames)
        row["frames"] = frames_compare(A, Bf, frames, df, written)
        arrays["Pf"] = np.stack([Bf[f]["P"] for f in frames]); arrays["meshf_max"] = np.array([row["frames"]["per_frame_mesh"][f] for f in frames])
        sc.frame_set(df)
    return row, arrays


def save_rows(name, rows, arrays):
    dump(name + ".json", dict(version=VER, code=CODE, map=os.path.basename(R.map_path), rows=rows))
    np.savez_compressed(os.path.join(OUT, name + ".npz"), **{k: v for k, v in arrays.items()})
