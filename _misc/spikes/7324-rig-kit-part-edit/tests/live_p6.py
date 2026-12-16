# SPDX-License-Identifier: GPL-2.0-or-later
"""P6 (live): a two-socket part. The simple torso (two shoulder sockets, made in Part Edit) is dropped on the light biped; the Hand arm is dropped on the sockets (left and right); the arms
hang from the sockets: turning the chest carries them. -- <backend> <tag>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_p as LP
import bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A, partedit as P, contract as C


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    LP.register_user_library()
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]
    R = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in R["L"].items() if v}
    L.set_selected([body])
    yield from L.frame_on([body], 'FRONT', height_px=450, centre_px=(500, 400))
    yield from LP.settle_view()
    L.screenshot("00_ready")
    tgt = L.view_to_window(body.matrix_world @ Vector((0.0, 0.0, 1.18)))
    L.log("TARGET px", tgt, "regions", L.regions_info())
    ok = yield from LP.drag_named_part("Torso simple", tgt)
    L.check("the Torso simple tile was dragged from the shelf", ok, tile=L.OUT.get("tile_index"))
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 4.0)
    yield L.sleep(0.6)
    st = L.state()
    g = st.get("guess") or {}
    L.screenshot("01_mid_drag")
    L.check("mid-drag: the trunk finder found the torso", st.get("kind") == "ok", kind=st.get("kind"), guess=g.get("kind"), reason=st.get("reason"))
    yield from L.release_and_wait()
    yield L.sleep(1.0)
    how = yield from LP.build_released("p6a")
    yield L.sleep(0.8)
    L.screenshot("02_torso_built")
    rig = next((o for o in bpy.data.objects if o.type == 'ARMATURE' and o.data.get("bfa_rigging_kit")), None)
    L.check("the torso is built with its two sockets", rig is not None and sum(1 for b in rig.data.bones if "bfa_rig_socket" in b) == 2, how=how, sockets=[b.name for b in rig.data.bones if "bfa_rig_socket" in b] if rig else None)
    socks = drop.find_sockets(bpy.context.scene, "limb_root")
    L.OUT["sockets"] = [(s["label"], s["side"], [round(x, 3) for x in s["pos"]]) for s in socks]
    L.set_selected([body])
    arms = {}
    for s in sorted(socks, key=lambda x: x["side"]):
        px = L.view_to_window(s["pos"])
        ok = yield from LP.drag_named_part("Hand arm", px)
        yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
        yield L.sleep(0.6)
        st = L.state()
        L.screenshot("03_arm_on_socket_%s" % s["side"])
        L.check("arm over the %s socket: the socket is the target" % s["side"], st.get("kind") == "ok" and st.get("socket_index") is not None, kind=st.get("kind"), socket=st.get("socket_index"))
        yield from L.release_and_wait()
        yield L.sleep(1.0)
        yield from LP.build_released("p6_arm_%s" % s["side"])
        yield L.sleep(0.6)
        L.set_selected([body])
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.data.get("bfa_rigging_kit"))
    parts = sorted(c.name for c in rig.data.collections_all if c.get("bfa_rigging_builder") == "armature")
    L.OUT["parts"] = parts
    L.check("torso and two arms in one rig (Torso, Hand arm.L, Hand arm.R)", parts == ["Hand arm.L", "Hand arm.R", "Torso"], parts=parts)
    L.screenshot("04_two_arms_built")
    l_roots = [b for b in rig.data.bones if b.parent is not None and "SOCK" not in b.name and b.parent.name.startswith("shoulder_sock")]
    L.check("the arms' root bones hang from the torso's socket bones", len(l_roots) >= 2, roots=[(b.name, b.parent.name) for b in l_roots][:6])
    # turn the chest: an arm bone moves with it
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    arm_b = next(b for b in rig.data.bones if b.name.startswith("fk_upper") and b.name.endswith(".L"))
    h0 = Vector(rig.matrix_world @ pb[arm_b.name].head)
    chest = pb["chest"]
    chest.rotation_mode = 'XYZ'
    chest.rotation_euler = (0.0, 0.5, 0.0)
    rig.update_tag(); bpy.context.view_layer.update()
    h1 = Vector(rig.matrix_world @ pb[arm_b.name].tail)
    t0 = Vector(rig.matrix_world @ rig.data.bones[arm_b.name].tail_local)
    L.check("turning the chest carries the arm", (h1 - t0).length > 0.02, moved_mm=round((h1 - t0).length * 1000, 1))
    L.screenshot("05_chest_turned")
    chest.rotation_euler = (0, 0, 0)
    bpy.ops.object.mode_set(mode='OBJECT')

L.run(test, limit=175.0)
