"""Review test 1: is "works" real? Guess, confirm, then both snaps at poses the builder did not use; bones AND mesh points.
Also lists what else the snap changed. Usage: -- <out name> [three_bones_off]"""
import json, time
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_lib import *
args = sys.argv[sys.argv.index("--") + 1:]
rig = get_rig(); engine = os.path.basename(bpy.data.filepath).split("__")[0]
t0 = time.time(); prop = rig_guess.guess(rig); tg = time.time() - t0
rig_guess.write_description(rig, prop)
bfa_rig_ops.register(); bpy.ops.object.mode_set(mode='POSE')
for o in skinned(rig):
    for m in o.modifiers:
        if m.type != 'ARMATURE': m.show_viewport = False
base = {p.name: p.matrix_basis.copy() for p in rig.pose.bones}
def reset():
    for n, m in base.items(): rig.pose.bones[n].matrix_basis = m
    upd(rig)
pb = rig.pose.bones; rows = []
for limb in prop["limbs"]:
    if limb["status"] != "guessed": continue
    ch = [rig.data.bones[n] for n in limb["solver_chain"]]
    a, b, c = ch[0].head_local, ch[1].head_local, ch[1].tail_local
    u, v = (b - a), (c - b)
    n = u.cross(v); restbend = math.degrees(u.angle(v)); n = n.normalized() if n.length > 1e-7 else Vector((1, 0, 0))
    L, ax, fk, ik, pole = limb["length_m"], (c - a).normalized(), limb["fk_controls"], limb["ik_control"], limb["pole_control"]
    mir = -1 if limb["side"] == "right" else 1
    def hinge(): return ((pb[fk[0]].matrix @ rig.data.bones[fk[0]].matrix_local.inverted()).to_3x3() @ n).normalized()
    def fkpose(name):
        body = name.endswith("+body") and pose_body(rig, engine, limb["side"])
        k = name.split("+")[0]
        if k == "extreme": turn(rig, fk[0], Vector((1, 0, 0)), 50); turn(rig, fk[1], hinge(), 120); turn(rig, fk[2], hinge(), 45) if len(fk) > 2 else 0
        if k == "straight": turn(rig, fk[0], Vector((0, 1, 0)), 30 * mir); turn(rig, fk[1], hinge(), 2 - restbend)
        if k == "locked_straight": turn(rig, fk[1], hinge(), -restbend)
        if k == "bend": turn(rig, fk[0], Vector((1, 0, 0)), 30); turn(rig, fk[1], hinge(), 50)
        if k == "twist_fore":
            turn(rig, fk[1], hinge(), 50); d = (pb[fk[1]].matrix @ rig.data.bones[fk[1]].matrix_local.inverted()).to_3x3() @ v
            turn(rig, fk[1], d.normalized(), 60)
        if k == "hyper": turn(rig, fk[1], hinge(), -restbend - 25)
    def ikpose(name):
        body = name.endswith("+body") and pose_body(rig, engine, limb["side"])
        k = name.split("+")[0]
        if k == "extreme": shift(rig, ik, -ax * 0.65 * L)
        if k == "straight": shift(rig, ik, -ax * 0.004 * L)
        if k == "far": shift(rig, ik, ax * 0.3 * L)
        if k in ("bend", "poleoff"): shift(rig, ik, -ax * 0.25 * L + n * 0.2 * L * mir)
        if k == "poleoff" and pole:
            upd(rig); h = pb[limb["result"][0]].head.copy(); turn(rig, pole, (pb[limb["result"][2 if len(limb["result"]) > 2 else 1]].head - h).normalized(), 110, about=h)
    def run(kind, name):
        reset(); f2i = kind == "fk_to_ik"
        switch(rig, limb, limb["fk_value"] if f2i else limb["ik_value"])
        (fkpose if f2i else ikpose)(name)
        # a real snap starts with the other side somewhere else, not at rest
        want, wmesh, before = bones_state(rig), mesh_state(rig), channels(rig)
        rig.data.bones.active = rig.data.bones[ik]
        t = time.time(); (bpy.ops.bfa_rig.snap_fk_to_ik if f2i else bpy.ops.bfa_rig.snap_ik_to_fk)(); dt = time.time() - t
        said = bfa_rig_ops.LAST["residual_mm"]
        after = channels(rig)
        switch(rig, limb, limb["ik_value"] if f2i else limb["fk_value"])
        mm, deg, worst = bone_diff(want, bones_state(rig), rig)
        mesh = mesh_diff(wmesh, mesh_state(rig))
        okset = {ik, pole} | set(limb["ik_extra"].values()) if f2i else set(fk)
        ch = changed(before, after)
        other = [c for c in ch if c[0] not in okset]
        locsc = sorted({"%s.%s" % c for c in ch if c[1] in ("scale",) or (c[1] == "location" and not f2i)})
        r = dict(limb=limb["side"] + " " + limb["kind"], kind=kind, pose=name, bone_mm=round(mm, 3), pct=round(mm / L / 10, 3), deg=round(deg, 2), worst=worst, mesh_mm=round(mesh, 3), said_mm=round(said, 3), sec=round(dt, 2), other=other, loc_scale=locsc)
        rows.append(r); print("T1", engine, r["limb"], kind, name, "bone %.3fmm %.2f%% %.1fdeg(%s) mesh %.3f said %.3f %.2fs" % (mm, mm / L / 10, deg, worst, mesh, said, dt), "OTHER %s" % other[:4] if other else "", "LOCSC %s" % locsc if locsc else "")
    for name in ("extreme", "straight", "locked_straight", "twist_fore", "hyper", "bend+body"): run("fk_to_ik", name)
    for name in ("extreme", "straight", "far", "poleoff", "bend+body"): run("ik_to_fk", name)
reset()
json.dump({"seconds": tg, "messages": prop["messages"], "limbs": [{k: v for k, v in l.items() if k not in ("evidence",)} for l in prop["limbs"]], "rows": rows}, open(os.path.join(R, "results", args[0]), "w"), indent=0)
