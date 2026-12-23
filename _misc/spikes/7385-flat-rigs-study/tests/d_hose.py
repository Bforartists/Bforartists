# SPDX-License-Identifier: GPL-2.0-or-later
"""D: a rubber hose arm (two bendy bones with custom handles, control bones, Stretch To) made by script, turned into a part with Part Edit's functions, dropped on the
one-piece flat arm (mesh, and Grease Pencil) of another file. Do the bendy settings, the handles and the curve survive the refit? Numbers. -> results/d_hose.json,
results/hose_dropped_<kind>.blend"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flatlib import *
from mathutils import Matrix
from bfa_rigging import drop, partedit as P, contract as C, refit, flat, adjust as A
ensure_addon()

LIB = os.path.join(W, "blend", "hose_part.blend")
SEG = 16
S, E, Wr, T = Vector((0.20, 0, 1.40)), Vector((0.48, 0, 1.36)), Vector((0.73, 0, 1.40)), Vector((0.83, 0, 1.41))
BENDY = ["upper_arm.L", "forearm.L"]
HANDLES = {"upper_arm.L": ("hdl_shoulder.L", "hdl_elbow.L"), "forearm.L": ("hdl_elbow.L", "hdl_wrist.L")}
SETTINGS = ["bbone_segments", "bbone_handle_type_start", "bbone_handle_type_end", "bbone_curveinx", "bbone_curveoutx", "bbone_easein", "bbone_easeout", "bbone_x", "bbone_z"]


def make_hose():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    arm = bpy.data.armatures.new("Hose arm")
    rig = bpy.data.objects.new("Hose arm", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones

    def bone(n, h, t, deform=False, parent=None):
        b = eb.new(n)
        b.head, b.tail = h, t
        b.align_roll(Vector((0, -1, 0)))          # Z toward the viewer: the curve values X lie in the working plane
        b.use_deform = deform
        if parent:
            b.parent = eb[parent]
        return b
    up = Vector((0, 0, 0.07))
    bone("ctl_shoulder.L", S, S + up)
    bone("ctl_elbow.L", E, E + up)
    bone("ctl_wrist.L", Wr, Wr + up)
    d1, d2 = (E - S).normalized(), (Wr - E).normalized()
    bone("hdl_shoulder.L", S, S + d1 * 0.08, parent="ctl_shoulder.L")
    bone("hdl_elbow.L", E, E + (d1 + d2).normalized() * 0.08, parent="ctl_elbow.L")
    bone("hdl_wrist.L", Wr, Wr + d2 * 0.08, parent="ctl_wrist.L")
    bone("upper_arm.L", S, E, True, "ctl_shoulder.L")
    bone("forearm.L", E, Wr, True, "ctl_elbow.L")
    bone("hand.L", Wr, T, True, "ctl_wrist.L")
    for n in BENDY:
        eb[n].bbone_segments = SEG
        eb[n].bbone_x = eb[n].bbone_z = 0.012
    bpy.ops.object.mode_set(mode='OBJECT')
    for n, (hs, he) in HANDLES.items():
        b = arm.bones[n]
        b.bbone_handle_type_start = b.bbone_handle_type_end = 'TANGENT'
        b.bbone_custom_handle_start = arm.bones[hs]
        b.bbone_custom_handle_end = arm.bones[he]
    arm.bones["upper_arm.L"].bbone_curveoutx = 0.03
    arm.bones["upper_arm.L"].bbone_easeout = 0.6
    arm.bones["forearm.L"].bbone_curveinx = 0.03
    arm.bones["forearm.L"].bbone_easein = 0.6
    for n, target in (("upper_arm.L", "ctl_elbow.L"), ("forearm.L", "ctl_wrist.L")):
        c = rig.pose.bones[n].constraints.new('STRETCH_TO')
        c.target, c.subtarget = rig, target
    bpy.context.view_layer.update()
    return rig


def curve(rig, name):
    """world points of a bone's curve: the start of each bendy segment and the bone's end"""
    bpy.context.view_layer.update()
    ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    pb = ev.pose.bones[name]
    n = pb.bone.bbone_segments
    M = ev.matrix_world @ pb.matrix
    pts = [M @ pb.bbone_segment_matrix(i, rest=False).translation for i in range(n)]
    last = pb.bbone_segment_matrix(n - 1, rest=False)
    pts.append(M @ (last @ Vector((0, pb.bone.length / n, 0))))
    return pts


def shape_of(pts):
    """in-plane offset of every point from the chord, as a share of the chord's length"""
    a, b = pts[0], pts[-1]
    d = b - a
    n = Vector((0, -1, 0)).cross(d).normalized()
    return [round((p - a).dot(n) / d.length, 4) for p in pts]


def settings(rig, name, namemap=None):
    b = rig.data.bones[name]
    out = {k: (round(v, 5) if isinstance(v, float) else v) for k, v in ((k, getattr(b, k)) for k in SETTINGS)}
    out["handle_start"] = b.bbone_custom_handle_start.name if b.bbone_custom_handle_start else None
    out["handle_end"] = b.bbone_custom_handle_end.name if b.bbone_custom_handle_end else None
    out["length_m"] = round(b.length, 4)
    out["stretch_to"] = [c.subtarget for c in rig.pose.bones[name].constraints if c.type == 'STRETCH_TO']
    return out


def elbow_smoothness(rig, names):
    """angle between the last piece of the upper curve and the first of the forearm curve (0 = a smooth hose)"""
    u, f = curve(rig, names[0]), curve(rig, names[1])
    a, b = u[-1] - u[-2], f[1] - f[0]
    return round(math.degrees(a.angle(b)), 2), round((u[-1] - f[0]).length * 1000, 3)


def pose_elbow(rig, name, dz=-0.14):
    pb = rig.pose.bones[name]
    m = pb.matrix.copy()
    m.translation = m.translation + rig.matrix_world.inverted().to_3x3() @ Vector((0, 0, dz))
    pb.matrix = m
    bpy.context.view_layer.update()


def snap(rig, names):
    return dict(shape={n: shape_of(curve(rig, n)) for n in names[:2]}, elbow=elbow_smoothness(rig, names))


def diff(a, b):
    return round(max(abs(x - y) for n in a for x, y in zip(a[n], b[n])) * 100, 3)


out = {}
rig = make_hose()
src_settings = {n: settings(rig, n) for n in BENDY}
src_rest = snap(rig, BENDY + ["hand.L"])
pose_elbow(rig, "ctl_elbow.L")
src_posed = snap(rig, BENDY + ["hand.L"])
src_len = [(E - S).length, (Wr - E).length]
rig.pose.bones["ctl_elbow.L"].matrix_basis.identity()
out["source"] = dict(settings=src_settings, rest=src_rest, posed_elbow_down_14cm=src_posed, segment_lengths_m=[round(x, 4) for x in src_len])

# Part Edit: the functions of the editor, no window
bpy.context.view_layer.objects.active = rig
r = bpy.ops.bfa_rig.part_make()
v = P.view()
P.PE["c"]["label"] = "Hose arm"
P.PE["c"]["name"] = "Hose arm"
out["first_guess"] = dict(kind=P.PE["c"]["kind"], joints=[(j["id"], j["bone"], j["end"]) for j in v["joints"]])
# the first guess follows parented chains only: the hose's forearm hangs from its control, so the joints are added the way an artist adds them (click a bone end)
P.remove_joint(1)
for bone, end, name in (("forearm.L", "head", "elbow"), ("hand.L", "head", "wrist"), ("hand.L", "tail", "hand_tip")):
    P.add_joint(bone, end, name=name)
out["joints_after_clicks"] = [(j["id"], j["bone"], j["end"]) for j in P.view()["joints"]]
print("RES joints", out["joints_after_clicks"])
ok, msgs = P.mark_as_part(bpy.context)
out["mark"] = dict(ok=ok, messages=msgs)
print("RES mark", ok, msgs, out["first_guess"])
P.end_session()
shapes = [o for o in bpy.data.objects if o.name.startswith("WGT")]
bpy.data.libraries.write(LIB, set([rig] + shapes), fake_user=True)


def drop_on(kind, fname, limbname="arm.L", curve_values=None):
    open_file(fname)
    flat.clear()
    drop._caches.clear()
    drop._highlights.clear()
    drop._defs.clear()
    T_ = truth_of(fname)
    defn = drop.read_definition_from_file(LIB, "Hose arm")
    variant = defn["default"]
    p = point_between(T_, limbname, "shoulder", "elbow", 0.5)
    o, d = front_ray(p)
    st = drop.make_state(bpy.context.evaluated_depsgraph_get(), bpy.context.scene, defn, variant, o, d)
    res = dict(state=st.get("kind"), guess=(st.get("guess") or {}).get("kind"), joint_errors_mm={k: e["mm"] for k, e in joint_errors({n: list(q) for n, q, _s in st["tube"]["joints"]}, T_, limbname).items()})
    A.begin_drop(bpy.context, st, defn)
    A.apply_session(bpy.context)
    rep = A.ADJ["last_report"]
    A.end_session(bpy.context)
    out_rig = bpy.data.objects[rep["armature"]]
    names = [next(n for n in rep["bones"] if n.startswith(x)) for x in ("upper_arm", "forearm", "hand")]
    res["names"] = names
    res["bones"] = sorted(rep["bones"])
    res["settings"] = {n: settings(out_rig, n) for n in names[:2]}
    res["attach"] = rep.get("flat_attach")
    J = [q for _n, q, _s in st["tube"]["joints"]]
    res["segment_lengths_m"] = [round((J[1] - J[0]).length, 4), round((J[2] - J[1]).length, 4)]
    return out_rig, names, res


def points_of(obj_name):
    dg = bpy.context.evaluated_depsgraph_get()
    ob = bpy.data.objects[obj_name]
    ev = ob.evaluated_get(dg)
    if ob.type == 'MESH':
        me = ev.to_mesh()
        pts = [ev.matrix_world @ v.co for v in me.vertices]
        ev.to_mesh_clear()
        return pts
    return [ev.matrix_world @ Vector(p.position) for l in ev.data.layers if l.name == "arm.L" for s in l.frames[0].drawing.strokes for p in s.points]


for kind, fname, obj in (("mesh", "flat_mesh_onepiece", "arm.L"), ("gp", "flat_gp_onepiece", "Character GP"), ("self", None, None)):
    if fname is None:
        break
    r_, names, res = drop_on(kind, fname)
    res["rest"] = snap(r_, names)
    res["rest_curve_vs_source_pct_of_chord"] = diff(res["rest"]["shape"], {names[0]: src_rest["shape"]["upper_arm.L"], names[1]: src_rest["shape"]["forearm.L"]})
    rest_pts = points_of(obj)
    ctl = next(n for n in res["bones"] if n.startswith("ctl_elbow"))
    pose_elbow(r_, ctl)
    res["posed"] = snap(r_, names)
    posed_pts = points_of(obj)
    res["target_moved_mm"] = round(max((a - b).length for a, b in zip(rest_pts, posed_pts)) * 1000, 1)
    res["target_out_of_plane_mm"] = round(max(abs(a.y - b.y) for a, b in zip(rest_pts, posed_pts)) * 1000, 3)
    # does the drawing really bend with the segments? the same pose with one segment per bone
    segs = {n: r_.data.bones[n].bbone_segments for n in names[:2]}
    for n in names[:2]:
        r_.data.bones[n].bbone_segments = 1
    r_.update_tag()
    bpy.context.view_layer.update()
    res["target_bendy_vs_straight_bones_mm"] = round(max((a - b).length for a, b in zip(posed_pts, points_of(obj))) * 1000, 1)
    for n in names[:2]:
        r_.data.bones[n].bbone_segments = segs[n]
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(W, "results", "hose_dropped_%s.blend" % kind), compress=True, copy=True)
    out[kind] = res
    print("RES", kind, "curve rest vs source %% of chord", res["rest_curve_vs_source_pct_of_chord"], "| elbow (deg, gap mm) source", src_rest["elbow"], src_posed["elbow"], "built", res["rest"]["elbow"],
          res["posed"]["elbow"], "| moved", res["target_moved_mm"], "bendy vs straight", res["target_bendy_vs_straight_bones_mm"], "out of plane", res["target_out_of_plane_mm"])
    print("RES    settings", res["settings"], "\nRES    lengths", res["segment_lengths_m"], "errors", res["joint_errors_mm"], "attach", res["attach"])
# the control: the same part placed at its own joints, and twice as large (same proportions): what the refit alone does to the curve
bpy.ops.wm.read_factory_settings(use_empty=True)
drop._defs.clear()
defn = drop.read_definition_from_file(LIB, "Hose arm")
for label, k in (("own_joints", 1.0), ("twice_as_large", 2.0)):
    lm = {"shoulder": S, "elbow": S + (E - S) * k, "wrist": S + (Wr - S) * k, "hand_tip": S + (T - S) * k}
    with C.open_source(defn) as src:
        rep = refit.build_armature_part(defn["contract"], defn["default"], src, lm, side="L", name="Hose " + label)
    r_ = bpy.data.objects[rep["armature"]]
    names = [next(n for n in rep["bones"] if n.startswith(x)) for x in ("upper_arm", "forearm", "hand")]
    rest = snap(r_, names)
    pose_elbow(r_, next(n for n in rep["bones"] if n.startswith("ctl_elbow")), dz=-0.14 * k)
    posed = snap(r_, names)
    ren = lambda d_: {names[0]: d_["shape"]["upper_arm.L"], names[1]: d_["shape"]["forearm.L"]}
    out[label] = dict(settings={n: settings(r_, n) for n in names[:2]}, rest_diff_pct_of_chord=diff(rest["shape"], ren(src_rest)), posed_diff_pct_of_chord=diff(posed["shape"], ren(src_posed)),
                      elbow_rest=rest["elbow"], elbow_posed=posed["elbow"])
    print("RES", label, out[label]["rest_diff_pct_of_chord"], out[label]["posed_diff_pct_of_chord"], "elbow", rest["elbow"], posed["elbow"],
          {n: (v["bbone_curveinx"], v["bbone_curveoutx"], v["bbone_x"], v["length_m"]) for n, v in out[label]["settings"].items()})
    print("RES    max offset of the upper curve, src vs built (share of chord)", max(map(abs, src_rest["shape"]["upper_arm.L"])), max(map(abs, rest["shape"][names[0]])))
print("RES source", out["source"]["settings"], out["source"]["segment_lengths_m"])
save("d_hose.json", out)
