# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, mirror: drops on +X and -X, with and without a waiting spine, the model beside the armature's middle or all of it away from the world origin; Mirror to Other Side afterwards, handles, built."""
import sys, os
HERE_ = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE_, "t_tool.py")).read().split("@section")[0])
import numpy as np
WAIT = hasattr(A, "waiting_sockets")
def scene(dx=0.0, origin=(0, 0, 0), rot=0.0):
    open_blend(os.path.join(W, "blend", "body3d.blend"))
    body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    body.location = Vector(origin) + Vector((dx, 0, 0)); bpy.context.view_layer.update()
    V = np.array([tuple(body.matrix_world @ v.co) for v in body.data.vertices]); lo, hi = V.min(0), V.max(0)
    bpy.context.scene.cursor.location = origin
    A.end_session(quiet=True); rig = new_armature(); tool.activate(bpy.context); tool.sync(force=True); rig.data.use_mirror_x = True
    return body, rig, V, lo, hi
def put(rig, V, lo, hi, kind, sgn):
    H = hi[2] - lo[2]; cx = (lo[0] + hi[0]) / 2
    if kind == "spine": p = Vector((cx, 0, lo[2] + 0.6 * H))
    elif kind == "arm":
        x = cx + sgn * 0.27 * H; s = V[np.abs(V[:, 0] - x) < 0.015 * H]; p = Vector((x, 0, (s[:, 2].min() + s[:, 2].max()) / 2))
    else: p = Vector((cx + sgn * 0.06 * H, 0, lo[2] + 0.30 * H))
    o = Vector((p.x, lo[1] - 20, p.z)); d = defn(PART[kind]); rig.update_from_editmode()
    socks = [s for s in drop.find_sockets(bpy.context.scene, d["plug"]) if s["armature"] == rig.name] + (A.waiting_sockets(rig, d["plug"]) if WAIT and kind != "spine" else [])
    st = state(d, kind, o, Vector((0, 1, 0)), sockets=socks); st["attach"] = None
    if st.get("kind") != "ok": return None, "state %s %s" % (st.get("kind"), st.get("reason"))
    drop.prepare_build(bpy.context, st); return A.add_new(bpy.context, st, d)
def crossed(cx, p):
    """the limb's knee lies on the side its label says"""
    k = p["pos"][p["joint_names"][1]].x - cx; return (k > 0) != (p["side"] == "L")
def off_other(p, q, cx):
    """how far the mirrored middle joint is from where the other limb of the (symmetric) model has it, mm"""
    a, b = p["pos"][p["joint_names"][1]], q["pos"][q["joint_names"][1]]; return (Vector((2 * cx - a.x, a.y, a.z)) - b).length * 1000
for name, kw in (("centred", {}), ("all at (5,3,2)", dict(origin=(5, 3, 2))), ("5 cm beside", dict(dx=0.05)), ("15 cm beside", dict(dx=0.15)), ("-15 cm beside", dict(dx=-0.15)), ("40 cm beside", dict(dx=0.4)), ("2 m beside", dict(dx=2.0))):
    for spine in (False, True):
        for kind in ("arm", "leg"):
            for sgn in (1, -1):
                try:
                    body, rig, V, lo, hi = scene(**kw); cx = (lo[0] + hi[0]) / 2
                    if spine: put(rig, V, lo, hi, "spine", 0)
                    p, note = put(rig, V, lo, hi, kind, sgn)
                    new = [q for q in A.pending_new() if q["variant"] == kind]
                    tw = mirror.twin_of(p) if p else None
                    print("RES", name, "spine" if spine else "no spine", kind, "+X" if sgn > 0 else "-X", [q["label"] for q in new], "crossed" if any(crossed(cx, q) for q in new) else "", "twin off %.0f mm" % off_other(p, tw, cx) if tw else "NO TWIN", "| note:", note, flush=True)
                except Exception as ex: traceback.print_exc(); print("RES", name, kind, "EXC", ex)
if WAIT:
    for sgn in (1, -1):
        for built in (False, True):
            body, rig, V, lo, hi = scene(); rig.data.use_mirror_x = False
            p, _ = put(rig, V, lo, hi, "arm", sgn)
            if built:
                bpy.ops.bfa_rig.adjust_apply(parents='REPLACE'); back_to_edit(); rig = bpy.context.edit_object
                p = A.parts()[0]; A.select(p["uid"])
            r = bpy.ops.bfa_rig.asset_mirror()
            q = mirror.twin_of(p); n = p["joint_names"][1]
            before = [(x["label"], x["kind"]) for x in A.parts()]
            # handles: mirror off, then on
            res = []
            for on in (False, True):
                rig.data.use_mirror_x = on
                for a, b in ((p, q), (q, p)):
                    b0 = b["pos"][n].copy(); a0 = a["pos"][n].copy(); A.move_anchor(a["uid"], n, a["pos"][n] + Vector((0.01, 0, 0.03)))
                    res.append((on, round((b["pos"][n] - b0).length, 4), round((mirror.reflect(rig, a["pos"][n]) - b["pos"][n]).length, 5)))
            bpy.ops.bfa_rig.adjust_apply(parents='REPLACE') ; ob = bpy.context.object
            print("RES mirror-later", "+X" if sgn > 0 else "-X", "built" if built else "waiting", r, before, "follow(on, moved, off)", res, "after build", [c.name for c in A.asset_colls(ob)], bpy.context.mode)
