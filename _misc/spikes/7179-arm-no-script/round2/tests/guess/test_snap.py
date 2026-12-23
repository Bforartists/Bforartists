# #7179: confirm the guessed description (in memory only) and measure both snaps per limb. Never saves the .blend.
# Usage: -- <guess.json> <out.json>
import bpy, json, sys, os, math
from mathutils import Matrix, Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig_guess, bfa_rig_ops
gpath, out = sys.argv[sys.argv.index("--") + 1:][:2]
prop = json.load(open(gpath))
rig = bpy.data.objects[prop["rig"]]
bpy.context.view_layer.objects.active = rig
rig.hide_set(False); rig.select_set(True)
upd = rig_guess.upd
rig_guess.quiet_meshes(rig)         # measured on the bones; the skin does not change them
upd(rig)
random_state = rig_guess.random.seed(7179)
parts = rig_guess.write_description(rig, prop)
bfa_rig_ops.register()
bpy.ops.object.mode_set(mode='POSE')
bpy.context.scene.tool_settings.use_keyframe_insert_auto = False
# variant for attributing residuals only: the rig with solver stretch switched off (in memory)
if "nostretch" in sys.argv:
    for l in prop["limbs"]:
        for n in l["solver_chain"]:
            rig.pose.bones[n].ik_stretch = 0.0
P = rig_guess.Probe(rig)
P.snapshot()
pb = rig.pose.bones
usable = [l for l in prop["limbs"] if l["status"] == "guessed"]
results = {"rig": rig.name, "parts": parts, "limbs": []}

def put(name, M):
    bfa_rig_ops.set_matrix(rig, pb[name], M)

def turn(name, axis, deg, about=None):
    upd(rig)
    M = pb[name].matrix.copy()
    h = M.translation.copy() if about is None else about
    put(name, Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h) @ M)

def shift(name, v):
    upd(rig)
    M = pb[name].matrix.copy()
    put(name, Matrix.Translation(v) @ M)

def switch(limb, value):
    key = (limb["switch_bone"], limb["switch_prop"])
    P.set_prop(key, value)

def read(names):
    upd(rig)
    return {n: (pb[n].head.copy(), pb[n].tail.copy(), pb[n].matrix.to_quaternion()) for n in names}

def diff(a, b, L):
    mm = max(max((a[n][0] - b[n][0]).length, (a[n][1] - b[n][1]).length) for n in a) * 1000
    deg = max(rig_guess.qangle(a[n][2], b[n][2]) for n in a)
    worst = max(a, key=lambda n: (a[n][1] - b[n][1]).length)
    return {"mm": round(mm, 3), "pct": round(mm / (L * 1000) * 100, 3), "deg": round(deg, 2), "worst": worst}

def moved_deforms(before, limb_joint0):
    now = read(P.deforms)
    return [n for n in P.deforms if (now[n][0] - before[n][0]).length > 0.001 or (now[n][1] - before[n][1]).length > 0.001
            or rig_guess.qangle(now[n][2], before[n][2]) > 1]

# FK test poses: armature-space turns per joint (upper, lower, end, extra); "hinge" = only bend the middle joint in its plane
FK_POSES = {"bend":      {"up": (0, 25), "hinge": 45, "end": 0},
            "swung":     {"up": (1, 40), "hinge": 70, "end": 25},
            "out_of_plane": {"up": (2, -35), "hinge": 30, "end": -30}}
IK_POSES = {"pull":  {"d": 0.20, "side": 0.00, "rot": 0,  "swing": 0},
            "reach": {"d": 0.30, "side": 0.25, "rot": 25, "swing": 0},
            "aimed": {"d": 0.25, "side": -0.15, "rot": -20, "swing": 35}}

for limb in usable:
    D = limb["deform"]; fk = limb["fk_controls"]
    g = {"joints": [P.head[n] for n in limb["solver_chain"]] + [P.tail[limb["solver_chain"][-1]]]}
    normal, axis = rig_guess.limb_frame(g)
    L = limb["length_m"]
    j = g["joints"]
    bend_sign_axis = (j[1] - j[0]).cross(j[2] - j[1])
    bend_sign_axis = bend_sign_axis.normalized() if bend_sign_axis.length > 1e-6 else normal
    ax = [Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))]
    rec = {"kind": limb["kind"], "side": limb["side"], "length_m": L, "fk_to_ik": {}, "ik_to_fk": {}}
    # which skin bones belong to this limb: the ones its FK and IK controls move
    P.restore()
    switch(limb, limb["fk_value"]); base = read(P.deforms)
    turn(fk[0], normal, 30); turn(fk[1], bend_sign_axis, 30)
    mine = set(moved_deforms(base, 0))
    P.restore()
    switch(limb, limb["ik_value"]); base = read(P.deforms)
    shift(limb["ik_control"], -(j[-1] - j[0]).normalized() * 0.2 * L)
    mine |= set(moved_deforms(base, 0))
    mine = sorted(mine | set(D))
    rec["deform_bones_measured"] = len(mine)
    part = next(n for n in parts if n.endswith(" %d" % prop["limbs"].index(limb)))
    active = rig.data.bones[limb["ik_control"]]
    for name, pose in FK_POSES.items():
        P.restore(); switch(limb, limb["fk_value"])
        a, deg = pose["up"]
        turn(fk[0], ax[a], deg if limb["side"] != "right" or a == 0 else -deg)     # mirrored pose on the right
        upd(rig)
        cur_axis = (pb[D[1]].head - pb[D[0]].head)
        hinge = (pb[fk[0]].matrix.to_3x3() @ (rig.data.bones[fk[0]].matrix_local.to_3x3().inverted() @ bend_sign_axis)).normalized()
        turn(fk[1], hinge, pose["hinge"])
        if pose["end"] and len(fk) > 2 and fk[2]:
            turn(fk[2], normal, pose["end"])
        if len(fk) > 3 and fk[3]:
            turn(fk[3], normal, 15)
        want = read(mine)
        rig.data.bones.active = active
        bpy.ops.bfa_rig.snap_fk_to_ik()
        switch(limb, limb["ik_value"])
        rec["fk_to_ik"][name] = diff(want, read(mine), L)
        rec["fk_to_ik"][name]["pose_size_mm"] = diff(want, base, L)["mm"]
    for name, pose in IK_POSES.items():
        P.restore(); switch(limb, limb["ik_value"])
        inward = -(j[-1] - j[0]).normalized()
        shift(limb["ik_control"], inward * pose["d"] * L + normal * pose["side"] * L * (-1 if limb["side"] == "right" else 1))
        if pose["rot"]:
            turn(limb["ik_control"], normal, pose["rot"])
        if pose["swing"] and limb["pole_control"]:
            upd(rig)
            line = (pb[D[2] if len(D) > 2 else D[-1]].head - pb[D[0]].head).normalized()
            turn(limb["pole_control"], line, pose["swing"], about=pb[D[0]].head.copy())
        want = read(mine)
        rig.data.bones.active = active
        bpy.ops.bfa_rig.snap_ik_to_fk()
        switch(limb, limb["fk_value"])
        rec["ik_to_fk"][name] = diff(want, read(mine), L)
    # the one-button switch once, IK to FK and back
    P.restore(); switch(limb, limb["ik_value"])
    shift(limb["ik_control"], -(j[-1] - j[0]).normalized() * 0.25 * L)
    want = read(mine); rig.data.bones.active = active
    bpy.ops.bfa_rig.switch_ikfk(mode='FK'); a = diff(want, read(mine), L)
    bpy.ops.bfa_rig.switch_ikfk(mode='IK'); rec["round_trip_button"] = {"to_fk": a, "back_to_ik": diff(want, read(mine), L)}
    results["limbs"].append(rec)
    P.restore()
    for kind in ("fk_to_ik", "ik_to_fk"):
        print("RES", limb["side"], limb["kind"], kind, " ".join("%s=%.2fmm/%.2f%%/%.1fdeg(%s)" % (k, v["mm"], v["pct"], v["deg"], v["worst"]) for k, v in rec[kind].items()))
    print("RES", limb["side"], limb["kind"], "button", rec["round_trip_button"])
json.dump(results, open(out, "w"), indent=1)
