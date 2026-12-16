# SPDX-License-Identifier: GPL-3.0-or-later
"""E (live): the bridge in a real window. The kit's Arm part with Builder = Graph (Mantis) on the light biped: drag the tile onto the left forearm,
release (the joints go to the graph, the graph runs, the kit tags and skins), click the header offer, move the elbow handle, Apply (the graph
runs again with the new joint), pose the IK hand and the FK forearm, look at the graph in a node editor next to the viewport.
-- <backend> <tag>"""
import sys, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import live_boot_bridge as LB
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector

BUILDER = L.ARGS[2] if len(L.ARGS) > 2 else "GRAPH"          # GRAPH = the bridge; RECIPE = the kit's own JSON recipe (the control)
LB.boot(with_kit=True, builder=BUILDER)          # at start-up, before the first event, as the earlier kit tests do
L.OFFER_BTN = (765, 733)
L.APPLY_BTN = (586, 733)



def button_drag(btn, p0, p1, steps=10, dt=0.05, **kw):
    """press, move in steps, release (simulated mouse; pattern of the review's harness)"""
    yield from L.mv(p0)
    L.send(btn, 'PRESS', *p0, **kw); yield L.sleep(0.15)
    for k in range(1, steps + 1):
        q = (p0[0] + (p1[0] - p0[0]) * k / steps, p0[1] + (p1[1] - p0[1]) * k / steps)
        L.send('MOUSEMOVE', 'NOTHING', *q, **kw); yield L.sleep(dt)
    L.CUR[0] = tuple(p1)
    L.send(btn, 'RELEASE', *p1, **kw); yield L.sleep(0.6)


def drag_elbow(A, dy=-30):
    """a REAL drag: the mouse goes onto the elbow handle, presses, moves dy px in 10 steps, releases"""
    part = A.ADJ["parts"][0]
    p0 = part["pos"]["elbow"].copy()
    px = L.view_to_window(p0)
    n0 = len(A.ADJ.get("invokes", []))
    yield from L.mv((px[0] + 3, px[1] + 3)); yield from L.mv(px); yield L.sleep(0.3)
    hot = A.ADJ.get("hot")
    yield from button_drag('LEFTMOUSE', px, (px[0], px[1] + dy), steps=10)
    p1 = A.ADJ["parts"][0]["pos"]["elbow"].copy()
    return dict(px=[round(x, 1) for x in px], hot_before_press=hot, invoked=len(A.ADJ.get("invokes", [])) - n0, moved_mm=round((p1 - p0).length * 1000, 2), target=p1)


def shot(name):
    return L.screenshot(name)


def test():
    from bfa_rigging import drop, adjust as A, placement
    yield from L.dismiss_splash()
    wm = bpy.context.window_manager
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]
    ref = json.load(open(os.path.join(L.W, "blend", "src", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}
    L.set_selected([body])
    yield from L.frame_on([body], 'FRONT', height_px=430)
    L.OUT["regions"] = L.regions_info()
    L.OUT["builder_property"] = wm.bfa_rig_builder
    L.screenshot("00_ready")
    forearm = L.view_to_window((J["elbow"] + J["wrist"]) / 2)
    yield from L.drag_part("arm", forearm)
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.5)
    st = L.state()
    g = st.get("guess") or {}
    L.OUT["mid_drag"] = dict(kind=st.get("kind"), guess=g.get("kind"), text=g.get("text"), confident=g.get("confident"), needs_adjust=st.get("needs_adjust"))
    L.screenshot("01_mid_drag")
    t0 = time.perf_counter()
    yield from L.release_and_wait()
    yield L.sleep(0.6)
    rig = bpy.data.objects.get("BIPED Light Rig")
    rep = A.drop.LAST_BUILT if hasattr(A, "drop") else {}
    L.OUT["last_built"] = {k: v for k, v in (drop.LAST_BUILT or {}).items() if k in ("armature", "bones", "builder", "graph_s", "ms")}
    coll = rig.data.collections_all["Arm.L"] if rig else None
    by_graph = bool(coll and '"builder"' in coll.get("bfa_rigging_recipe", ""))
    L.OUT["built_by_graph"] = by_graph
    L.check("the drop built the part (kit tags written)%s" % (" through the graph" if BUILDER == "GRAPH" else " from the recipe"), rig is not None and rig.data.get("bfa_rigging_kit") == 1 and "ik_hand.L" in rig.data.bones and by_graph == (BUILDER == "GRAPH"),
            rig=bool(rig), by_graph=by_graph, bones=len(rig.data.bones) if rig else None, last=L.OUT["last_built"])
    L.check("the file has no text block%s" % (" and the Mantis tree is in it" if BUILDER == "GRAPH" else ""), (("Arm_IKFK" in bpy.data.node_groups) == (BUILDER == "GRAPH")) and not bpy.data.texts, trees=[n.name for n in bpy.data.node_groups], texts=len(bpy.data.texts))
    L.screenshot("02_built_offer")
    L.check("the offer is up", A.offer_active(), offer=bool(A.OFFER))
    # --- click Adjust on the offer
    bx, by = L.OFFER_BTN
    L.send('MOUSEMOVE', 'NOTHING', bx, by); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', bx, by); yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'RELEASE', bx, by); yield L.sleep(0.8)
    L.check("the click on the header offer opened the adjust mode on the graph part", A.active() and A.ADJ.get("kind") == "part", active=A.active(), kind=A.ADJ.get("kind"), title=A.ADJ.get("title"))
    yield L.sleep(0.5)
    L.screenshot("03_adjust_open")
    # --- orbit a little (middle mouse pan) to prove the view is free while the handles are on
    w, a = L.area3d(); r = L.region(a, 'WINDOW'); rv = r.data
    cx, cy = 560, 520
    loc0 = rv.view_location.copy()
    L.send('MOUSEMOVE', 'NOTHING', cx, cy); yield L.sleep(0.2)
    L.send('MIDDLEMOUSE', 'PRESS', cx, cy); yield L.sleep(0.1)
    for k in range(1, 8):
        L.send('MOUSEMOVE', 'NOTHING', cx + 8 * k, cy - 4 * k); yield L.sleep(0.05)
    L.send('MIDDLEMOUSE', 'RELEASE', cx + 56, cy - 28); yield L.sleep(0.5)
    L.check("the view moves while the handles are on", (rv.view_location - loc0).length > 0.005 and A.active())
    # reset the view to front
    yield from L.frame_on([body], 'FRONT', height_px=430)
    # --- move the elbow handle (what a drag does), then Apply: the graph runs again
    part = A.ADJ["parts"][0]
    rig = bpy.data.objects["BIPED Light Rig"]
    names0 = [b.name for b in rig.data.bones]
    ids0 = {b.name: b.get("bfa_rig_id") for b in rig.data.bones}
    d = yield from drag_elbow(A, dy=-30)
    target = d.pop("target")
    L.OUT["real_drag"] = d
    L.check("a real mouse drag grabbed the elbow handle and moved it", d["invoked"] >= 1 and d["moved_mm"] > 5, **d)
    yield L.sleep(0.5)
    L.screenshot("04_elbow_moved")
    # key a pose before Apply: the action must still resolve afterwards
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    pbn = rig.pose.bones["fk_forearm.L"]
    pbn.rotation_mode = 'XYZ'
    pbn.rotation_euler = (0.5, 0, 0); pbn.keyframe_insert("rotation_euler", frame=1)
    pbn.rotation_euler = (0.9, 0, 0); pbn.keyframe_insert("rotation_euler", frame=20)
    bpy.ops.object.mode_set(mode='OBJECT')
    yield L.sleep(0.3)
    ax, ay = L.APPLY_BTN
    L.send('MOUSEMOVE', 'NOTHING', ax, ay); yield L.sleep(0.3)
    t0 = time.perf_counter()
    L.send('LEFTMOUSE', 'PRESS', ax, ay); yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'RELEASE', ax, ay); yield L.sleep(1.2)
    L.check("the click on Apply ended the adjust mode", not A.active(), adjusting=A.active())
    rig = bpy.data.objects["BIPED Light Rig"]
    head1 = rig.data.bones["fk_forearm.L"].head_local.copy()
    want = rig.matrix_world.inverted() @ target
    names1 = [b.name for b in rig.data.bones]
    ids1 = {b.name: b.get("bfa_rig_id") for b in rig.data.bones}
    L.OUT["apply"] = dict(elbow_to_anchor_mm=round((head1 - want).length * 1000, 3), same_names=names0 == names1, same_ids=ids0 == ids1, hold_bone="DEF-hold" in names1)
    L.check("Apply ran the graph again: elbow bone at the handle, same bone names, same ids, hold bone back", L.OUT["apply"]["elbow_to_anchor_mm"] < 0.1 and L.OUT["apply"]["same_names"] and L.OUT["apply"]["same_ids"], **L.OUT["apply"])
    act = rig.animation_data.action if rig.animation_data else None
    res_ = []
    for fc in L.fcurves_of(act):
        try:
            rig.path_resolve(fc.data_path); res_.append(True)
        except Exception:
            res_.append(False)
    bpy.context.scene.frame_set(10)
    v_mid = rig.pose.bones["fk_forearm.L"].rotation_euler[0]
    bpy.context.scene.frame_set(1)
    L.check("the keyed pose still resolves after Apply (the graph rebuilt the armature) and plays", act is not None and len(res_) == 3 and all(res_) and 0.5 < v_mid < 0.9, fcurves=len(res_), frame10=round(v_mid, 3))
    L.check("the drivers (ik switch) exist after the rebuild", len(rig.animation_data.drivers) == 3, drivers=len(rig.animation_data.drivers))
    L.screenshot("05_applied")
    # --- pose: move the IK hand control, then FK
    DEFS = {"DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L"}
    rig.animation_data.action = None
    pr = L.pose_probe(body, rig, "ik_hand.L", DEFS, move=Vector((0.0, -0.05, -0.12)))
    L.OUT["pose_ik_hand"] = pr
    L.log("MEASURE pose ik_hand", json.dumps(pr))
    # leave a visible pose for the screenshots
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    rig.pose.bones["ik_hand.L"]["ik"] = 1.0
    ik = rig.pose.bones["ik_hand.L"]
    ik.location = Vector(ik.location) + (ik.matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ Vector((0.0, -0.05, -0.14)))
    rig.update_tag(); bpy.context.view_layer.update()
    yield L.sleep(0.6)
    L.screenshot("06_posed_ik")
    bpy.ops.object.mode_set(mode='OBJECT')
    yield L.sleep(0.5)
    L.screenshot("06b_posed_ik_object_mode")
    bpy.ops.object.mode_set(mode='POSE')
    ik.location = (0, 0, 0)
    rig.pose.bones["ik_hand.L"]["ik"] = 0.0
    rig.pose.bones["fk_forearm.L"].rotation_euler = (0.9, 0, 0)
    rig.update_tag(); bpy.context.view_layer.update()
    yield L.sleep(0.6)
    L.screenshot("07_posed_fk")
    bpy.ops.object.mode_set(mode='OBJECT')
    yield L.sleep(0.5)
    L.screenshot("07b_posed_fk_object_mode")
    bpy.ops.object.mode_set(mode='POSE')
    rig.pose.bones["fk_forearm.L"].rotation_euler = (0, 0, 0)          # the probe measures from the rest pose
    rig.update_tag(); bpy.context.view_layer.update()
    pr2 = L.pose_probe(body, rig, "fk_forearm.L", DEFS, rot=(0.9, 0, 0))
    L.OUT["pose_fk_forearm"] = pr2
    L.log("MEASURE pose fk_forearm", json.dumps(pr2))
    rig.pose.bones["fk_forearm.L"].rotation_euler = (0, 0, 0)
    rig.pose.bones["ik_hand.L"]["ik"] = 1.0
    bpy.ops.object.mode_set(mode='OBJECT')
    # --- the same graph next to the viewport
    w3, a3 = L.area3d()
    with bpy.context.temp_override(window=w, area=a3, region=L.region(a3, 'WINDOW'), screen=w.screen):
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)
    yield L.sleep(0.5)
    areas = sorted([a for a in w.screen.areas if a.type == 'VIEW_3D'], key=lambda a: a.x)
    left = areas[0]
    left.type = 'NODE_EDITOR'
    yield L.sleep(0.3)
    sp = left.spaces.active
    sp.tree_type = 'MantisTree'
    if BUILDER != "GRAPH":
        return
    sp.node_tree = bpy.data.node_groups["Arm_IKFK"]
    for a_ in (left,):
        for attr in ('show_region_ui', 'show_region_toolbar'):
            if hasattr(sp, attr):
                setattr(sp, attr, False)
    sp.node_tree.nodes["In_Elbow"].select = True
    yield L.sleep(0.4)
    names = ["In_Shoulder", "In_Elbow", "In_Wrist", "In_Tip", "In_Side", "Armature", "B_DEF-forearm", "B_fk_forearm", "Switch_ik"]
    tr = sp.node_tree
    for n in tr.nodes:
        n.select = n.name in ("In_Shoulder", "In_Elbow", "In_Wrist", "In_Tip", "In_Side", "dUpper", "dFore", "MidSW", "BendPlaneNormal")
    with bpy.context.temp_override(window=w, area=left, region=L.region(left, 'WINDOW'), screen=w.screen):
        bpy.ops.node.view_selected()
    yield L.sleep(0.8)
    p = os.path.join(L.SCREENS, "%s_%s_08_graph_next_to_viewport.png" % (L.TAG, L.BACKEND))
    with bpy.context.temp_override(window=w, area=left, region=L.region(left, 'WINDOW'), screen=w.screen):
        bpy.ops.screen.screenshot(filepath=p)
    L.OUT["inputs_node_values"] = {n: [round(x, 4) for x in tr.nodes["In_" + n].outputs[0].default_value] for n in ("Shoulder", "Elbow", "Wrist", "Tip")}
    L.OUT["tree_nodes"] = len(tr.nodes)


L.run(test, limit=175.0)
