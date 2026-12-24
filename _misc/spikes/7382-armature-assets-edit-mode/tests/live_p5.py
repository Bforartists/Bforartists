# SPDX-License-Identifier: GPL-2.0-or-later
"""P5 (live): the left leg cut from the Rigify test rig (48 bones, 50 constraints, 21 drivers, 17 custom shapes), made a part in Part Edit, dropped on the light biped's left leg.
What survives the cut and the refit is counted. -- <backend> <tag>"""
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
from bfa_rigging import drop, adjust as A, partedit as P, contract as C, limb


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
    yield from L.frame_on([body, bpy.data.objects["GEO-body_female_stylized"]], 'FRONT', height_px=330, centre_px=(520, 420))
    yield from LP.settle_view()
    L.screenshot("00_ready")
    ok = yield from LP.drag_named_part("Rigify leg", L.view_to_window((J["hip"] + J["knee"]) / 2))
    L.check("the Rigify leg tile was dragged from the shelf", ok, tile=L.OUT.get("tile_index"))
    L.check("the contract's kind leg gives the leg finder presets (knee rule)", limb.is_leg("rigify_leg") and limb.FINDERS["rigify_leg"]["kind"] == "limb", preset=limb.preset_of("rigify_leg"))
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 4.0)
    yield L.sleep(0.6)
    st = L.state()
    g = st.get("guess") or {}
    L.OUT["mid_drag"] = dict(kind=st.get("kind"), guess=g.get("kind"), needs_adjust=st.get("needs_adjust"), reason=st.get("reason"))
    L.screenshot("01_mid_drag")
    L.check("mid-drag: the leg is found on the mesh", st.get("kind") == "ok", **L.OUT["mid_drag"])
    yield from L.release_and_wait()
    yield L.sleep(1.0)
    how = yield from LP.build_released("p5")
    yield L.sleep(0.8)
    L.screenshot("02_built")
    rig = next((o for o in bpy.data.objects if o.type == 'ARMATURE' and o.data.get("bfa_rigging_kit")), None)
    pc = next(c for c in rig.data.collections_all if c.get("bfa_rigging_builder") == "armature")
    nm = json.loads(pc["bfa_rigging_namemap"])
    L.check("leg built into a new rig: 48 bones (+ the hold bone of the weights), 50 constraints (5 kept muted: they point outside the cut), 11 drivers (the 10 that drove outside targets cannot), 17 shapes", len(rig.data.bones) in (48, 49) and sum(len(p.constraints) for p in rig.pose.bones) == 50 and len(rig.animation_data.drivers) == 11 and
            sum(1 for p in rig.pose.bones if p.custom_shape) == 17, bones=len(rig.data.bones), cons=sum(len(p.constraints) for p in rig.pose.bones), drivers=len(rig.animation_data.drivers), how=how)
    thigh = rig.matrix_world @ Vector(rig.data.bones[nm["DEF-thigh.L"]].head_local)
    knee = rig.matrix_world @ Vector(rig.data.bones[nm["DEF-thigh.L.001"]].tail_local)
    L.OUT["hip_to_ref_mm"] = round((thigh - J["hip"]).length * 1000, 1)
    L.OUT["knee_to_ref_mm"] = round((knee - J["knee"]).length * 1000, 1)
    L.check("hip and knee near the reference of the body (within 60 mm: the finder's guess)", L.OUT["hip_to_ref_mm"] < 60 and L.OUT["knee_to_ref_mm"] < 60, hip=L.OUT["hip_to_ref_mm"], knee=L.OUT["knee_to_ref_mm"])
    # pose the FK thigh
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    fk = rig.pose.bones[nm["thigh_fk.L"]]
    fk.rotation_mode = 'XYZ'
    d0 = Vector(rig.matrix_world @ rig.pose.bones[nm["DEF-shin.L"]].head)
    sw = rig.pose.bones[nm["thigh_parent.L"]]
    L.OUT["switch_props"] = {k: sw[k] for k in sw.keys() if not k.startswith("_")}
    for k in ("IK_FK",):
        if k in sw:
            sw[k] = 1.0
    fk.rotation_euler = (0.6, 0.0, 0.0)
    rig.update_tag(); bpy.context.view_layer.update()
    d1 = Vector(rig.matrix_world @ rig.pose.bones[nm["DEF-shin.L"]].head)
    L.OUT["fk_pose_moved_mm"] = round((d1 - d0).length * 1000, 1)
    L.check("posing the cut rig's FK thigh moves the deform shin (the copied constraints and drivers work in the new rig)", (d1 - d0).length > 0.02, moved_mm=L.OUT["fk_pose_moved_mm"])
    L.screenshot("03_posed")
    fk.rotation_euler = (0, 0, 0)
    bpy.ops.object.mode_set(mode='OBJECT')
    L.OUT["external_refs"] = None

L.run(test, limit=170.0)
