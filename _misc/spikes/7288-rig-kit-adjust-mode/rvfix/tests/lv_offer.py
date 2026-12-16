# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live OFFER (light biped): a confident drop builds and shows "Arm.L built - Adjust". Then: does the offer steal a click or a key; what undo, redo, another
drop, a file load and a new file do to it; Ctrl+Z inside the adjust mode opened from the offer; the add-on disabled while adjusting. -- <backend> <tag>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lv_lib as L
import bpy, json
from mathutils import Vector
A = L.A
OFFER_BTN = (765, 733)          # the fixed header draws the offer after the transform settings          # the patched header draws the offer after the transform settings


def refs():
    body = bpy.data.objects["BIPED Light"]
    REF = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    return body, {s: {k: body.matrix_world @ Vector(v) for k, v in REF[s].items() if v} for s in "LR"}


def rearm():
    """the offer as the drop shows it, for the rig and the part built first"""
    rig = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    coll = next((c.name for c in rig.data.collections_all if "bfa_rigging_anchors" in c), None) if rig else None
    A.show_offer(rig.name if rig else "", coll, coll or "")
    return rig


def test():
    wm = bpy.context.window_manager
    wm.bfa_rig_kit = True
    yield L.sleep(0.8)
    body, J = refs()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    body.select_set(True); bpy.context.view_layer.objects.active = body
    yield from L.frame([body], 'FRONT', px=440, centre=(560, 400))
    empty = (250, 250)
    yield from L.drag_tile(0, L.to_win((J["L"]["elbow"] + J["L"]["wrist"]) / 2))
    yield from L.release_drop()
    rig = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    L.check("confident drop: built at once, the offer is up", rig is not None and A.offer_active() and not A.active(), offer=dict(A.OFFER))
    L.screenshot("00_offer")
    # ---- Ctrl+Z during the offer
    yield from L.mv(empty)
    yield from L.key('Z', ctrl=True)
    yield L.sleep(0.5)
    rigs = [o.name for o in bpy.data.objects if o.type == 'ARMATURE']
    L.note("after_undo_in_offer", dict(rigs=rigs, offer_active=A.offer_active(), offer=dict(A.OFFER)))
    L.screenshot("01_after_ctrl_z_in_offer")
    L.check("Ctrl+Z during the offer: the offer is gone or still points at an existing rig", (not A.offer_active()) or (A.OFFER.get("rig") in rigs), rigs=rigs, offer_active=A.offer_active())
    if A.offer_active():
        yield from L.click(OFFER_BTN)
        L.note("click_on_stale_offer", dict(adjusting=A.active(), offer=A.offer_active()))
    yield from L.key('Z', ctrl=True, shift=True)
    yield L.sleep(0.6)
    rigs = [o.name for o in bpy.data.objects if o.type == 'ARMATURE']
    L.note("after_redo", dict(rigs=rigs, offer_active=A.offer_active()))
    L.check("redo brings the rig back and does not bring the offer back", bool(rigs) and not A.offer_active(), rigs=rigs, offer=A.offer_active())
    # ---- a key during the offer: numpad 1 still changes the view? (the offer must not eat it)
    rearm(); yield L.sleep(0.9)
    yield from L.mv(empty)
    with L.override():
        bpy.ops.view3d.view_axis(type='TOP')
    yield L.sleep(0.3)
    v0 = L.view_sig()
    yield from L.key('NUMPAD_1')
    L.check("a key during the offer does its normal job (numpad 1 changed the view)", L.view_sig() != v0, offer_still=A.offer_active())
    # ---- a click in empty space during the offer: does it deselect as usual (not stolen) and end the offer?
    rearm(); yield L.sleep(0.9)
    sel0 = sorted(o.name for o in bpy.context.selected_objects)
    yield from L.click(empty)
    yield L.sleep(0.6)
    sel1 = sorted(o.name for o in bpy.context.selected_objects)
    L.check("a click in empty space during the offer does its normal job (deselect) and ends the offer", sel1 != sel0 and not A.offer_active(), before=sel0, after=sel1, offer=A.offer_active())
    body, J = refs()
    # ---- another drop during the six seconds
    rearm(); yield L.sleep(0.7)
    body.select_set(True); bpy.context.view_layer.objects.active = body
    yield from L.drag_tile(0, L.to_win((J["R"]["elbow"] + J["R"]["wrist"]) / 2))
    yield from L.release_drop()
    L.check("another drop during the offer: the new part's offer replaces it", A.offer_active() and A.OFFER.get("label", "").startswith("Arm.R"), offer=dict(A.OFFER))
    L.screenshot("02_second_drop_offer")
    # ---- the offer clicked, a handle moved, then Ctrl+Z inside that adjust session (meant to undo the handle move)
    yield from L.click(OFFER_BTN)
    yield L.sleep(0.6)
    L.check("a click on the offer opens Adjust Part", A.active() and A.ADJ.get("kind") == "part", adjusting=A.active(), kind=A.ADJ.get("kind"))
    L.screenshot("03_offer_clicked")
    if A.active():
        pi = 0; p = A.ADJ["parts"][0]
        pe = L.to_win(p["pos"]["elbow"])
        yield from L.button_drag('LEFTMOUSE', pe, (pe[0], pe[1] + 14), steps=6)
        bones0 = sorted(b.name for b in bpy.data.objects[A.ADJ["rig"]].data.bones)
        parts0 = [c.name for c in bpy.data.objects[A.ADJ["rig"]].data.collections_all if "bfa_rigging_anchors" in c]
        yield from L.mv(empty)
        yield from L.key('Z', ctrl=True)
        yield L.sleep(0.8)
        rig = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
        parts1 = [c.name for c in rig.data.collections_all if "bfa_rigging_anchors" in c] if rig else []
        L.note("ctrl_z_in_part_session", dict(adjusting=A.active(), parts_before=parts0, parts_after=parts1, moved=sorted(A.ADJ["parts"][0]["moved"]) if A.active() else None))
        L.check("Ctrl+Z inside Adjust Part (after one handle move) keeps the built part and the session", A.active() and parts1 == parts0,
                adjusting=A.active(), parts_before=parts0, parts_after=parts1)
        L.screenshot("04_after_ctrl_z_in_part_session")
        if A.active():
            # Apply on the session that outlived its part
            try:
                with L.override():
                    r_ = bpy.ops.bfa_rig.adjust_apply()
                L.note("apply_after_ctrl_z", dict(result=list(r_), adjusting=A.active()))
            except Exception as ex:
                L.note("apply_after_ctrl_z", dict(exception=repr(ex)[:300], adjusting=A.active()))
            yield L.sleep(0.5)
            L.screenshot("04b_apply_after_ctrl_z")
            if A.active():
                with L.override():
                    bpy.ops.bfa_rig.adjust_cancel()
    # ---- a file load during the adjust mode
    rig = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    if rig:
        bpy.context.view_layer.objects.active = rig
        with L.override():
            bpy.ops.bfa_rig.adjust_rig()
        yield L.sleep(0.4)
    act0 = A.active()
    bpy.ops.wm.open_mainfile(filepath=os.path.join(L.W, "blend", "mesh__biped_light.blend"))
    yield L.sleep(1.5)
    L.check("a file load during the adjust mode ends it and leaves nothing drawn", act0 and not A.active() and not A.ADJ, before=act0, after=A.active(), census=L.scene_census())
    L.screenshot("05_after_load_during_adjust")
    # ---- a new file during the offer
    A.show_offer("BIPED Light Rig", "Arm.L", "Arm.L")
    yield L.sleep(0.5)
    bpy.ops.wm.read_homefile(app_template="")
    yield L.sleep(1.0)
    L.note("after_new_file_in_offer", dict(offer_active=A.offer_active(), offer=dict(A.OFFER)))
    L.screenshot("06_new_file_during_offer")
    L.check("a new file during the offer: no offer for a rig that does not exist", (not A.offer_active()) or (A.OFFER.get("rig") in bpy.data.objects), offer_active=A.offer_active())
    yield L.sleep(5.5)
    # ---- the add-on disabled while adjusting
    bpy.ops.wm.open_mainfile(filepath=os.path.join(L.W, "blend", "five_parts_light.blend"))
    yield L.sleep(1.5)
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    bpy.context.view_layer.objects.active = rig
    with L.override():
        bpy.ops.bfa_rig.adjust_rig()
    yield L.sleep(0.5)
    L.screenshot("07_adjust_before_disable")
    L.bfa_rigging.unregister()
    yield L.sleep(1.0)
    L.screenshot("08_after_disable")
    H = bpy.types.VIEW3D_HT_header.draw_xform_template
    L.check("add-on disabled during adjust: session ended, header method is Blender's again", not A.active() and getattr(H, "__name__", "") == "draw_xform_template", header=getattr(H, "__qualname__", str(H)))
    yield from L.mv((600, 400)); yield from L.mv((640, 420))
    yield L.sleep(0.5)


L.run(test)
