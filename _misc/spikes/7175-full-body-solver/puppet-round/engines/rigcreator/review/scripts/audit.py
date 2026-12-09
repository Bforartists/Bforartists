"""Audit of the map against the rig: facts of every written control, every animator-visible control and what it turns, pivots of the pelvis controls,
what turns spine1. Rest pose, file state as stored (add-on off unless run with run_on.sh). Output: out/audit_<tag>.json"""
import sys; sys.path.insert(0, "<work>/engines/rigcreator/review/scripts")
from rv import *

tag = ARGS[0] if ARGS else "off"
zero()
written = rt.written_controls(R)
out = dict(addon=ADDON, group=group_vals(), written={}, visible={}, pivots={}, spine1={})
if ADDON and len(ARGS) > 1 and ARGS[1] == "fk":
    set_group(**{k: 0 for k in GROUP_KEYS}); out["group_set"] = group_vals()


def facts(c):
    pb = PB[c]; b = ob.data.bones[c]
    return dict(rot_mode=pb.rotation_mode, lock_rot=list(pb.lock_rotation), lock_loc=list(pb.lock_location), lock_scale=list(pb.lock_scale), local_loc=b.use_local_location,
                parent=b.parent.name if b.parent else None, cons=[(k.type, getattr(k, "subtarget", ""), round(k.influence, 3), k.mute) for k in pb.constraints],
                shape=pb.custom_shape.name if pb.custom_shape else None, colls=[(cl.name, cl.is_visible) for cl in b.collections], hide=b.hide, deform=b.use_deform,
                inherit_scale=b.inherit_scale, use_inherit_rotation=b.use_inherit_rotation, head=[round(float(v), 4) for v in b.head_local])


for c in written: out["written"][c] = facts(c)

# animator-visible controls: not deform, not hidden, custom shape, at least one visible collection
vis = []
for b in ob.data.bones:
    if b.use_deform or b.hide: continue
    pb = PB[b.name]
    if pb.custom_shape is None: continue
    cols = list(b.collections)
    if cols and not any(cl.is_visible for cl in cols): continue
    vis.append(b.name)
out["n_visible"] = len(vis); out["n_bones"] = len(ob.data.bones)
log("visible controls", len(vis), "of", len(ob.data.bones))

R.vl.update(); P0, D0 = R.joint_world()
ang = 0.2


def effect():
    P1, D1 = R.joint_world()
    rows = {}
    for i in range(S.N):
        if S.is_end[i]: continue
        a = pp.rot_angle_deg(D1[i], D0[i]); d = float(np.linalg.norm(P1[i] - P0[i]) * 1e3)
        if a > 0.5 or d > 1.0: rows[S.names[i]] = (round(a / math.degrees(ang), 3), round(d, 1))
    return rows


for c in vis:
    f = facts(c); eff = {}
    for a in rt.free_rot_axes(R, c):
        snap = rt.snap_all(R); rt.set_rot(R, c, a, math.degrees(ang)); R.vl.update(); e = effect(); rt.restore_all(R, snap)
        if e: eff["rot" + "XYZ"[a]] = e
    for a in rt.free_loc_axes(R, c):
        snap = rt.snap_all(R); v = [0.0, 0.0, 0.0]; v[a] = 0.05 * H / R.K; PB[c].location = v; R.vl.update(); e = effect(); rt.restore_all(R, snap)
        if e: eff["loc" + "XYZ"[a]] = {k: (v_[0], v_[1]) for k, v_ in e.items()}
    for a in range(3):
        if PB[c].lock_scale[a]: continue
        snap = rt.snap_all(R); s = [1.0, 1.0, 1.0]; s[a] = 1.2; PB[c].scale = s; R.vl.update(); e = effect(); rt.restore_all(R, snap)
        if e: eff["scale" + "XYZ"[a]] = e
    out["visible"][c] = dict(facts=f, effect=eff, written=c in written)

# pivot of pelvis-like controls: fixed point of the pelvis bone motion for a 0.2 rad turn
pel = "def_spine.001"; sp1 = "def_spine.002"
for c in ("rot_spine_DOWN.002", "rot_spine_DOWN.001", "hips", "Root_hip", "Root_move", "root_rotation"):
    if c not in PB: continue
    for a in rt.free_rot_axes(R, c):
        for bone in (pel, sp1):
            Mb0 = mat_w(bone); snap = rt.snap_all(R); rt.set_rot(R, c, a, math.degrees(ang)); R.vl.update(); Mb1 = mat_w(bone); rt.restore_all(R, snap)
            Md = Mb1 @ np.linalg.inv(Mb0); Rd = Md[:3, :3]; t = Md[:3, 3]
            turn = math.degrees(math.acos(max(-1, min(1, (np.trace(Rd) - 1) / 2))))
            if turn < 0.5: out["pivots"]["%s|%s|%s" % (c, "XYZ"[a], bone)] = dict(turn_deg=round(turn, 3)); continue
            p, *_ = np.linalg.lstsq(np.eye(3) - Rd, t, rcond=None)
            hd = np.array(ob.matrix_world) @ np.append(np.array(ob.data.bones[bone].head_local), 1)
            tl = np.array(ob.matrix_world) @ np.append(np.array(ob.data.bones[bone].tail_local), 1)
            ch = np.array(ob.matrix_world) @ np.append(np.array(ob.data.bones[c].head_local), 1)
            # pivot is a line (the axis); distance from a point to the axis
            axis = np.array([Rd[2, 1] - Rd[1, 2], Rd[0, 2] - Rd[2, 0], Rd[1, 0] - Rd[0, 1]]); axis /= np.linalg.norm(axis)
            dline = lambda q: float(np.linalg.norm(np.cross(q[:3] - p, axis)) * 1e3)
            out["pivots"]["%s|%s|%s" % (c, "XYZ"[a], bone)] = dict(turn_deg=round(turn, 3), gain=round(turn / math.degrees(ang), 3), axis=[round(float(x), 3) for x in axis],
                                                                    axis_to_bone_head_mm=round(dline(hd), 1), axis_to_bone_tail_mm=round(dline(tl), 1), axis_to_control_head_mm=round(dline(ch), 1),
                                                                    head_moved_mm=round(float(np.linalg.norm((Md @ hd)[:3] - hd[:3]) * 1e3), 1))

# what turns spine1 (def_spine.002), of every visible control, and what else it turns
for c, v in out["visible"].items():
    for k, e in v["effect"].items():
        if "spine1" in e and k.startswith("rot") and e["spine1"][0] > 0.05: out["spine1"].setdefault(c, {})[k] = e

# the deform hierarchy of spine1 and the pelvis: parents and constraints
for bn in (pel, sp1, "def_spine.003"):
    out["deform_" + bn] = facts(bn)
out["height_m"] = H; out["K"] = R.K
dump("audit_%s.json" % tag, out)
for c in written: log("W", c, out["written"][c]["rot_mode"], "lockrot", out["written"][c]["lock_rot"], "lockloc", out["written"][c]["lock_loc"], "lockscale", out["written"][c]["lock_scale"], "cons", out["written"][c]["cons"])
for k, v in out["pivots"].items(): log("PIVOT", k, v)
for c, v in out["spine1"].items(): log("SPINE1", c, v)
for c, v in out["visible"].items():
    if not v["written"] and v["effect"]: log("UNWRITTEN", c, v["facts"]["rot_mode"], {k: dict(list(e.items())[:4]) for k, e in v["effect"].items()})
