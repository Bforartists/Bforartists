# SPDX-License-Identifier: GPL-2.0-or-later
"""Review 2, the mirror beside the armature's middle: a model whose two legs differ, dropped from both sides, a handle moved afterwards, built, posed: each limb moves its own side only.
run_bfa.sh - tests/r2_mirror.py"""
import sys, os
HERE_ = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE_, "t_tool.py")).read().split("@section")[0])
import numpy as np
def scene(dx, uneven, origin=(0, 0, 0), rotz=0.0):
    open_blend(os.path.join(W, "blend", "body3d.blend"))
    body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    body.location = Vector(origin) + Vector((dx, 0, 0)); bpy.context.view_layer.update()
    V = np.array([tuple(body.matrix_world @ v.co) for v in body.data.vertices]); lo, hi = V.min(0), V.max(0); H = hi[2] - lo[2]; cx = (lo[0] + hi[0]) / 2
    if uneven:          # the right leg stands 6 degrees further out
        import math
        inv = body.matrix_world.inverted(); top = Vector((cx - 0.05 * H, 0, lo[2] + 0.45 * H))
        for v in body.data.vertices:
            w = body.matrix_world @ v.co
            if w.x < cx - 0.004 and w.z < top.z:
                d = w - top; t = min(1.0, -d.z / (0.05 * H)); a = -math.radians(uneven) * t
                w = top + Vector((d.x * math.cos(a) - -d.z * -math.sin(a) * 1.0, d.y, d.z)) if False else Vector((w.x + d.z * math.tan(math.radians(uneven)) * t, w.y, w.z)); v.co = inv @ w
        body.data.update(); bpy.context.view_layer.update()
        V = np.array([tuple(body.matrix_world @ v.co) for v in body.data.vertices])
    bpy.context.scene.cursor.location = origin
    A.end_session(quiet=True); rig = new_armature(); tool.activate(bpy.context); tool.sync(force=True); rig.data.use_mirror_x = True
    return body, rig, V, lo, hi, cx, H
def slice_mid(V, cx, side, z, H):
    s = V[(np.abs(V[:, 2] - z) < 0.02 * H) & ((V[:, 0] - cx) * side > 0) & (np.abs(V[:, 0] - cx) < 0.2 * H)]
    return (s[:, 0].min() + s[:, 0].max()) / 2 if len(s) else None
def moved_by(body, rig, base, name, dist):
    pb = rig.pose.bones[name]; old = pb.matrix_basis.copy(); pb.location = (0, 0, dist); pb.location = pb.bone.matrix_local.to_3x3().inverted() @ Vector((0, -dist, dist)); bpy.context.view_layer.update()
    d = np.linalg.norm(points()[body.name] - base, axis=1); pb.matrix_basis = old; bpy.context.view_layer.update(); return d
for dx, uneven, sgn in ((0.05, 0, 1), (0.05, 0, -1), (0.05, 6, 1), (0.05, 6, -1), (0.3, 6, 1), (0.3, 6, -1), (0.0, 6, 1), (-0.15, 0, 1)):
    tag = "%d cm beside%s, drop on %sX" % (dx * 100, ", legs differ" if uneven else "", "+" if sgn > 0 else "-")
    try:
        body, rig, V, lo, hi, cx, H = scene(dx, uneven)
        z = lo[2] + 0.30 * H; x = slice_mid(V, cx, sgn, z, H); d = defn(PART["leg"]); o = Vector((x, lo[1] - 20, z))
        st = state(d, "leg", o, Vector((0, 1, 0)), sockets=[]); st["attach"] = None; drop.prepare_build(bpy.context, st); p, note = A.add_new(bpy.context, st, d); q = mirror.twin_of(p)
        off = [round((q["pos"][n].x - slice_mid(V, cx, -sgn, q["pos"][n].z, H)) * 1000) for n in q["joint_names"][1:3]] if q else None
        L_ = lambda: {n: q["pos"][n].copy() for n in q["joint_names"]}
        a = L_(); n = p["joint_names"][1]; A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.01, -0.02, 0.0))); jump = (q["pos"][n] - a[n] - Vector((-0.01, -0.02, 0))).length * 1000
        check("%s: knee and ankle of the other leg in its middle" % tag, q is not None and (not dx or max(map(abs, off)) < 25), off_mm=off, note=note)
        check("%s: a knee moved 22 mm moves the twin's by as much" % tag, jump < 0.5 or not dx, jump_mm=round(jump, 1))
        A.ADJ["replace_parents"] = True; print("BUILD", A.apply(bpy.context))
        rig = bpy.context.edit_object or bpy.context.object
        if rig.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
        bpy.context.view_layer.update(); base = points()[body.name]
        ik = sorted(b.name for b in rig.pose.bones if b.name.startswith("ik_") and "pole" not in b.name)
        out = {}
        for b in ik:
            m = moved_by(body, rig, base, b, 0.12); own = 1 if b.endswith(("L", "l")) else -1
            low = (base[:, 2] < lo[2] + 0.25 * H); mine = low & ((base[:, 0] - cx) * own > 0); other = low & ((base[:, 0] - cx) * own < 0)
            out[b] = (round(float((m[mine] > 0.01).mean()), 2), round(float((m[other] > 0.01).mean()), 2))
        check("%s: built, each foot control moves its own lower leg and not the other" % tag, all(out["ik_foot." + k][0] > 0.9 and out["ik_foot." + k][1] < 0.02 for k in "LR"), own_and_other={k: v for k, v in out.items() if k in ("ik_foot.L", "ik_foot.R")})
        # built, the handles again
        bpy.ops.object.mode_set(mode='EDIT'); tool.activate(bpy.context); tool.sync(force=True)
        ps = [x for x in A.parts() if x["kind"] == "built"]; p = next((x for x in ps if x["side"] == ("L" if sgn > 0 else "R")), None); q = mirror.twin_of(p)
        if q is None: check("%s: built, still a pair" % tag, False, parts=[(x["label"], x["side"]) for x in ps]); continue
        a = q["pos"][n].copy(); A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.01, -0.02, 0.0))); jump = (q["pos"][n] - a - Vector((-0.01, -0.02, 0))).length * 1000
        check("%s: built, the twin's knee follows by as much" % tag, jump < 0.5 or not dx, jump_mm=round(jump, 1))
    except Exception: traceback.print_exc(); check(tag, False, err=traceback.format_exc()[-300:])
# a waiting spine's sockets, and a fitted pair kept in a saved file
for v in ("spine", "saved"):
    body, rig, V, lo, hi, cx, H = scene(0.05, 0); kind = "spine" if v == "spine" else "leg"; d = defn(PART[kind])
    o = Vector((cx if kind == "spine" else slice_mid(V, cx, 1, lo[2] + 0.3 * H, H), lo[1] - 20, lo[2] + (0.6 if kind == "spine" else 0.3) * H))
    st = state(d, kind, o, Vector((0, 1, 0)), sockets=[]); st["attach"] = None; drop.prepare_build(bpy.context, st); p, note = A.add_new(bpy.context, st, d)
    if v == "spine":
        n, m = [next(x for x in p["sock_names"] if "hip" in x and x.endswith(e)) for e in ("_L", "_R")]; a = p["pos"][m].copy()
        A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.01, -0.02, 0))); check("a waiting spine 5 cm beside: the other hip socket moves by as much", (p["pos"][m] - a - Vector((-0.01, -0.02, 0))).length < 0.002, off_mm=round((p["pos"][m] - a - Vector((-0.01, -0.02, 0))).length * 1000, 1))
    else:
        from bfa_rigging import keep
        keep.write(rig); path = os.path.join(W, "tmp", "r2_saved.blend"); bpy.ops.wm.save_as_mainfile(filepath=path); A.end_session(quiet=True); open_blend(path)
        if bpy.context.mode != 'EDIT_ARMATURE':
            bpy.context.view_layer.objects.active = next(x for x in bpy.data.objects if x.type == 'ARMATURE'); bpy.ops.object.mode_set(mode='EDIT')
        tool.activate(bpy.context); tool.sync(force=True); ps = A.pending_new(); p = ps[0]; q = mirror.twin_of(p); n = p["joint_names"][1]; a = q["pos"][n].copy()
        A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.01, -0.02, 0))); check("a fitted pair saved, opened: the twin follows by as much", len(ps) == 2 and (q["pos"][n] - a - Vector((-0.01, -0.02, 0))).length < 5e-4, off_mm=round((q["pos"][n] - a - Vector((-0.01, -0.02, 0))).length * 1000, 1))
print("RES TOTAL", sum(c["ok"] for c in CHECKS), "of", len(CHECKS))
