# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live REGRESS: round 4's acceptance, a short set of the reviewer's own. -- <backend> <tag> <light|stand|sculpt>
  light   the kit switch swaps the shelf; a bare arm on the light biped builds at once; the second arm joins the same rig; a hand-end drop opens the adjust mode
          (round 4 built it) and Cancel changes nothing; a spine and a leg on its hip ring; posed deformation (near vertices follow, far ones stay)
  stand   an arm dropped on the socket of the torso stand builds on the socket
  sculpt  the 198k sculpt arm: time from the first hover to a found limb, and the build"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lv_lib as L
import bpy, json
import numpy as np
from mathutils import Vector
A = L.A
drop = L.drop
SUBJ = L.EXTRA[0] if L.EXTRA else "light"


def active_shelf():
    w, a = L.area3d(); r = L.region(a, 'ASSET_SHELF')
    if r is None:
        return None
    with bpy.context.temp_override(window=w, area=a, region=r):
        sh = getattr(bpy.context, "asset_shelf", None)
        return sh.bl_idname if sh else None


def co(o):
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh()
    c = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", c); ev.to_mesh_clear()
    return c.reshape(-1, 3)


def test():
    wm = bpy.context.window_manager
    yield L.sleep(0.5)
    s0 = active_shelf()
    wm.bfa_rig_kit = True
    yield L.sleep(1.2)
    s1 = active_shelf()
    L.check("the kit switch puts the kit's shelf in the 3D View", s1 == "VIEW3D_AST_bfa_rig_parts" and s0 != s1, before=s0, after=s1)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    if SUBJ == "light":
        body = bpy.data.objects["BIPED Light"]
        REF = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
        J = {s: {k: body.matrix_world @ Vector(v) for k, v in REF[s].items() if v} for s in "LR"}
        body.select_set(True); bpy.context.view_layer.objects.active = body
        yield from L.frame([body], 'FRONT', px=440, centre=(560, 400))
        yield from L.drag_tile(0, L.to_win((J["L"]["elbow"] + J["L"]["wrist"]) / 2))
        yield from L.release_drop()
        rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
        L.check("a bare arm builds at once and binds the mesh", len(rigs) == 1 and any(m.type == 'ARMATURE' for m in body.modifiers) and not A.active(), rigs=[r.name for r in rigs])
        rig = rigs[0] if rigs else None
        body.select_set(True); bpy.context.view_layer.objects.active = body
        yield from L.drag_tile(0, L.to_win((J["R"]["elbow"] + J["R"]["wrist"]) / 2))
        yield from L.release_drop()
        rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
        parts = sorted(c.name for c in rigs[0].data.collections_all if "bfa_rigging_anchors" in c) if rigs else []
        L.check("the second arm joins the same rig", len(rigs) == 1 and parts == ["Arm.L", "Arm.R"], rigs=[r.name for r in rigs], parts=parts)
        L.screenshot("01_two_arms")
        census = L.scene_census(); bones0 = len(rigs[0].data.bones)
        body.select_set(True); bpy.context.view_layer.objects.active = body
        tip = J["L"]["wrist"].lerp(J["L"]["hand_tip"], 0.7)
        yield from L.drag_tile(0, L.to_win(tip))
        yield from L.release_drop()
        L.check("a hand-end drop opens the adjust mode (round 4 built at once)", A.active() and A.ADJ.get("kind") == "drop", adjusting=A.active(), guess=A.ADJ.get("guess_text"))
        L.screenshot("02_hand_end_adjust")
        with L.override():
            bpy.ops.bfa_rig.adjust_cancel()
        yield L.sleep(0.4)
        cz = lambda c: {k: v for k, v in c.items() if k not in ("offer", "adjust")}
        L.check("Cancel leaves the scene as it was", not A.active() and cz(L.scene_census()) == cz(census) and len(rigs[0].data.bones) == bones0, census=L.scene_census(), bones=(bones0, len(rigs[0].data.bones)))
        # spine, then a leg on the spine's hip ring
        sp = body.matrix_world @ Vector((0, 0, 1.15))
        body.select_set(True); bpy.context.view_layer.objects.active = body
        yield from L.drag_tile(2, L.to_win(sp))
        yield from L.release_drop()
        parts = sorted(c.name for c in rigs[0].data.collections_all if "bfa_rigging_anchors" in c)
        L.check("a spine drop builds the spine into the rig", "Spine" in parts, parts=parts, adjusting=A.active())
        if A.active():
            with L.override():
                bpy.ops.bfa_rig.adjust_apply()
            yield L.sleep(1.0)
        socks = {s["bone"]: s for s in drop.find_sockets(bpy.context.scene, "leg_root")}
        if "SOCK-hip.L" in socks:
            body.select_set(True); bpy.context.view_layer.objects.active = body
            yield from L.drag_tile(1, L.to_win(socks["SOCK-hip.L"]["pos"]))
            yield from L.release_drop()
            if A.active():
                L.note("leg_on_ring_opened_adjust", A.ADJ.get("guess_text"))
                with L.override():
                    bpy.ops.bfa_rig.adjust_apply()
                yield L.sleep(1.0)
        parts = sorted(c.name for c in rigs[0].data.collections_all if "bfa_rigging_anchors" in c)
        L.check("a leg on the hip ring joins the rig", "Leg.L" in parts, parts=parts)
        L.screenshot("03_spine_leg")
        # posed deformation
        rig = rigs[0]
        bpy.context.view_layer.objects.active = rig
        with L.override():
            bpy.ops.object.mode_set(mode='POSE')
        rig.pose.bones["ik_hand.L"]["ik"] = 0.0
        c0 = co(body)
        pb = rig.pose.bones["fk_forearm.L"]; pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0.8, 0, 0)
        bpy.context.view_layer.update()
        c1 = co(body)
        d = np.linalg.norm(c1 - c0, axis=1) * 1000
        wl = rig.matrix_world.inverted() @ body.matrix_world
        P = np.array([tuple(body.matrix_world @ Vector(p)) for p in c0])
        far = c0[:, 0] < -0.05                       # the character's right half (local -X): must not move
        hand = np.linalg.norm(P - np.array(J["L"]["hand_tip"]), axis=1) < 0.08
        L.check("posed forearm: the left hand follows, the right half of the body stays", float(d[hand].min()) > 20 and float(d[far].max()) < 1.0, hand_min_mm=round(float(d[hand].min()), 1), right_half_max_mm=round(float(d[far].max()), 2))
        yield L.sleep(0.3)
        L.screenshot("04_posed")
        with L.override():
            bpy.ops.object.mode_set(mode='OBJECT')
    elif SUBJ == "stand":
        socks = drop.find_sockets(bpy.context.scene, "limb_root")
        meshes = [o for o in bpy.data.objects if o.type == 'MESH']
        yield from L.frame(meshes, 'FRONT', px=420, centre=(560, 400))
        L.check("the stand has a socket", bool(socks), sockets=[s["bone"] for s in socks])
        yield from L.drag_tile(0, L.to_win(socks[0]["pos"]))
        yield L.sleep(0.4)
        st = drop._preview["state"]
        L.note("mid_drag", dict(kind=st.get("kind"), socket=st.get("socket_index"), guess=(st.get("guess") or {}).get("kind")))
        yield from L.release_drop()
        rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
        built = [c.name for r in rigs for c in r.data.collections_all if "bfa_rigging_anchors" in c]
        L.check("an arm dropped on the socket builds on it at once", bool(built) and not A.active(), built=built, adjusting=A.active())
        L.screenshot("01_socket_arm")
    else:
        body = bpy.data.objects["Mirrored skin modifier mesh.001__0.001"]      # the 198k sculpt (the 3k arm is "mesh__0.001")
        body.select_set(True); bpy.context.view_layer.objects.active = body
        L.note("verts", len(body.data.vertices))
        yield from L.frame([body], 'FRONT', px=320, centre=(560, 400))
        n = len(body.data.vertices); c_ = np.empty(n * 3, np.float32); body.data.vertices.foreach_get("co", c_); c_ = c_.reshape(n, 3)
        ctr = c_.mean(axis=0); i = int(np.argmin(np.linalg.norm(c_ - ctr, axis=1)))
        aim = body.matrix_world @ Vector(c_[i])          # a surface point near the middle of the arm
        p = L.to_win(aim)
        t0 = L.perf()
        yield from L.drag_tile(0, p)
        t_hover = L.perf()
        yield L.until(lambda: drop._preview["state"].get("kind") in ("ok", "doubtful") and drop._preview["state"].get("tube"), 30.0)
        L.note("hover_to_found_s", round(L.perf() - t_hover, 2))
        L.note("drag_start_to_found_s", round(L.perf() - t0, 2))
        st = drop._preview["state"]
        t = st.get("tube") or {}
        L.note("state", dict(kind=st.get("kind"), guess=(st.get("guess") or {}).get("kind"), needs_adjust=st.get("needs_adjust"), ms_per_search=t.get("ms")))
        L.screenshot("01_sculpt_hover")
        tb = L.perf()
        yield from L.release_drop(40.0)
        if A.active():
            with L.override():
                bpy.ops.bfa_rig.adjust_apply()
            yield L.sleep(1.0)
        rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
        L.note("release_to_built_s", round(L.perf() - tb, 2))
        L.check("the 198k sculpt arm gets an arm (found while hovering, built on release)", bool(rigs) and st.get("kind") == "ok", rigs=[r.name for r in rigs])
        L.screenshot("02_sculpt_built")


L.run(test)
