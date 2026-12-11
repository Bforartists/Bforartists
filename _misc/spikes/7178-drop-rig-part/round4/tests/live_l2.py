# SPDX-License-Identifier: GPL-2.0-or-later
"""L2: drag the part from the shelf onto the right shoulder socket of the torso stand, release, check what was built."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]; rig = bpy.data.objects["Arm"]
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    MB = body.matrix_world
    JR = {k: MB @ Vector(v) for k, v in ref["R"].items() if v}
    sock = [s for s in drop.find_sockets(bpy.context.scene, "limb_root,digit_root") if s["bone"] == "spine_3"][0]
    yield from L.frame_on([body], 'FRONT')
    L.OUT["shelf"] = L.active_shelf()
    p_ready = L.screenshot("00_ready")
    pt = L.view_to_window(sock["pos"])
    L.OUT["socket_px"] = pt
    L.check("socket inside the viewport", pt is not None and 140 < pt[0] < 850 and 160 < pt[1] < 720, px=pt)
    p0 = L.shelf_item_pos(0)
    L.OUT["item_px"] = p0
    nb0 = len(rig.data.bones)
    obj0 = sorted(o.name for o in bpy.context.scene.objects)
    yield from L.drag_to(p0, pt, steps=14)
    L.check("drop operator invoked", len(drop.INVOKES) == 1, invokes=drop.INVOKES)
    st = drop._preview["state"]
    L.OUT["state_mid_drag"] = dict(kind=st.get("kind"), socket_index=st.get("socket_index"), reason=st.get("reason"))
    p_mid = L.screenshot("01_mid_drag")
    g0, g1 = L.green_count(p_ready), L.green_count(p_mid)
    c0, c1 = L.cyan_count(p_ready), L.cyan_count(p_mid)
    L.check("mid-drag screenshot shows the preview (green rings/ghost, hot socket cyan)", g1 - g0 > 30 and c1 - c0 > 5, green_ready=g0, green_mid=g1, cyan_ready=c0, cyan_mid=c1)
    yield from L.release_at(pt)
    yield L.sleep(1.0)
    L.screenshot("02_after_release")
    rig = bpy.data.objects["Arm"]
    new = sorted(set(rig.data.bones.keys()) - set([]))
    L.check("bones were added", len(rig.data.bones) > nb0, before=nb0, after=len(rig.data.bones))
    suf = [b for b in rig.data.bones.keys() if b.startswith("DEF-upper_arm")]
    L.OUT["upper_arm_bones"] = suf
    M = rig.matrix_world
    errs = {}
    for b in suf:
        if b.endswith(".L") or "twist" in b:
            continue
        s = b[len("DEF-upper_arm"):]
        try:
            errs[s] = {k: round((M @ rig.data.bones[n + s].head_local - JR[k]).length * 1000, 1) for k, n in zip(("shoulder", "elbow", "wrist"), ("DEF-upper_arm", "DEF-forearm", "DEF-hand"))}
        except KeyError as ex:
            errs[s] = repr(ex)
    L.OUT["joint_err_mm"] = errs
    L.check("part asset object not in scene", not [o for o in bpy.context.scene.objects if o.name.startswith("Part")], objects=sorted(o.name for o in bpy.context.scene.objects))
    L.check("no draw handler left", not drop._session_handles, handles=len(drop._session_handles))
    nb1 = len(rig.data.bones)
    with L.override('WINDOW'):
        bpy.ops.ed.undo()
    yield L.sleep(0.5)
    rig = bpy.data.objects["Arm"]
    L.check("one undo removes the arm", len(rig.data.bones) == nb0, bones=len(rig.data.bones), before=nb0, built=nb1)
    L.screenshot("03_after_undo")


L.run(test)
