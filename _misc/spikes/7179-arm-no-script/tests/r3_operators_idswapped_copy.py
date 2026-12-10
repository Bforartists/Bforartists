# copy of the reviewer's r3_operators.py, only the two operator ids swapped (ids were renamed to match the button labels)
"""Review R3: the generic operators, cases the builder did not run. Bforartists (and optionally plain Blender), headless.
  <program> -b -Y --factory-startup <arm_noscript.blend> --python r3_operators.py -- <code dir> <out.json> <blend dir>
Groups: A snap IK->FK on other poses, B snap FK->IK twist decomposition and near-straight elbows, C pole sweep (is the
twist residual a limit of the IK chain?), D parent switch keep-pose (all pairs, root moved, ik 0.5), E switch-and-snap
incl. from a half blend, F auto-key in an animation, G other active bones, H renamed bones, I the no-driver file,
J rotated and scaled armature object, K unregister / register.
Residuals: deform = largest head/tail distance (mm) and rotation (deg) of the 8 deform bones; verts = largest distance of
the evaluated mesh vertices (mm); both between the pose before and after the operation (with the other mode on).
"""
import bpy, sys, os, json, math, random, traceback
from mathutils import Matrix, Vector, Euler

argv = sys.argv[sys.argv.index("--") + 1:]
CODE, OUT, BLEND = argv[0], argv[1], argv[2]
sys.path.insert(0, CODE)
import bfa_rig_ops as ops
ops.register()
R = math.radians
RES = {"program": bpy.app.version_string, "code": os.path.basename(os.path.dirname(CODE + "/")), "groups": {}}
G = {}   # live handles, refreshed after a file load


def load(path=None):
    if path:
        bpy.ops.wm.open_mainfile(filepath=path, load_ui=False)
    rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    G.update(rig=rig, mesh=[o for o in bpy.data.objects if o.type == 'MESH'][0], pb=rig.pose.bones)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    if bpy.context.mode != 'POSE':
        bpy.ops.object.mode_set(mode='POSE')
    G["DEF"] = [b.name for b in rig.data.bones if b.use_deform]
    G["names"] = {b.name: b.name for b in rig.data.bones}     # original name -> current name (renamed copy)


def N(n):
    return G["names"][n]


def P(n):
    return G["pb"][N(n)]


def upd():
    G["rig"].update_tag()
    bpy.context.view_layer.update()


def H():
    return P("ik_hand.L")


def reset():
    for p in G["pb"]:
        p.location = (0, 0, 0)
        p.rotation_euler = (0, 0, 0)
        p.scale = (1, 1, 1)
    if "ik" in H():
        H()["ik"] = 1.0
    if "parent" in H():
        H()["parent"] = 0
    upd()


def snap():
    upd()
    dg = bpy.context.evaluated_depsgraph_get()
    eo = G["mesh"].evaluated_get(dg)
    me = eo.to_mesh()
    v = [G["mesh"].matrix_world @ x.co for x in me.vertices]
    eo.to_mesh_clear()
    return {"m": {n: G["pb"][n].matrix.copy() for n in G["DEF"]}, "v": v}


def diff(A, B):
    mm = deg = 0.0
    per = {}
    for n in A["m"]:
        a, b = A["m"][n], B["m"][n]
        L = Vector((0, G["rig"].data.bones[n].length, 0))      # the real tail, not a point 1 m along the bone
        mm = max(mm, (a.translation - b.translation).length * 1000, ((a @ L) - (b @ L)).length * 1000)
        q = a.to_quaternion().rotation_difference(b.to_quaternion()).angle
        per[n] = math.degrees(min(q, 2 * math.pi - q))
        deg = max(deg, per[n])
    vmm = max((u - w).length for u, w in zip(A["v"], B["v"])) * 1000
    lever = max(mm, max(((A["m"][n] @ Vector((0, 1, 0))) - (B["m"][n] @ Vector((0, 1, 0)))).length * 1000 for n in A["m"]))
    return {"mm": round(mm, 5), "deg": round(deg, 4), "verts_mm": round(vmm, 5), "mm_1m_lever": round(lever, 5),
            "per_bone_deg": {k: round(x, 3) for k, x in per.items() if x > 0.01}}


def run(op, active="ik_hand.L", **kw):
    rig = G["rig"]
    rig.data.bones.active = rig.data.bones[N(active)]
    with bpy.context.temp_override(object=rig, active_object=rig, active_pose_bone=G["pb"][N(active)]):
        r = getattr(bpy.ops.bfa_rig, op)(**kw)
    upd()
    return r, dict(ops.LAST)


def wmove(p, d, deg=0.0, axis='Z'):
    """move a control by d (armature-space metres) and turn it about its head around an armature axis"""
    M = p.matrix.copy()
    o = M.translation.copy()
    p.matrix = Matrix.Translation(Vector(d)) @ Matrix.Translation(o) @ Matrix.Rotation(R(deg), 4, axis) @ Matrix.Translation(-o) @ M
    upd()


def fk(ua, fa, ha):
    H()["ik"] = 0.0
    for n, e in (("fk_upper_arm.L", ua), ("fk_forearm.L", fa), ("fk_hand.L", ha)):
        P(n).rotation_euler = Euler([R(x) for x in e])
    upd()


def torso(root=False):
    P("spine_1").rotation_euler = (0, 0, R(15))
    P("spine_2").rotation_euler = (R(10), 0, 0)
    P("spine_3").rotation_euler = (R(30), R(-10), 0)
    if root:
        P("root").location = (0.3, 0.2, 0.0)
        P("root").rotation_euler = (0, 0, R(45))
    upd()


def straight_elbow(bend_deg=0.0):
    """FK forearm set so the elbow is straight (bend_deg = 0) or bent by bend_deg about the forearm's X axis"""
    rig = G["rig"]
    ua, fa = P("fk_upper_arm.L"), P("fk_forearm.L")
    Rrel = (rig.data.bones[N("fk_upper_arm.L")].matrix_local.to_3x3().inverted() @ rig.data.bones[N("fk_forearm.L")].matrix_local.to_3x3())
    y = Rrel @ Vector((0, 1, 0))
    D = y.rotation_difference(Vector((0, 1, 0))).to_matrix()
    new = ua.matrix.to_3x3() @ D @ Rrel @ Matrix.Rotation(R(bend_deg), 3, 'X')
    M = new.to_4x4()
    M.translation = fa.matrix.translation
    fa.matrix = M
    upd()


def case(label, setup, op, after, **kw):
    reset()
    setup()
    S0 = snap()
    try:
        r, last = run(op, **kw)
    except Exception as e:
        return {"error": repr(e)[:300]}
    after()
    S1 = snap()
    d = diff(S0, S1)
    d["operator_reported"] = [round(last.get("residual_mm", -1), 5), round(last.get("residual_deg", -1), 4)]
    print("R3", label, d["mm"], d["deg"], d["verts_mm"])
    return d


ik0 = lambda: (H().__setitem__("ik", 0.0), upd())
ik1 = lambda: (H().__setitem__("ik", 1.0), upd())

load()
# ---------------- A: snap IK -> FK on other poses ----------------
A = {}
A["above head"] = case("A above", lambda: wmove(H(), (-0.10, 0.0, 0.50), 60, 'X'), "snap_fk_to_ik", ik0)
A["behind back, pole sideways"] = case("A behind", lambda: (wmove(H(), (-0.20, 0.25, -0.20), -45, 'Y'), wmove(P("ik_arm_pole.L"), (0, -0.2, 0))), "snap_fk_to_ik", ik0)
A["far reach (arm straight)"] = case("A reach", lambda: wmove(H(), (0.20, 0.05, -0.05), 0), "snap_fk_to_ik", ik0)
A["torso + root moved, hand on Chest"] = case("A chest", lambda: (torso(True), H().__setitem__("parent", 1), upd(), wmove(H(), (0.0, 0.1, 0.1), 30, 'X')), "snap_fk_to_ik", ik0)
RES["groups"]["A_snap_fk_to_ik"] = A

# ---------------- B: snap FK -> IK, twist decomposition ----------------
B = {}
B["bend only 30/40/20"] = case("B bend", lambda: fk((30, 0, 0), (40, 0, 0), (20, 0, 0)), "snap_ik_to_fk", ik1)
B["upper arm twist only (Y 35)"] = case("B ua", lambda: fk((30, 35, 0), (40, 0, 0), (20, 0, 0)), "snap_ik_to_fk", ik1)
B["forearm twist only (Y 25)"] = case("B fa", lambda: fk((30, 0, 0), (40, 25, 0), (20, 0, 0)), "snap_ik_to_fk", ik1)
B["hand twist only (Y 50)"] = case("B hand", lambda: fk((30, 0, 0), (40, 0, 0), (20, 50, 0)), "snap_ik_to_fk", ik1)
B["all three twists (builder's case)"] = case("B all", lambda: fk((30, 35, 0), (40, 25, 0), (20, 50, 0)), "snap_ik_to_fk", ik1)
B["forearm side bend (Z 20)"] = case("B faz", lambda: fk((30, 0, 0), (40, 0, 20), (20, 0, 0)), "snap_ik_to_fk", ik1)
B["elbow straight"] = case("B straight", lambda: (fk((20, 0, 10), (0, 0, 0), (10, 0, 0)), straight_elbow(0.0)), "snap_ik_to_fk", ik1)
B["elbow bent 0.5 deg"] = case("B 0.5", lambda: (fk((20, 0, 10), (0, 0, 0), (10, 0, 0)), straight_elbow(0.5)), "snap_ik_to_fk", ik1)
B["elbow bent 3 deg"] = case("B 3", lambda: (fk((20, 0, 10), (0, 0, 0), (10, 0, 0)), straight_elbow(3.0)), "snap_ik_to_fk", ik1)
B["torso + root moved, hand on Hips, twist"] = case("B hips", lambda: (torso(True), H().__setitem__("parent", 2), fk((30, 35, 0), (40, 25, 0), (20, 50, 0))), "snap_ik_to_fk", ik1)
RES["groups"]["B_snap_ik_to_fk"] = B


# ---------------- C: pole sweep, the best the IK chain can do ----------------
def sweep(setup):
    reset()
    setup()
    S0 = snap()
    run("snap_ik_to_fk")
    ik1()
    base = diff(S0, snap())
    pole = P("ik_arm_pole.L")
    M0 = pole.matrix.copy()
    sh = P("fk_upper_arm.L").head.copy()
    wr = P("fk_hand.L").head.copy()
    ax = (wr - sh).normalized()
    best = None
    for a in range(-180, 180):
        Rm = Matrix.Translation(sh) @ Matrix.Rotation(R(a * 0.5 if False else a), 4, ax) @ Matrix.Translation(-sh)
        pole.matrix = Rm @ M0
        upd()
        d = diff(S0, snap())
        if best is None or d["deg"] < best[1]["deg"]:
            best = (a, d)
    pole.matrix = M0
    upd()
    return {"operator": {"mm": base["mm"], "deg": base["deg"], "per_bone_deg": base["per_bone_deg"]},
            "best_pole_turn_deg": best[0], "best": {"mm": best[1]["mm"], "deg": best[1]["deg"], "per_bone_deg": best[1]["per_bone_deg"]}}


C = {}
C["all three twists"] = sweep(lambda: fk((30, 35, 0), (40, 25, 0), (20, 50, 0)))
C["upper arm twist only"] = sweep(lambda: fk((30, 35, 0), (40, 0, 0), (20, 0, 0)))
C["forearm twist only"] = sweep(lambda: fk((30, 0, 0), (40, 25, 0), (20, 0, 0)))
for k, v in C.items():
    print("R3 C", k, v["operator"]["deg"], "best", v["best"]["deg"], "at", v["best_pole_turn_deg"])
RES["groups"]["C_pole_sweep"] = C

# ---------------- D: parent switch keep-pose ----------------
D = {}
SP = ("WORLD", "CHEST", "HIPS")
for ikv in (1.0, 0.5, 0.0):
    for s in range(3):
        for e in range(3):
            if s == e:
                continue
            def setup(s=s, ikv=ikv):
                H()["ik"] = ikv
                H()["parent"] = s
                upd()
                torso(True)
                wmove(H(), (-0.08, 0.04, 0.12), 25)
                P("fk_forearm.L").rotation_euler = (R(30), 0, 0)
                upd()
            reset()
            setup()
            hand0 = H().matrix.copy()
            S0 = snap()
            r, last = run("switch_parent", space=SP[e])
            S1 = snap()
            hd = ops.err(hand0, H().matrix)
            d = diff(S0, S1)
            D["%s->%s ik=%s" % (SP[s], SP[e], ikv)] = {"hand_mm": round(hd[0], 5), "hand_deg": round(hd[1], 4), "deform_mm": d["mm"],
                                                       "deform_deg": d["deg"], "verts_mm": d["verts_mm"], "value_after": int(H()["parent"])}
RES["groups"]["D_parent_switch"] = D
print("R3 D max hand mm", max(v["hand_mm"] for v in D.values()), "deform mm", max(v["deform_mm"] for v in D.values()), "verts", max(v["verts_mm"] for v in D.values()))

# ---------------- E: switch and snap ----------------
E = {}
E["IK pose above head -> FK"] = case("E fk", lambda: wmove(H(), (-0.10, 0.0, 0.50), 60, 'X'), "switch_ikfk", lambda: None, mode='FK')
E["FK twisted pose -> IK"] = case("E ik", lambda: fk((20, 30, -15), (50, 35, 0), (-20, 60, 25)), "switch_ikfk", lambda: None, mode='IK')
E["half blend (ik 0.5) -> FK"] = case("E half fk", lambda: (fk((20, 0, 0), (50, 0, 0), (-20, 0, 0)), wmove(H(), (-0.1, 0.05, 0.2), 30), H().__setitem__("ik", 0.5), upd()), "switch_ikfk", lambda: None, mode='FK')
E["half blend (ik 0.5) -> IK"] = case("E half ik", lambda: (fk((20, 0, 0), (50, 0, 0), (-20, 0, 0)), wmove(H(), (-0.1, 0.05, 0.2), 30), H().__setitem__("ik", 0.5), upd()), "switch_ikfk", lambda: None, mode='IK')
E["already IK -> IK (pose from IK)"] = case("E ik ik", lambda: wmove(H(), (-0.10, 0.0, 0.50), 60, 'X'), "switch_ikfk", lambda: None, mode='IK')
RES["groups"]["E_switch_and_snap"] = E


# ---------------- F: auto-key inside an animation ----------------
def fcurves(rig):
    act = rig.animation_data.action if rig.animation_data else None
    if not act:
        return []
    return [fc for l in act.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves]


def anim_case(label, start_pose, op, **kw):
    """keys the whole start pose at frame 1 (as an animator would have), auto-key on, operator at frame 10.
    A static pose with a switch should look the same on every frame 1..20."""
    reset()
    rig = G["rig"]
    if rig.animation_data and rig.animation_data.action:
        rig.animation_data.action = None
    sc = bpy.context.scene
    sc.frame_set(1)
    start_pose()
    for p in G["pb"]:
        if p.bone.collections and any(c.name in ("FK", "IK", "Controls") for c in p.bone.collections):
            p.keyframe_insert("location", frame=1)
            p.keyframe_insert("rotation_euler", frame=1)
    for k in ("ik", "parent"):
        rig.keyframe_insert('pose.bones["%s"]["%s"]' % (H().name, k), frame=1)
    sc.frame_set(10)
    ref = snap()
    sc.tool_settings.use_keyframe_insert_auto = True
    r, last = run(op, **kw)
    sc.tool_settings.use_keyframe_insert_auto = False
    after10 = snap()
    per = {}
    for f in range(1, 21):
        sc.frame_set(f)
        per[f] = diff(ref, snap())
    fcs = fcurves(rig)
    out = {"keyed_by_operator": last.get("keyed"), "switch_frame_residual": diff(ref, after10)["mm"],
           "frame_deform_mm": {f: per[f]["mm"] for f in per}, "frame_verts_mm": {f: per[f]["verts_mm"] for f in per},
           "worst_frame": max(per, key=lambda f: per[f]["verts_mm"]), "worst_verts_mm": max(v["verts_mm"] for v in per.values()),
           "fcurves": len(fcs), "data_paths_all_pose_bones": all(fc.data_path.startswith("pose.bones[") for fc in fcs),
           "armature_data_animated": bool(rig.data.animation_data and rig.data.animation_data.action),
           "mesh_animated": bool(G["mesh"].animation_data and G["mesh"].animation_data.action) or bool(G["mesh"].data.animation_data),
           "actions": [a.name for a in bpy.data.actions],
           "interp_of_switch_props": {fc.data_path: [kp.interpolation for kp in fc.keyframe_points] for fc in fcs if '"]["' in fc.data_path}}
    print("R3 F", label, "worst frame", out["worst_frame"], out["worst_verts_mm"], "at switch frame", out["switch_frame_residual"])
    sc.frame_set(1)
    return out


F = {}
F["IK pose, Switch to FK at frame 10"] = anim_case("ikfk", lambda: wmove(H(), (-0.10, 0.05, 0.30), 30), "switch_ikfk", mode='FK')
F["torso posed, parent World->Chest at frame 10"] = anim_case("parent", lambda: (torso(), wmove(H(), (-0.08, 0.04, 0.12), 25)), "switch_parent", space='CHEST')
RES["groups"]["F_autokey_in_animation"] = F
G["rig"].animation_data.action = None if G["rig"].animation_data else None
for a in list(bpy.data.actions):
    bpy.data.actions.remove(a)


# ---------------- G: other active bones ----------------
def try_(f):
    try:
        return f()
    except Exception as e:
        return "error: " + repr(e)[:200]


class Rec:
    def __init__(self): self.calls = []
    def row(self, **k): return self
    def column(self, **k): return self
    def label(self, **k): self.calls.append(["label", k.get("text"), k.get("icon")])
    def prop(self, d, p, **k): self.calls.append(["prop", p, k.get("text")])
    def operator(self, i, **k):
        self.calls.append(["operator", i, k.get("text"), k.get("icon")])
        return type("O", (), {})()
    def operator_menu_enum(self, i, p, **k): self.calls.append(["menu", i, k.get("text"), k.get("icon")])


Gr = {}
for act in ("ik_hand.L", "fk_forearm.L", "ik_arm_pole.L", "root", "spine_2", "DEF-hand.L"):
    reset()
    torso()
    H()["parent"] = 1
    upd()
    rig = G["rig"]
    rig.data.bones.active = rig.data.bones[N(act)]
    with bpy.context.temp_override(object=rig, active_object=rig, active_pose_bone=G["pb"][N(act)]):
        polls = {o: getattr(bpy.ops.bfa_rig, o).poll() for o in ("snap_fk_to_ik", "snap_ik_to_fk", "switch_ikfk", "switch_parent")}
        items = try_(lambda: [(i[0], i[1], i[4]) for i in ops._space_items(None, bpy.context)])
        lay = Rec()
        drawn = try_(lambda: (ops.VIEW3D_PT_bfa_rig.draw(type("S", (), {"layout": lay})(), bpy.context), lay.calls)[1])
    hand0 = H().matrix.copy()
    sp = try_(lambda: run("switch_parent", active=act, space='HIPS')[0])
    sp_after = {"parent": int(H()["parent"]), "hand_mm": round(ops.err(hand0, H().matrix)[0], 4)}
    reset()
    sw = try_(lambda: run("switch_ikfk", active=act, mode='FK')[0])
    Gr[act] = {"polls": polls, "space_items": items, "panel": drawn, "switch_parent_HIPS": str(sp), "after_switch_parent": sp_after,
               "switch_ikfk_FK": str(sw)}
    print("R3 G", act, polls, items, "switch_parent:", str(sp)[:90], sp_after, "switch_ikfk:", str(sw)[:90])
RES["groups"]["G_active_bone"] = Gr

# ---------------- J: rotated and scaled armature object (same file, reloaded) ----------------
J = {}
load(os.path.join(BLEND, "arm_noscript.blend"))
G["rig"].matrix_world = Matrix.Translation((1.0, -2.0, 0.5)) @ Matrix.Rotation(R(90), 4, 'Z') @ Matrix.Scale(1.5, 4)
upd()
J["object turned 90 deg Z, scale 1.5: FK->IK bend"] = case("J bend", lambda: fk((30, 0, 0), (40, 0, 0), (20, 0, 0)), "snap_ik_to_fk", ik1)
J["object turned 90 deg Z, scale 1.5: FK->IK elbow straight"] = case("J straight", lambda: (fk((20, 0, 10), (0, 0, 0), (10, 0, 0)), straight_elbow(0.0)), "snap_ik_to_fk", ik1)
J["object turned 90 deg Z, scale 1.5: FK->IK elbow 0.5 deg"] = case("J 0.5", lambda: (fk((20, 0, 10), (0, 0, 0), (10, 0, 0)), straight_elbow(0.5)), "snap_ik_to_fk", ik1)
J["object turned 90 deg Z, scale 1.5: IK->FK above head"] = case("J ikfk", lambda: wmove(H(), (-0.10, 0.0, 0.50), 60, 'X'), "snap_fk_to_ik", ik0)
RES["groups"]["J_object_transform"] = J

# ---------------- H: every bone renamed ----------------
Hn = {}
load(os.path.join(BLEND, "arm_noscript.blend"))
bpy.ops.object.mode_set(mode='OBJECT')
rnd = random.Random(1)
for b in list(G["rig"].data.bones):
    old = b.name
    b.name = "x%06d" % rnd.randint(0, 999999)
    G["names"][old] = b.name
bpy.ops.object.mode_set(mode='POSE')
names = dict(G["names"])
G["DEF"] = [b.name for b in G["rig"].data.bones if b.use_deform]
upd()
drv_ok = []
for fc in G["rig"].animation_data.drivers:
    try:
        G["rig"].path_resolve(fc.data_path)
        ok = True
    except Exception:
        ok = False
    drv_ok.append({"path": fc.data_path, "resolves": ok, "valid": fc.driver.is_valid, "var": fc.driver.variables[0].targets[0].data_path})
Hn["drivers_after_rename"] = drv_ok
Hn["FK->IK bend"] = case("H bend", lambda: fk((30, 0, 0), (40, 0, 0), (20, 0, 0)), "snap_ik_to_fk", ik1)
Hn["IK->FK above head"] = case("H ikfk", lambda: wmove(H(), (-0.10, 0.0, 0.50), 60, 'X'), "snap_fk_to_ik", ik0)
Hn["switch to FK"] = case("H sw", lambda: wmove(H(), (-0.10, 0.0, 0.50), 60, 'X'), "switch_ikfk", lambda: None, mode='FK')
reset(); torso(True); wmove(H(), (-0.08, 0.04, 0.12), 25)
h0 = H().matrix.copy()
S0 = snap()
r = run("switch_parent", space='CHEST')
Hn["parent World->Chest"] = {"hand_mm": round(ops.err(h0, H().matrix)[0], 5), "deform": diff(S0, snap()), "value": int(H()["parent"]),
                             "weights": [t.weight for t in G["rig"].evaluated_get(bpy.context.evaluated_depsgraph_get()).pose.bones[N("ik_hand.L")].constraints[0].targets]}
RES["groups"]["H_renamed"] = Hn
print("R3 H", json.dumps({k: v for k, v in Hn.items() if k != "drivers_after_rename"})[:400])

# ---------------- I: the file without drivers ----------------
I = {}
load(os.path.join(BLEND, "arm_noscript_zero.blend"))
I["description_switch_present"] = any("bfa_rig_switch_bone" in c for c in G["rig"].data.collections_all)
I["ik_hand_props"] = list(H().keys())
for op, kw in (("snap_fk_to_ik", {}), ("snap_ik_to_fk", {}), ("switch_ikfk", {"mode": 'FK'}), ("switch_parent", {"space": 'WORLD'})):
    reset()
    I[op] = try_(lambda: str(run(op, **kw)))
    print("R3 I", op, str(I[op])[:150])
RES["groups"]["I_zero_file"] = I

# ---------------- K: unregister / register ----------------
ops.unregister()
K = {"after_unregister": {"ops": [o for o in dir(bpy.ops.bfa_rig)], "panel": hasattr(bpy.types, "VIEW3D_PT_bfa_rig")}}
ops.register()
K["after_register_again"] = {"ops": [o for o in dir(bpy.ops.bfa_rig)], "panel": hasattr(bpy.types, "VIEW3D_PT_bfa_rig")}
RES["groups"]["K_register"] = K
print("R3 K", K)
json.dump(RES, open(OUT, "w"), indent=1, default=str)
print("R3 DONE")
