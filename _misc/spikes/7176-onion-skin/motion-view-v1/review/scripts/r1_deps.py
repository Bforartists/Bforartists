"""R1: cache correctness and invalidation on a dependency-heavy scene the builder never used.
bforartists -b --factory-startup --python r1_deps.py"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
import scene_dep

rep = Rep("r1_deps")
S = scene_dep.build()
sc = bpy.context.scene
A, skin, prop, fol, cam = S["A"], S["skin"], S["prop"], S["fol"], S["cam"]
FR = list(range(sc.frame_start, sc.frame_end + 1))
GH = [5, 12, 20, 33]                         # ghost frames we ask for

pc = C.PoseCache(sc)
a = pc.track_arm(A)
pc.track_meshes(A)
for o in (prop, fol, cam):
    pc.track_obj(o)
pc.need_bones[A.name] = set(range(len(a.bnames)))
pc.set_window(FR[0], FR[-1])
pc.want_mesh = set(GH)
n, dt, loops = fill_all(pc)
rep("fill", dict(frames=n, ms=dt * 1e3, tracked=[o.name for o in pc.tracked_objects()]))
rep("hidden scene gone after fill", not any(s.name.startswith(C.HID) for s in bpy.data.scenes))


def truth():
    T = dict(b={}, o={}, m={})
    for f in FR:
        T["b"][f] = direct_bones(sc, A, f)
        for o in (prop, fol, cam):
            T["o"][(o.name, f)] = direct_obj(sc, o, f)
        if f in GH:
            T["m"][f] = direct_mesh(sc, skin, f)
    sc.frame_set(12)
    return T


def compare(T, tag):
    """max error and stale counts: entries the cache believes valid that differ from the truth"""
    errb = np.zeros(len(a.bnames)); stale_b = {}
    for f in FR:
        d = np.abs(a.mats[f] - T["b"][f]).reshape(len(a.bnames), -1).max(1)
        errb = np.maximum(errb, d)
        bad = (d > 1e-4) & a.bvalid[f]
        for i in np.nonzero(bad)[0]:
            stale_b.setdefault(a.bnames[i], []).append(f)
    erro = {}; stale_o = {}
    for o in (prop, fol, cam):
        oc = pc.objs[o.name]
        e = 0.0
        for f in FR:
            d = float(np.abs(oc.mats[f] - T["o"][(o.name, f)]).max())
            e = max(e, d)
            if d > 1e-4 and oc.valid.get(f, False):
                stale_o.setdefault(o.name, []).append(f)
        erro[o.name] = e
    mc = pc.meshes[skin.name]
    em = 0.0; stale_m = []
    for f in GH:
        d = float(np.abs(mc.pos[f] - T["m"][f]).max())
        em = max(em, d)
        if d > 1e-4 and mc.valid.get(f, False):
            stale_m.append(f)
    worst = {a.bnames[i]: round(float(errb[i]), 5) for i in np.argsort(-errb)[:4]}
    return dict(max_bone_err=float(errb.max()), worst_bones=worst, obj_err=erro, mesh_err=em,
                stale_bones={k: (len(v), v[0], v[-1]) for k, v in stale_b.items()}, stale_objs={k: (len(v), v[0], v[-1]) for k, v in stale_o.items()}, stale_mesh_frames=stale_m)


T0 = truth()
r = compare(T0, "initial")
rep("initial cache vs direct evaluation (scaled+rotated armature parented to animated empty, IK, constraints, drivers, NLA, 2nd armature, bone-parented prop, child-of, camera)", r)


def dirty_summary():
    nb = 0; bones = set(); frames = set()
    for f in FR:
        v = a.bvalid[f]
        if not v.all():
            frames.add(f)
            for i in np.nonzero(~v)[0]:
                bones.add(a.bnames[i])
    od = {o: sum(1 for f in FR if not pc.objs[o].valid.get(f, False)) for o in pc.objs}
    md = [f for f in GH if not pc.meshes[skin.name].valid.get(f, False)]
    return dict(dirty_frames=(min(frames), max(frames), len(frames)) if frames else None, dirty_bones=sorted(bones)[:12], n_dirty_bones=len(bones), obj_dirty=od, mesh_dirty=md)


def reset():
    pc.invalidate_all("reset")
    pc.scan_changes()
    fill_all(pc)


def run_edit(name, fn, note=""):
    reset()
    fn()
    bpy.context.view_layer.update()
    t0 = time.perf_counter()
    ev = pc.scan_changes()
    ds = dirty_summary()
    T = truth()
    before = compare(T, name)            # stale = valid in the cache but wrong
    fill_all(pc)
    after = compare(T, name)
    rep(name, dict(events=len(ev), dirty=ds, stale_before_refill=dict(bones=before["stale_bones"], objs=before["stale_objs"], mesh=before["stale_mesh_frames"]),
                   after_refill=dict(max_bone_err=after["max_bone_err"], worst=after["worst_bones"], obj_err=after["obj_err"], mesh_err=after["mesh_err"])), note)


pb = A.pose.bones


def fc_of(owner_id, path, idx):
    return find_fc(owner_id, path, idx)


def e_value():
    fc = fc_of(A, 'pose.bones["hand"].rotation_quaternion', 1)
    k = [k for k in fc.keyframe_points if abs(k.co[0] - 20) < 1e-3][0]
    k.co[1] += 0.2; k.handle_left[1] += 0.2; k.handle_right[1] += 0.2; fc.update()


def e_move():
    for i in range(4):
        fc = fc_of(A, 'pose.bones["hand"].rotation_quaternion', i)
        for k in fc.keyframe_points:
            if abs(k.co[0] - 20) < 1e-3:
                k.co[0] += 3; k.handle_left[0] += 3; k.handle_right[0] += 3
        fc.update()


def e_delete():
    for i in range(4):
        fc = fc_of(A, 'pose.bones["hand"].rotation_quaternion', i)
        for k in list(fc.keyframe_points):
            if abs(k.co[0] - 23) < 1e-3:
                fc.keyframe_points.remove(k)
        fc.update()


def e_handle():
    fc = fc_of(A, 'pose.bones["upper"].rotation_euler', 0)
    k = [k for k in fc.keyframe_points if abs(k.co[0] - 20) < 1e-3][0]
    k.handle_left_type = k.handle_right_type = 'ALIGNED'
    k.handle_right[1] += 0.3; k.handle_left[1] -= 0.3; fc.update()


def e_interp():
    for i in range(4):
        fc = fc_of(A, 'pose.bones["hand"].rotation_quaternion', i)
        fc.keyframe_points[1].interpolation = 'CONSTANT'
        fc.update()


def e_interp_linear():
    fc = fc_of(A, 'pose.bones["upper"].rotation_euler', 0)
    for k in fc.keyframe_points:
        k.interpolation = 'LINEAR'
    fc.update()


def e_extrap():
    fc = fc_of(A, 'pose.bones["root"].location', 0)
    fc.extrapolation = 'LINEAR'
    fc.keyframe_points[-1].co[0] = 30; fc.keyframe_points[-1].handle_left[0] = 27; fc.keyframe_points[-1].handle_right[0] = 33
    fc.update()


def e_extrap_only():
    fc = fc_of(A, 'pose.bones["src"].rotation_euler', 2)
    fc.extrapolation = 'LINEAR'          # keys 1 and 40 only: no frame in the window changes. sanity
    fc.update()


def e_objkey():
    fc = fc_of(A, 'rotation_euler', 2)
    fc.keyframe_points[1].co[1] += 0.3; fc.keyframe_points[1].handle_left[1] += 0.3; fc.keyframe_points[1].handle_right[1] += 0.3; fc.update()


def e_parent_empty():
    fc = fc_of(S["mover"], 'location', 1)
    fc.keyframe_points[1].co[1] += 1.0; fc.keyframe_points[1].handle_left[1] += 1.0; fc.keyframe_points[1].handle_right[1] += 1.0; fc.update()


def e_influence():
    fc = fc_of(A, 'pose.bones["inf"].constraints["CL"].influence', 0)
    fc.keyframe_points[1].co[1] = 0.2; fc.update()


def e_nla_move():
    st = S["nla_strip"]
    st.frame_start_ui += 6


def e_nla_tweak_key():
    act = bpy.data.actions["NLA_action"]
    for fc in C.iter_fcurves(A) if False else []:
        pass
    # edit the strip's action keys directly (what tweak mode edits do to the data)
    for layer in act.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                for fc in cb.fcurves:
                    if fc.data_path.endswith("location") and fc.array_index == 2:
                        fc.keyframe_points[1].co[1] = 2.0; fc.update()


def e_ik_target():
    fc = fc_of(A, 'pose.bones["ik_tgt"].location', 2)
    k = fc.keyframe_points[2]; k.co[1] -= 0.6; fc.update()


def e_driver_transform():
    fc = fc_of(A, 'pose.bones["src"].rotation_euler', 2)
    fc.keyframe_points[1].co[1] = -1.0; fc.update()


def e_driver_singleprop():
    fc = fc_of(A, 'pose.bones["src2"].location', 0)
    fc.keyframe_points[1].co[1] = 1.5; fc.update()


def e_custom_prop():
    A["ctl"] = 1.2
    A.update_tag()                         # what the UI does when the property is edited in a panel


def e_other_armature():
    fc = fc_of(S["B"], 'pose.bones["b1"].rotation_euler', 2)
    fc.keyframe_points[1].co[1] = -1.0; fc.update()


def e_childof_target():
    fc = fc_of(S["tgt"], 'location', 0)
    fc.keyframe_points[1].co[1] = 3.0; fc.update()


def e_cycles():
    fc = fc_of(A, 'pose.bones["cyc"].location', 2)
    fc.keyframe_points[1].co[1] = 1.2; fc.update()


def e_unkeyed_bone_parent_of_prop():
    pb["hand"].scale = (1.3, 1.3, 1.3)       # unkeyed channel of the bone the prop hangs on


def e_mute():
    fc = fc_of(A, 'pose.bones["upper"].rotation_euler', 2)
    fc.mute = True


def e_fmod_noise():
    fc = fc_of(A, 'pose.bones["upper"].rotation_euler', 1)
    m = fc.modifiers.new('NOISE'); m.strength = 0.5


EDITS = [
    ("01 key value edit (hand quaternion, frame 20)", e_value, ""),
    ("02 key move 20->23 (hand)", e_move, ""),
    ("03 key delete (hand, frame 23 = the moved key)", e_delete, ""),
    ("04 handle edit (upper, frame 20, aligned)", e_handle, ""),
    ("05 interpolation change only (hand key 10 -> constant)", e_interp, "documented as not seen"),
    ("05b interpolation bezier->linear on upper (all keys)", e_interp_linear, ""),
    ("06 extrapolation change + last key moved", e_extrap, ""),
    ("07 object key edit on the armature object (rotation z)", e_objkey, ""),
    ("08 key edit on the armature's PARENT empty (not tracked)", e_parent_empty, ""),
    ("09 constraint influence key (Copy Location on inf)", e_influence, ""),
    ("10 NLA strip moved by 6 frames", e_nla_move, "documented as not built"),
    ("10b key edit inside the NLA strip's action", e_nla_tweak_key, ""),
    ("11 IK target key edit", e_ik_target, ""),
    ("12 driver input (TRANSFORMS var) key edit", e_driver_transform, ""),
    ("13 driver input (SINGLE_PROP var on a bone channel) key edit", e_driver_singleprop, ""),
    ("14 driver input: unkeyed custom property", e_custom_prop, "documented: use Refresh"),
    ("15 second armature (Copy Rotation target) key edit", e_other_armature, ""),
    ("16 Child Of target empty key edit (Follower object path)", e_childof_target, ""),
    ("17 Cycles f-curve modifier: middle key edit", e_cycles, ""),
    ("18 unkeyed scale on the bone a prop is parented to", e_unkeyed_bone_parent_of_prop, ""),
    ("19 f-curve mute", e_mute, ""),
    ("20 f-curve Noise modifier added", e_fmod_noise, ""),
]
only = args()
for name, fn, note in EDITS:
    if only and not any(name.startswith(o) for o in only):
        continue
    try:
        run_edit(name, fn, note)
    except Exception as e:
        import traceback
        rep(name, "ERROR " + traceback.format_exc())
rep("hidden scenes at end", [s.name for s in bpy.data.scenes])
rep.save()
