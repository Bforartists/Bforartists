# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, sockets: a waiting spine's socket is moved, a limb dropped on it, the socket moved again. Was: drops on +X and -X, with and without a waiting spine, the model beside the armature's middle or all of it away from the world origin; Mirror to Other Side afterwards, handles, built."""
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

for first in (False, True):
    body, rig, V, lo, hi = scene(); put(rig, V, lo, hi, "spine", 0); sp = A.current(); k = "sock_hip_L"
    if first: A.move_anchor(sp["uid"], k, sp["pos"][k] + Vector((0.02, 0, 0.03)))
    p, note = put(rig, V, lo, hi, "leg", 1); r = p["joint_names"][0]; A.move_anchor(p["uid"], r, sp["pos"][k]) if not first else None
    if first:          # as a release in the hot zone places it
        p["pos"][r] = sp["pos"][k].copy(); p["pos0"][r] = sp["pos"][k].copy(); A.compute_links()
    else:
        p["pos0"][r] = sp["pos"][k].copy(); p["pos"][r] = sp["pos"][k].copy(); A.compute_links()
    A.move_anchor(sp["uid"], k, sp["pos"][k] + Vector((0, 0, 0.05)))
    print("RES socket moved first" if first else "RES socket untouched", "leg root off its socket after the next move: %.0f mm" % ((p["pos"][r] - sp["pos"][k]).length * 1000))
