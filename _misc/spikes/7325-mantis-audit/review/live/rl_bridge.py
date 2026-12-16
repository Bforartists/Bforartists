# SPDX-License-Identifier: GPL-3.0-or-later
"""Review of #7325, item 5 (live): the bridge in a real window, with a REAL simulated mouse drag of the elbow handle (the builder moved it
by a function call), then the paths the builder did not take.
-- <backend> <tag> <builder GRAPH|RECIPE> <scenario main|spine|mix> [patched]
main : drop Arm on the left forearm, click the offer, drag the elbow handle with the mouse, Apply, save a copy (for the mesh-follow trace),
       the builder's two probes; GRAPH only: a second Arm on the right forearm, Adjust Rig + a drag + Esc (Cancel), Ctrl+Z three times, Ctrl+Shift+Z.
spine: drop Spine (recipe) on the torso, switch the builder to Graph, drop Arm on the left forearm: what happens to the spine.
mix  : Graph arm on the left, Recipe arm on the right (joins the same armature), Adjust Rig, drag the LEFT elbow, Apply: what is left of the right arm."""
import sys, os, json, time, traceback
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REVIEW = os.path.dirname(HERE)
AUDIT = os.path.dirname(REVIEW)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REVIEW, "code"))
import live_lib as L
import bpy
from mathutils import Vector

BUILDER = L.ARGS[2] if len(L.ARGS) > 2 else "GRAPH"
SCEN = L.ARGS[3] if len(L.ARGS) > 3 else "main"
PATCHED = len(L.ARGS) > 4 and L.ARGS[4] == "patched"
SRC = os.path.join(REVIEW, "code_patched") if PATCHED else os.path.join(AUDIT, "bridge")
try:
    import rboot
    rboot.enable()
    sys.path.insert(0, SRC)
    import bfa_rigging
    bfa_rigging.register()
    bpy.context.window_manager.bfa_rig_builder = BUILDER
    L.log("BOOT", bpy.app.version_string, "online", bpy.app.online_access, "kit from", os.path.dirname(bfa_rigging.__file__), "builder", BUILDER, "scenario", SCEN)
except BaseException:
    traceback.print_exc(); os._exit(1)
L.OUT.update(builder=BUILDER, scenario=SCEN, patched=PATCHED)
OFFER_BTN = (765, 733)
APPLY_BTN = (586, 733)


def button_drag(btn, p0, p1, steps=10, dt=0.05, **kw):
    yield from L.mv(p0)
    L.send(btn, 'PRESS', *p0, **kw); yield L.sleep(0.15)
    for k in range(1, steps + 1):
        q = (p0[0] + (p1[0] - p0[0]) * k / steps, p0[1] + (p1[1] - p0[1]) * k / steps)
        L.send('MOUSEMOVE', 'NOTHING', *q, **kw); yield L.sleep(dt)
    L.CUR[0] = tuple(p1)
    L.send(btn, 'RELEASE', *p1, **kw); yield L.sleep(0.6)


def key(k, **kw):
    L.send(k, 'PRESS', *L.CUR[0], **kw); yield L.sleep(0.08)
    L.send(k, 'RELEASE', *L.CUR[0], **kw); yield L.sleep(0.8)


def click(p):
    yield from L.mv(p, steps=4)
    yield L.sleep(0.25)
    L.send('LEFTMOUSE', 'PRESS', *p); yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'RELEASE', *p); yield L.sleep(0.9)


def census():
    return {o.name: (sorted(b.name for b in o.data.bones) if o.type == 'ARMATURE' else o.type) for o in bpy.data.objects}


def rest_of(rig):
    return {b.name: (tuple(round(x, 6) for x in b.head_local), tuple(round(x, 6) for x in b.tail_local)) for b in rig.data.bones}


def save_copy(name):
    p = os.path.join(REVIEW, "blend", "live_%s_%s_%s.blend" % (L.TAG, L.BACKEND, name))
    try:
        bpy.ops.wm.save_as_mainfile(filepath=p, copy=True, compress=False)
        return os.path.basename(p)
    except Exception as e:
        return "save failed: %s" % e


def _resolves(ob, path):
    try:
        ob.path_resolve(path)
        return True
    except Exception:
        return False


def drag_elbow(A, dy=-30, pi=0):
    """a real drag: mouse onto the elbow handle of part pi, press, move dy px in 10 steps, release"""
    part = A.ADJ["parts"][pi]
    p0 = part["pos"]["elbow"].copy()
    px = L.view_to_window(p0)
    n0 = len(A.ADJ.get("invokes", []))
    yield from L.mv((px[0] + 3, px[1] + 3)); yield from L.mv(px); yield L.sleep(0.3)
    hot = A.ADJ.get("hot")
    yield from button_drag('LEFTMOUSE', px, (px[0], px[1] + dy), steps=10)
    p1 = A.ADJ["parts"][pi]["pos"]["elbow"].copy()
    return dict(px=[round(x, 1) for x in px], hot_before_press=hot, invoked=len(A.ADJ.get("invokes", [])) - n0, moved_mm=round((p1 - p0).length * 1000, 2),
                last_drag=A.ADJ.get("last_drag"), target=p1)


def drop_arm(J, side):
    fr = L.view_to_window((J[side]["elbow"] + J[side]["wrist"]) / 2)
    yield from L.drag_part("arm", fr)
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.4)
    st = L.state()
    prev = dict(kind=st.get("kind"), attach=st.get("attach"), socket=st.get("socket_index"), reason=st.get("reason"))
    yield from L.release_and_wait()
    yield L.sleep(0.8)
    return prev


def test():
    from bfa_rigging import drop, adjust as A
    yield from L.dismiss_splash()
    wm = bpy.context.window_manager
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]
    ref = json.load(open(os.path.join(AUDIT, "blend", "src", "ref_light.json")))
    J = {s: {k: body.matrix_world @ Vector(v) for k, v in ref[s].items() if v} for s in ("L", "R")}
    L.set_selected([body])
    yield from L.frame_on([body], 'FRONT', height_px=430)
    L.screenshot("00_ready")
    if SCEN == "spine":
        yield from spine_case(drop, A, body, J)
        return
    if SCEN == "mix":
        yield from mix_case(drop, A, body, J)
        return
    if SCEN == "wtrace":
        yield from wtrace_case(drop, A, body, J)
        return
    # ---------------------------------------------------------------- drop on the left forearm
    yield from drop_arm(J, "L")
    rig = bpy.data.objects.get("BIPED Light Rig")
    coll = rig.data.collections_all.get("Arm.L") if rig else None
    by_graph = bool(coll and '"builder"' in coll.get("bfa_rigging_recipe", ""))
    L.check("drop built the arm (%s)" % BUILDER, rig is not None and by_graph == (BUILDER == "GRAPH"), by_graph=by_graph, bones=len(rig.data.bones) if rig else None)
    L.screenshot("01_built")
    yield from click(OFFER_BTN)
    L.check("offer click opened Adjust", A.active() and A.ADJ.get("kind") == "part", title=A.ADJ.get("title"))
    yield from L.frame_on([body], 'FRONT', height_px=430)
    yield L.sleep(0.4)
    L.screenshot("02_adjust_open")
    # ---------------------------------------------------------------- the REAL drag of the elbow handle
    rest0 = rest_of(rig)
    ids0 = {b.name: b.get("bfa_rig_id") for b in rig.data.bones}
    d = yield from drag_elbow(A, dy=-30)
    target = d.pop("target")
    L.OUT["drag"] = d
    L.check("a real mouse drag moved the elbow handle", d["invoked"] == 1 and d["moved_mm"] > 5.0, **d)
    L.screenshot("03_elbow_dragged")
    # key a pose (the builder's step) so the action is checked after Apply
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    pbn = rig.pose.bones["fk_forearm.L"]; pbn.rotation_mode = 'XYZ'
    pbn.rotation_euler = (0.5, 0, 0); pbn.keyframe_insert("rotation_euler", frame=1)
    pbn.rotation_euler = (0.9, 0, 0); pbn.keyframe_insert("rotation_euler", frame=20)
    bpy.ops.object.mode_set(mode='OBJECT')
    yield L.sleep(0.3)
    yield from click(APPLY_BTN)
    rig = bpy.data.objects["BIPED Light Rig"]
    want = rig.matrix_world.inverted() @ target
    head1 = rig.data.bones["fk_forearm.L"].head_local.copy()
    ids1 = {b.name: b.get("bfa_rig_id") for b in rig.data.bones}
    act = rig.animation_data.action if rig.animation_data else None
    ap = dict(adjust_ended=not A.active(), elbow_to_handle_mm=round((head1 - want).length * 1000, 3), same_names=sorted(rest0) == sorted(b.name for b in rig.data.bones),
              same_ids=ids0 == ids1, hold_bone="DEF-hold" in rig.data.bones, drivers=len(rig.animation_data.drivers) if rig.animation_data else 0,
              fcurves_resolving=sum(1 for fc in L.fcurves_of(act) if _resolves(rig, fc.data_path)), fcurves=len(L.fcurves_of(act)),
              mesh_groups_without_bone=[g.name for g in body.vertex_groups if g.name not in rig.data.bones])
    L.OUT["apply"] = ap
    L.check("Apply after a real drag: elbow bone at the handle, same names and ids, hold bone, drivers, keys resolve",
            ap["adjust_ended"] and ap["elbow_to_handle_mm"] < 0.1 and ap["same_names"] and ap["same_ids"] and ap["hold_bone"] and ap["drivers"] >= 3 and ap["fcurves"] == ap["fcurves_resolving"] == 3, **ap)
    L.screenshot("04_applied")
    rest_applied = rest_of(rig)
    L.OUT["saved_after_apply"] = save_copy("applied")
    # ---------------------------------------------------------------- the builder's probes (same moves)
    DEFS = {n for n in rig.data.bones.keys() if n.startswith("DEF-") and n.endswith(".L")}
    rig.animation_data.action = None
    L.OUT["pose_ik_hand"] = L.pose_probe(body, rig, "ik_hand.L", DEFS, move=Vector((0.0, -0.05, -0.12)))
    rig.pose.bones["ik_hand.L"]["ik"] = 0.0
    L.OUT["pose_fk_forearm"] = L.pose_probe(body, rig, "fk_forearm.L", DEFS, rot=(0.9, 0, 0))
    rig.pose.bones["ik_hand.L"]["ik"] = 1.0
    L.log("MEASURE", json.dumps(L.OUT["pose_ik_hand"]), json.dumps(L.OUT["pose_fk_forearm"]))
    if BUILDER != "GRAPH":
        return
    # ---------------------------------------------------------------- a second arm on the right forearm (Builder still Graph)
    L.set_selected([body])
    c0 = census()
    yield L.sleep(0.3)
    L.OUT["second_arm_preview"] = yield from drop_arm(J, "R")
    if A.active():
        L.OUT["second_arm_opened_adjust"] = dict(kind=A.ADJ.get("kind"), title=A.ADJ.get("title"))
        L.screenshot("05b_second_arm_adjust")
        yield from click(APPLY_BTN)          # Build
        yield L.sleep(0.6)
    c1 = census()
    rig = bpy.data.objects.get("BIPED Light Rig")
    L.OUT["second_arm"] = dict(objects_before=c0, objects_after=c1, left_arm_rest_unchanged=(rig is not None and rest_of(rig) == rest_applied),
                               right_arm_bones=[n for o, b in c1.items() if isinstance(b, list) for n in b if n.endswith(".R")])
    L.check("second arm (Graph) on the right forearm: the first arm is untouched", rig is not None and rest_of(rig) == rest_applied, right_bones=len(L.OUT["second_arm"]["right_arm_bones"]))
    L.screenshot("06_second_arm_result")
    # ---------------------------------------------------------------- Adjust Rig, a real drag, then Esc (Cancel)
    L.set_selected([rig])
    with L.override():
        r_ = bpy.ops.bfa_rig.adjust_rig()
    yield L.sleep(0.6)
    yield from L.frame_on([body], 'FRONT', height_px=430)
    if A.active():
        d2 = yield from drag_elbow(A, dy=-25)
        d2.pop("target")
        L.CUR[0] = (560, 420)
        yield from key('ESC')
        rig = bpy.data.objects["BIPED Light Rig"]
        L.OUT["cancel"] = dict(adjust_rig=sorted(r_), drag=d2, adjust_ended=not A.active(), rest_unchanged=rest_of(rig) == rest_applied)
        L.check("Adjust Rig + a real drag + Esc: nothing changed", not A.active() and rest_of(rig) == rest_applied, **{k: v for k, v in L.OUT["cancel"].items() if k != "drag"})
    else:
        L.check("Adjust Rig started", False, result=sorted(r_))
    L.screenshot("07_after_cancel")
    # ---------------------------------------------------------------- undo: Ctrl+Z three times, then redo
    L.CUR[0] = (560, 420)
    states = []

    def snap(label):
        r = bpy.data.objects.get("BIPED Light Rig")
        e = None
        if r is not None and "fk_forearm.L" in r.data.bones:
            e = [round(x, 5) for x in r.data.bones["fk_forearm.L"].head_local]
        states.append(dict(step=label, rig=r is not None, bones=len(r.data.bones) if r else 0, elbow=e,
                           rest_equals_applied=(r is not None and rest_of(r) == rest_applied),
                           ids=(sum(1 for b in r.data.bones if "bfa_rig_id" in b) if r else 0),
                           tree="Arm_IKFK" in bpy.data.node_groups, body_modifiers=[m.type for m in bpy.data.objects["BIPED Light"].modifiers]))
    snap("before undo")
    for lab, kw in (("ctrl+z 1", dict(ctrl=True)), ("ctrl+z 2", dict(ctrl=True)), ("ctrl+z 3", dict(ctrl=True)), ("ctrl+shift+z", dict(ctrl=True, shift=True))):
        yield from key('Z', **kw)
        yield L.sleep(0.6)
        snap(lab)
        L.screenshot("08_" + lab.replace("+", "").replace(" ", "_"))
    L.OUT["undo"] = states
    L.log("UNDO", json.dumps(states))
    L.check("undo steps ran without a crash", True, steps=len(states))


def spine_case(drop, A, body, J):
    wm = bpy.context.window_manager
    wm.bfa_rig_builder = "RECIPE"
    sh = (J["L"]["shoulder"] + J["R"]["shoulder"]) / 2
    hp = (J["L"]["hip"] + J["R"]["hip"]) / 2
    torso = L.view_to_window(sh * 0.55 + hp * 0.45)
    yield from L.drag_part("spine", torso)
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.4)
    yield from L.release_and_wait()
    yield L.sleep(0.6)
    if A.active():
        L.OUT["spine_opened_adjust"] = dict(kind=A.ADJ.get("kind"), title=A.ADJ.get("title"))
        yield from click(APPLY_BTN)
        yield L.sleep(0.6)
    rig = bpy.data.objects.get("BIPED Light Rig")
    spine_bones = sorted(rig.data.bones.keys()) if rig else []
    L.check("the spine was built by the recipe", rig is not None and any("spine" in n.lower() for n in spine_bones), bones=len(spine_bones),
            bound=[m.object.name for m in body.modifiers if m.type == 'ARMATURE' and m.object])
    L.screenshot("01_spine_built")
    rest0 = rest_of(rig) if rig else {}
    wm.bfa_rig_builder = "GRAPH"
    L.set_selected([body])
    yield L.sleep(0.3)
    L.OUT["arm_preview"] = yield from drop_arm(J, "L")
    L.screenshot("02_after_arm_release")
    if A.active():
        L.OUT["arm_opened_adjust"] = dict(kind=A.ADJ.get("kind"), title=A.ADJ.get("title"))
        yield from click(APPLY_BTN)
        yield L.sleep(0.6)
    rig = bpy.data.objects.get("BIPED Light Rig")
    L.OUT["after_graph_arm"] = dict(census=census(), spine_rest_unchanged=(rig is not None and all(n in rig.data.bones for n in rest0) and
                                                                         {k: v for k, v in rest_of(rig).items() if k in rest0} == rest0),
                                    tree="Arm_IKFK" in bpy.data.node_groups)
    L.check("Graph arm on a rig that holds a kit spine: the spine survives", L.OUT["after_graph_arm"]["spine_rest_unchanged"],
            arm_bones=[n for n in (rig.data.bones.keys() if rig else []) if n.endswith(".L")])
    L.screenshot("03_after_graph_arm")


def mix_case(drop, A, body, J):
    wm = bpy.context.window_manager
    yield from drop_arm(J, "L")
    wm.bfa_rig_builder = "RECIPE"
    L.set_selected([body])
    yield L.sleep(0.3)
    L.OUT["right_preview"] = yield from drop_arm(J, "R")
    if A.active():
        yield from click(APPLY_BTN)
        yield L.sleep(0.6)
    rig = bpy.data.objects.get("BIPED Light Rig")
    right0 = sorted(n for n in rig.data.bones.keys() if n.endswith(".R")) if rig else []
    colls0 = sorted(c.name for c in rig.data.collections_all) if rig else []
    L.check("Recipe arm on the right joined the graph-built armature", rig is not None and len(right0) > 0, right_bones=len(right0), collections=colls0)
    L.screenshot("01_two_arms")
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    if "fk_forearm.R" in rig.pose.bones:
        pr = rig.pose.bones["fk_forearm.R"]; pr.rotation_mode = 'XYZ'; pr.rotation_euler = (0.4, 0, 0); pr.keyframe_insert("rotation_euler", frame=1)
    bpy.ops.object.mode_set(mode='OBJECT')
    L.set_selected([rig])
    with L.override():
        r_ = bpy.ops.bfa_rig.adjust_rig()
    yield L.sleep(0.6)
    yield from L.frame_on([body], 'FRONT', height_px=430)
    parts = [p.get("coll") for p in A.ADJ.get("parts", [])]
    pi = parts.index("Arm.L") if "Arm.L" in parts else 0
    d = yield from drag_elbow(A, dy=-20, pi=pi)
    d.pop("target")
    yield from click(APPLY_BTN)
    yield L.sleep(0.6)
    rig = bpy.data.objects.get("BIPED Light Rig")
    right1 = sorted(n for n in rig.data.bones.keys() if n.endswith(".R")) if rig else []
    act = rig.animation_data.action if rig and rig.animation_data else None
    L.OUT["mix"] = dict(adjust_rig=sorted(r_), parts=parts, drag=d, right_before=right0, right_after=right1, collections_before=colls0,
                        collections_after=sorted(c.name for c in rig.data.collections_all) if rig else [],
                        mesh_groups_without_bone=[g.name for g in body.vertex_groups if rig is not None and g.name not in rig.data.bones],
                        unresolved_fcurves=[fc.data_path for fc in L.fcurves_of(act) if not _resolves(rig, fc.data_path)],
                        drivers=len(rig.animation_data.drivers) if rig and rig.animation_data else 0)
    L.check("Apply of the graph arm keeps the recipe arm of the same armature", len(right1) == len(right0) and len(right0) > 0,
            right_before=len(right0), right_after=len(right1), groups_without_bone=L.OUT["mix"]["mesh_groups_without_bone"])
    L.screenshot("02_after_apply_left")


def wtrace_case(drop, A, body, J):
    """the same drop twice in one window, Graph then (after Ctrl+Z) Recipe, with the kit's bind and weight calls logged (wrapped in this
    process only): mask radius, the finder's region, the deform bones, the bind report; and the arm weight on the feet after each build"""
    from bfa_rigging import build as Bm
    import numpy as np
    calls = []
    orig_bind, orig_fin = Bm.bind_mesh, Bm.finalize_weights

    def bind_logged(mesh, rig, new_deform, new_armature, mask_radius, region=None):
        r = orig_bind(mesh, rig, new_deform, new_armature, mask_radius, region)
        calls.append(dict(call="bind_mesh", deform=list(new_deform), new_armature=new_armature, mask_radius=round(mask_radius, 4),
                          region_true=(int(sum(1 for x in region if x)) if region is not None else None), info={k: v for k, v in r.items() if k != "dense"},
                          rig_matrix_translation=[round(x, 4) for x in rig.matrix_world.translation], rig_scale=[round(x, 4) for x in rig.matrix_world.to_scale()],
                          deform_now=[b.name for b in rig.data.bones if b.use_deform], feet=feet()))
        return r

    def fin_logged(mesh, rig, new_deform, new_armature, is_spine, dense=None, reach=0.0):
        r = orig_fin(mesh, rig, new_deform, new_armature, is_spine, dense, reach)
        calls.append(dict(call="finalize_weights", reach=round(reach, 4), info=r, feet=feet()))
        return r

    def feet():
        body = bpy.data.objects["BIPED Light"]          # fetched again: an undo frees the Python object of the earlier state
        gname = {g.index: g.name for g in body.vertex_groups}
        n = 0; mx = 0.0
        for v in body.data.vertices:
            if (body.matrix_world @ v.co).z < 0.3:
                w = sum(g.weight for g in v.groups if gname[g.group].endswith(".L") and gname[g.group].startswith("DEF-"))
                if w > 1e-4:
                    n += 1; mx = max(mx, w)
        return dict(feet_vertices_with_arm_weight=n, max=round(mx, 4))
    Bm.bind_mesh, Bm.finalize_weights = bind_logged, fin_logged
    import bfa_rigging.graphbuild as G
    G_B = None
    out = {}
    for b_ in ("GRAPH", "RECIPE"):
        bpy.context.window_manager.bfa_rig_builder = b_
        body = bpy.data.objects["BIPED Light"]
        L.set_selected([body])
        yield L.sleep(0.3)
        calls.clear()
        out[b_ + "_preview"] = yield from drop_arm(J, "L")
        st = drop._preview.get("state") or {}
        out[b_] = dict(calls=list(calls), feet_after=feet())
        L.screenshot("w_%s_built" % b_)
        L.CUR[0] = (560, 420)
        yield from key('Z', ctrl=True)
        yield L.sleep(0.6)
        out[b_ + "_after_undo"] = dict(rig=bpy.data.objects.get("BIPED Light Rig") is not None, feet=feet(), groups=[g.name for g in bpy.data.objects["BIPED Light"].vertex_groups])
    Bm.bind_mesh, Bm.finalize_weights = orig_bind, orig_fin
    L.OUT["wtrace"] = out
    L.log("WTRACE", json.dumps(out, default=str)[:3000])
    L.check("both builds ran", "GRAPH" in out and "RECIPE" in out)


L.run(test, limit=185.0)
