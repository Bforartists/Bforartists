# SPDX-License-Identifier: GPL-2.0-or-later
"""E1 + E2 (live, #7382): Add > Armature > Armature Assets by menu clicks, shelf visible in Armature Edit Mode, drag the Arm onto the light biped, build, back in Edit Mode with
the new bones selected and the starter bone gone; one Ctrl+Z takes the whole asset out and leaves Edit Mode intact; Ctrl+Shift+Z; then pose it. -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_e as E
import bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A, entry

def state_of(body):
    return dict(mode=bpy.context.mode, objects=sorted(o.name for o in bpy.data.objects), mods=[m.type for m in body.modifiers], groups=len(body.vertex_groups),
                parent=body.parent.name if body.parent else None,
                bones=sorted(b.name for b in bpy.context.object.data.edit_bones) if bpy.context.mode == 'EDIT_ARMATURE' else None,
                colls=sorted(c.name for c in bpy.context.object.data.collections_all) if bpy.context.object is not None and bpy.context.object.type == 'ARMATURE' else None)

def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    body = bpy.data.objects["BIPED Light"]
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}
    yield from L.frame_on([body], 'FRONT', height_px=430)
    L.screenshot("00_object_mode")
    L.check("object mode: the built-in object shelf is the active one", L.active_shelf() == "VIEW3D_AST_object", shelf=L.active_shelf())
    yield from E.add_armature_assets()
    yield L.sleep(0.8)
    rig = bpy.context.object
    L.check("menu clicks: a new armature in Armature Edit Mode with one starter bone", bpy.context.mode == 'EDIT_ARMATURE' and [b.name for b in rig.data.edit_bones] == ["Bone"], mode=bpy.context.mode)
    L.check("the armature asset shelf is visible and active", L.active_shelf() == "VIEW3D_AST_bfa_rig_parts", shelf=L.active_shelf(), regions=L.regions_info().get("ASSET_SHELF"))
    L.OUT["regions_edit"] = L.regions_info()
    L.screenshot("01_edit_mode_shelf")
    before = state_of(body)
    forearm = L.view_to_window((J["elbow"] + J["wrist"]) / 2)
    yield from L.drag_part("arm", forearm)
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.6)
    st = L.state()
    L.check("mid-drag: a limb was found, still in Edit Mode", st.get("kind") == "ok" and bpy.context.mode == 'EDIT_ARMATURE', kind=st.get("kind"), guess=(st.get("guess") or {}).get("kind"), mode=bpy.context.mode)
    L.screenshot("02_mid_drag")
    L.OUT["silhouette"] = list(drop.SIL_LOG)
    yield from L.release_at(forearm)
    yield L.sleep(1.0)
    rig = bpy.context.object
    after = state_of(body)
    L.check("built into the edited armature, back in Edit Mode, starter gone", after["mode"] == 'EDIT_ARMATURE' and after["bones"] and "Bone" not in after["bones"] and len([o for o in bpy.data.objects if o.type == 'ARMATURE']) == 1,
            mode=after["mode"], bones=len(after["bones"] or []), armatures=[o.name for o in bpy.data.objects if o.type == 'ARMATURE'])
    sel = [b.name for b in rig.data.edit_bones if b.select]
    from bfa_rigging import build as B
    left = sorted(set(after["bones"]) - set(sel))
    L.check("the new bones are selected (only the hidden weight hold bone is not one of them)", sel and set(left) <= {B.HOLD}, selected=len(sel), bones=len(after["bones"]), unselected=left)
    L.check("the offer is up in the tool settings bar", A.offer_active(), offer=bool(A.OFFER))
    L.screenshot("03_built")
    L.OUT["after_build"] = dict(mods=after["mods"], groups=after["groups"], parent=after["parent"])
    # --- E2: one Ctrl+Z
    L.send('MOUSEMOVE', 'NOTHING', 700, 500); yield L.sleep(0.2)
    yield from E.key('Z', 700, 500, ctrl=True)
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]
    u = state_of(body)
    L.OUT["after_undo"] = u
    L.check("E2: one Ctrl+Z takes the whole asset out, Edit Mode intact", u["mode"] == 'EDIT_ARMATURE' and u["bones"] == before["bones"] and u["mods"] == before["mods"] and u["groups"] == before["groups"] and u["parent"] == before["parent"] and u["colls"] == before["colls"],
            before=before, after=u)
    L.screenshot("04_undone")
    yield from E.key('Z', 700, 500, ctrl=True, shift=True)
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]
    r = state_of(body)
    L.check("redo brings it back", r["mode"] == 'EDIT_ARMATURE' and r["bones"] == after["bones"] and r["mods"] == after["mods"] and r["groups"] == after["groups"], mode=r["mode"], bones=len(r["bones"] or []), mods=r["mods"], groups=r["groups"])
    L.screenshot("05_redone")
    # --- pose it
    rig = bpy.context.object
    bpy.ops.object.mode_set(mode='POSE')
    body = bpy.data.objects["BIPED Light"]
    ik = rig.pose.bones["ik_hand.L"]
    dg = bpy.context.evaluated_depsgraph_get()
    co0 = [v.co.copy() for v in body.evaluated_get(dg).data.vertices]
    from mathutils import Matrix
    bpy.context.view_layer.update()
    M0 = ik.matrix.copy()
    ik.matrix = Matrix.Translation((-0.2, 0.0, -0.25)) @ M0
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    co1 = [v.co.copy() for v in body.evaluated_get(dg).data.vertices]
    move = max((a - b).length for a, b in zip(co0, co1)) if len(co0) == len(co1) else -1
    L.check("posing the IK hand moves the mesh", move > 0.05, max_vertex_move_m=round(move, 3))
    yield L.sleep(0.8)
    L.screenshot("06_posed")

L.run(test)
