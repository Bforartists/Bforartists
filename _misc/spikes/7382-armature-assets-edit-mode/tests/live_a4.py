# SPDX-License-Identifier: GPL-2.0-or-later
"""A4 (live): a clean arm. Drag Arm onto the light biped's left arm: a confident drop builds at once and the header offers "Arm.L built - Adjust" for about six seconds.
-- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy, time
from mathutils import Vector
from bfa_rigging import drop, adjust as A

def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}
    L.set_selected([body])
    yield from L.frame_on([body], 'FRONT', height_px=430)
    L.OUT["regions"] = L.regions_info()
    L.screenshot("00_ready")
    forearm = L.view_to_window((J["elbow"] + J["wrist"]) / 2)
    L.OUT["forearm_px"] = forearm
    yield from L.drag_part("arm", forearm)
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.5)
    st = L.state()
    g = st.get("guess") or {}
    L.OUT["mid_drag"] = dict(kind=st.get("kind"), guess=g.get("kind"), text=g.get("text"), confident=g.get("confident"), needs_adjust=st.get("needs_adjust"))
    L.screenshot("01_mid_drag")
    L.check("mid-drag: a confident mesh guess (no adjust needed)", st.get("kind") == "ok" and g.get("kind") == "mesh" and not st.get("needs_adjust"), **L.OUT["mid_drag"])
    yield from L.release_and_wait()
    yield L.sleep(0.6)
    rig = bpy.data.objects.get("BIPED Light Rig")
    L.check("the confident drop built at once", rig is not None and not A.active(), rig=bool(rig), adjusting=A.active())
    L.check("the offer is up", A.offer_active(), offer=dict(A.OFFER) if A.OFFER else None)
    L.screenshot("02_offer")
    t0 = time.perf_counter()
    yield L.until(lambda: not A.OFFER, 9.0)
    L.OUT["offer_seconds"] = round(time.perf_counter() - t0 + 0.6, 1)
    yield L.sleep(0.4)
    L.screenshot("03_offer_gone")
    L.check("the offer went away by itself (about 6 s)", not A.OFFER and 4.0 <= L.OUT["offer_seconds"] <= 8.5, seconds=L.OUT["offer_seconds"])
    yield from adjust_part2()



def adjust_part2():
    """second run: the offer is clicked, the handles appear, the view is orbited, an anchor is dragged, Apply rebuilds in place"""
    wm = bpy.context.window_manager
    body = bpy.data.objects["BIPED Light"]
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    JR = {k: body.matrix_world @ Vector((-v[0], v[1], v[2])) for k, v in ref["L"].items() if v}      # the other arm (the character's right)
    L.set_selected([body])
    forearm = L.view_to_window((JR["elbow"] + JR["wrist"]) / 2)
    yield from L.drag_part("arm", forearm)
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.4)
    yield from L.release_and_wait()
    yield L.sleep(0.8)
    L.check("run 2: built and the offer is up", A.offer_active(), offer=bool(A.OFFER))
    rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    L.OUT["arms"] = [c.name for c in rig.data.collections_all if "bfa_rigging_anchors" in c]
    yield L.sleep(0.3)
    L.screenshot("10_offer_run2")
    # click the Adjust button of the offer (header, centre)
    bx, by = L.OFFER_BTN
    L.send('MOUSEMOVE', 'NOTHING', bx, by); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', bx, by); yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'RELEASE', bx, by); yield L.sleep(0.8)
    L.check("the click on the header offer opened the adjust mode", A.active() and A.ADJ.get("kind") == "part", active=A.active(), kind=A.ADJ.get("kind"), title=A.ADJ.get("title"))
    yield L.sleep(0.5)
    L.screenshot("11_adjust_open")
    w, a = L.area3d(); r = L.region(a, 'WINDOW'); rv = r.data
    from bfa_rigging import placement
    # --- navigation with the mouse during adjust. The Bforartists keymap: middle mouse = pan, right mouse drag = rotate (status bar: "Pan View", "Rotate View")
    cx, cy = 560, 520
    loc0, q0 = rv.view_location.copy(), rv.view_rotation.copy()
    L.send('MOUSEMOVE', 'NOTHING', cx, cy); yield L.sleep(0.2)
    L.send('MIDDLEMOUSE', 'PRESS', cx, cy); yield L.sleep(0.1)
    for k in range(1, 11):
        L.send('MOUSEMOVE', 'NOTHING', cx + 12 * k, cy - 6 * k); yield L.sleep(0.05)
    L.send('MIDDLEMOUSE', 'RELEASE', cx + 120, cy - 60); yield L.sleep(0.6)
    pan = (rv.view_location - loc0).length
    L.OUT["middle_mouse_pan_m"] = round(pan, 3)
    L.check("middle-mouse drag moves the view (pan in this keymap) while adjusting", pan > 0.01 and A.active(), pan_m=round(pan, 3), adjusting=A.active())
    L.screenshot("12a_panned_mmb")
    q0 = rv.view_rotation.copy()
    L.send('MOUSEMOVE', 'NOTHING', cx, cy); yield L.sleep(0.2)
    L.send('RIGHTMOUSE', 'PRESS', cx, cy); yield L.sleep(0.1)
    for k in range(1, 11):
        L.send('MOUSEMOVE', 'NOTHING', cx + 10 * k, cy - 8 * k); yield L.sleep(0.05)
    L.send('RIGHTMOUSE', 'RELEASE', cx + 100, cy - 80); yield L.sleep(0.6)
    ang_rmb = q0.rotation_difference(rv.view_rotation).angle
    L.OUT["right_mouse_orbit_deg"] = round(ang_rmb * 57.2958, 1)
    L.check("right-mouse drag orbits the view (rotate in this keymap) while adjusting", ang_rmb > 0.05 and A.active(), degrees=L.OUT["right_mouse_orbit_deg"], adjusting=A.active())
    L.screenshot("12b_orbited_rmb")
    # ctrl+middle mouse is the other orbit gesture of the Blender keymap; Alt+middle is "emulate 3 button mouse": try the orbit with the middle mouse and Alt held
    q0 = rv.view_rotation.copy()
    L.send('MIDDLEMOUSE', 'PRESS', cx, cy, alt=True); yield L.sleep(0.1)
    for k in range(1, 11):
        L.send('MOUSEMOVE', 'NOTHING', cx + 10 * k, cy + 8 * k, alt=True); yield L.sleep(0.05)
    L.send('MIDDLEMOUSE', 'RELEASE', cx + 100, cy + 80, alt=True); yield L.sleep(0.6)
    L.OUT["alt_middle_orbit_deg"] = round(q0.rotation_difference(rv.view_rotation).angle * 57.2958, 1)
    L.log("alt+middle orbit degrees", L.OUT["alt_middle_orbit_deg"])
    # --- numpad: 3 = right view, then 1 = front view
    q1 = rv.view_rotation.copy()
    L.send('NUMPAD_3', 'PRESS', cx, cy); yield L.sleep(0.1); L.send('NUMPAD_3', 'RELEASE', cx, cy); yield L.sleep(0.7)
    q2 = rv.view_rotation.copy()
    L.screenshot("13_numpad3_right")
    L.send('NUMPAD_1', 'PRESS', cx, cy); yield L.sleep(0.1); L.send('NUMPAD_1', 'RELEASE', cx, cy); yield L.sleep(0.7)
    q3 = rv.view_rotation.copy()
    L.OUT["numpad_deg"] = [round(q1.rotation_difference(q2).angle * 57.2958, 1), round(q2.rotation_difference(q3).angle * 57.2958, 1)]
    L.check("numpad 3 and 1 change the view while adjusting", q1.rotation_difference(q2).angle > 0.05 and q2.rotation_difference(q3).angle > 0.05 and A.active(), degrees=L.OUT["numpad_deg"])
    L.screenshot("14_numpad1_front")
    yield L.sleep(0.3)
    # --- drag the elbow handle. The handle is first put 80 mm off the arm in depth, so that a snap (to the middle of the thickness) is told from a free move (depth kept)
    part = A.ADJ["parts"][0]
    pre = part["pos"]["elbow"].copy()
    A.move_anchor(0, "elbow", pre + Vector((0.0, 0.08, 0.0)))
    part["moved"].discard("elbow")
    e0 = part["pos"]["elbow"].copy()
    L.OUT["elbow_start_depth_off_mm"] = 80
    yield L.sleep(0.3)
    px = L.view_to_window(e0)
    L.OUT["elbow_px"] = px
    L.send('MOUSEMOVE', 'NOTHING', px[0] + 2, px[1] + 2); yield L.sleep(0.3)
    L.send('MOUSEMOVE', 'NOTHING', *px); yield L.sleep(0.3)
    L.check("the handle highlights under the mouse", A.ADJ.get("hot") is not None, hot=A.ADJ.get("hot"))
    L.screenshot("15_handle_hot")
    L.send('LEFTMOUSE', 'PRESS', *px); yield L.sleep(0.2)
    tgt = (px[0] - 24, px[1] + 1)
    for k in range(1, 9):
        L.send('MOUSEMOVE', 'NOTHING', px[0] + (tgt[0] - px[0]) * k / 8, px[1] + (tgt[1] - px[1]) * k / 8); yield L.sleep(0.07)
    yield L.sleep(0.2)
    L.screenshot("16_dragging")
    L.send('LEFTMOUSE', 'RELEASE', *tgt); yield L.sleep(0.5)
    e1 = part["pos"]["elbow"].copy()
    o_, d_ = drop.RegionView(r, rv).ray_at((tgt[0] - r.x, tgt[1] - r.y))
    dg = bpy.context.evaluated_depsgraph_get()
    c_, en_, ex_, th_, ob_, ok_ = placement.thickness_centre(dg, o_, d_, 1e4, target=body)
    L.OUT["drag"] = dict(moved=sorted(part["moved"]), e0=[round(x, 3) for x in e0], e1=[round(x, 3) for x in e1], mouse_ray_centre=[round(x, 3) for x in c_] if c_ is not None else None,
                         dist_to_centre_mm=round((e1 - c_).length * 1000, 2) if c_ is not None else None, last=A.ADJ.get("last_drag"))
    L.check("dragging the elbow handle snapped it to the middle of the arm under the mouse (it started 80 mm off in depth)", "elbow" in part["moved"] and c_ is not None and (e1 - c_).length < 0.008 and abs(e1.y - c_.y) < 0.003, **L.OUT["drag"])
    L.screenshot("17_dragged")
    # --- a modifier key moves the handle freely in the view plane (depth kept); another constrains it along the limb. Each is tried; the handle is put 80 mm off in depth first
    L.OUT["modifier_drags"] = {}
    for mod, kw in (("alt", dict(alt=True)), ("ctrl", dict(ctrl=True)), ("shift", dict(shift=True))):
        A.move_anchor(0, "elbow", part["pos"]["elbow"] + Vector((0.0, 0.08, 0.0)))
        yield L.sleep(0.3)
        eb = part["pos"]["elbow"].copy()
        pxm = L.view_to_window(eb)
        n_inv = len(A.ADJ.get("invokes", []))
        L.send('MOUSEMOVE', 'NOTHING', pxm[0] + 1, pxm[1] + 1, **kw); yield L.sleep(0.3)
        L.send('MOUSEMOVE', 'NOTHING', *pxm, **kw); yield L.sleep(0.3)
        L.send('LEFTMOUSE', 'PRESS', *pxm, **kw); yield L.sleep(0.2)
        for k in range(1, 7):
            L.send('MOUSEMOVE', 'NOTHING', pxm[0] + 5 * k, pxm[1] + 2 * k, **kw); yield L.sleep(0.07)
        L.send('LEFTMOUSE', 'RELEASE', pxm[0] + 30, pxm[1] + 12, **kw); yield L.sleep(0.5)
        ea = part["pos"]["elbow"].copy()
        L.OUT["modifier_drags"][mod] = dict(before=[round(x, 3) for x in eb], after=[round(x, 3) for x in ea], invoked=len(A.ADJ.get("invokes", [])) - n_inv, moved_mm=round((ea - eb).length * 1000, 1),
                                            depth_change_mm=round(abs(ea.y - eb.y) * 1000, 1), last=A.ADJ.get("last_drag"))
        L.log("MODDRAG", mod, json.dumps(L.OUT["modifier_drags"][mod]))
        L.screenshot("18_%s_dragged" % mod)
    md = L.OUT["modifier_drags"]
    L.check("Ctrl moves the handle freely in the view plane (depth kept); Alt+click does not reach the handle in this keymap", md["ctrl"]["moved_mm"] > 10 and md["ctrl"]["depth_change_mm"] < 2, **{k: [v["moved_mm"], v["depth_change_mm"], v["invoked"]] for k, v in md.items()})
    L.check("Shift moves the handle along the limb (depth kept)", md["shift"]["moved_mm"] > 10 and md["shift"]["depth_change_mm"] < 4, shift=md["shift"])
    # --- Apply (header button): rebuilt in place
    A.move_anchor(0, "elbow", e1)
    yield L.sleep(0.3)
    rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    names0 = sorted(b.name for b in rig.data.bones)
    ids0 = {b.name: b.get("bfa_rig_id") for b in rig.data.bones}
    head0 = rig.data.bones["fk_forearm.R"].head_local.copy()
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    pbn = rig.pose.bones["fk_forearm.R"]
    pbn.rotation_mode = 'XYZ'; pbn.rotation_euler = (0.5, 0, 0)
    pbn.keyframe_insert("rotation_euler", frame=1)
    pbn.rotation_euler = (0.9, 0, 0)
    pbn.keyframe_insert("rotation_euler", frame=20)
    bpy.ops.object.mode_set(mode='OBJECT')
    yield L.sleep(0.3)
    L.screenshot("19_before_apply")
    ax, ay = L.APPLY_BTN
    L.send('MOUSEMOVE', 'NOTHING', ax, ay); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', ax, ay); yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'RELEASE', ax, ay); yield L.sleep(1.2)
    L.check("the click on Apply ended the adjust mode", not A.active(), adjusting=A.active())
    head1 = rig.data.bones["fk_forearm.R"].head_local.copy()
    want = rig.matrix_world.inverted() @ e1
    names1 = sorted(b.name for b in rig.data.bones)
    ids1 = {b.name: b.get("bfa_rig_id") for b in rig.data.bones}
    L.OUT["apply"] = dict(elbow_moved_mm=round((head1 - head0).length * 1000, 1), elbow_to_anchor_mm=round((head1 - want).length * 1000, 3), same_names=names0 == names1, same_ids=ids0 == ids1)
    L.check("Apply rebuilt in place: the elbow bone is at the handle, same bone names and ids", L.OUT["apply"]["elbow_to_anchor_mm"] < 0.1 and L.OUT["apply"]["same_names"] and L.OUT["apply"]["same_ids"], **L.OUT["apply"])
    act = rig.animation_data.action if rig.animation_data else None
    res_ = []
    for fc in L.fcurves_of(act):
        try:
            rig.path_resolve(fc.data_path); res_.append(True)
        except Exception:
            res_.append(False)
    bpy.context.scene.frame_set(10)
    v_mid = rig.pose.bones["fk_forearm.R"].rotation_euler[0]
    bpy.context.scene.frame_set(1)
    L.check("the keyed pose still resolves after Apply and plays (value at frame 10 between the keys)", act is not None and len(res_) == 3 and all(res_) and 0.5 < v_mid < 0.9, fcurves=len(res_), resolve=res_, frame10=round(v_mid, 3))
    L.screenshot("20_after_apply")
    # --- one undo step goes back
    with L.override():
        bpy.ops.ed.undo()
    yield L.sleep(0.8)
    rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    head2 = rig.data.bones["fk_forearm.R"].head_local.copy()
    L.check("one undo restores the elbow bone", (head2 - head0).length < 1e-4, back_mm=round((head2 - head0).length * 1000, 4))
    L.screenshot("21_after_undo")


L.OFFER_BTN = (1037, 707)
L.APPLY_BTN = (880, 707)
L.run(test, limit=170.0)
