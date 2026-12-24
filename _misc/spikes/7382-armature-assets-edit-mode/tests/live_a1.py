# SPDX-License-Identifier: GPL-2.0-or-later
"""A1 (live): the robot arm. Drag Arm onto it: the object tree is drawn white and the guess says so; release opens the adjust mode (nothing built); orbit, move a handle, Build: bones,
28 pieces parented, posed elbow and wrist: the pieces follow rigidly; undo restores the parents.   -- <backend> <tag>"""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy, time
import numpy as np
from mathutils import Vector, Matrix
from bfa_rigging import drop, adjust as A, guess as G, placement

BUILD_BTN = (880, 707)          # #7382: the confirm buttons are in the tool settings bar now


def vhash(o):
    n = len(o.data.vertices); a = np.empty(n * 3, np.float32); o.data.vertices.foreach_get("co", a)
    return hashlib.md5(a.tobytes()).hexdigest()


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    col = bpy.data.collections["NoRig-Arm-RobotParts"]
    pieces = [o for o in col.objects if o.type == 'MESH']
    L.OUT["pieces"] = len(pieces)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    before = {o.name: (o.parent.name if o.parent else None, o.parent_type, [list(r) for r in o.matrix_world]) for o in pieces}
    hash0 = {o.name: vhash(o) for o in pieces}
    yield from L.frame_on(pieces, 'FRONT', height_px=470, centre_px=(520, 390))
    L.screenshot("00_ready")
    target_piece = bpy.data.objects["Rotator_Prosthetic_Mat_0"]
    lo, hi = G._bbox(target_piece)
    p = L.view_to_window((lo + hi) / 2)
    L.OUT["drop_px"] = p
    yield from L.drag_part("arm", p)
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.6)
    st = L.state()
    g = st.get("guess") or {}
    J = {n: pp for n, pp, _s in st["tube"]["joints"]} if st.get("tube") else {}
    L.OUT["mid_drag"] = dict(kind=st.get("kind"), guess=g.get("kind"), text=g.get("text"), targets=len(st.get("targets") or []), needs_adjust=st.get("needs_adjust"), notes=g.get("notes"))
    L.screenshot("01_mid_drag_tree")
    white0 = L.white_count(L.screenshot("01b_mid"), (140, 100, 900, 600))
    L.check("mid-drag: the guess is 'from the object tree' and all 28 pieces are the target", st.get("kind") == "ok" and g.get("kind") == "tree" and len(st.get("targets") or []) == 28 and "object tree" in g.get("text", ""), **{k: v for k, v in L.OUT["mid_drag"].items() if k != "notes"})
    yield from L.release_and_wait()
    yield L.sleep(0.8)
    L.check("release opened the adjust mode and built nothing", A.active() and A.ADJ.get("kind") == "drop" and not [o for o in bpy.data.objects if o.type == 'ARMATURE'], active=A.active(), kind=A.ADJ.get("kind"), title=A.ADJ.get("title"))
    L.check("the header says how the guess was made", "object tree" in A.ADJ.get("guess_text", ""), text=A.ADJ.get("guess_text"))
    L.screenshot("02_adjust_open")
    part = A.ADJ["parts"][0]
    anchors = {n: [round(c, 3) for c in v] for n, v in part["pos"].items()}
    cen = lambda n: (lambda b: (b[0] + b[1]) / 2)(G._bbox(bpy.data.objects[n]))
    # the seams where neighbouring pieces meet (the review's references): shoulder disc / upper arm, and the wrist pieces / hand pieces; the elbow hinge is the centre of its piece
    sh_seam, _g1 = G.seam_point([bpy.data.objects["Shoulder_Joint_Prosthetic_Mat_0"]], [bpy.data.objects["Arm_Prosthetic_Mat_0"]])
    wr_seam, _g2 = G.seam_point([bpy.data.objects["Wrist_Prosthetic_Mat_0"], bpy.data.objects["Wrist_Bracers_Prosthetic_Mat_0"]], [bpy.data.objects["Hand_Prosthetic_Mat_0"], bpy.data.objects["Plate_Prosthetic_Mat_0"]])
    dist = {"shoulder_to_seam": round((part["pos"]["shoulder"] - sh_seam).length * 1000, 1), "elbow_to_hinge_centre": round((part["pos"]["elbow"] - cen("Elbow_Joint_Prosthetic_Mat_0")).length * 1000, 1),
            "wrist_to_hand_seam": round((part["pos"]["wrist"] - wr_seam).length * 1000, 1), "shoulder_to_disc_centre": round((part["pos"]["shoulder"] - cen("Shoulder_Joint_Prosthetic_Mat_0")).length * 1000, 1),
            "wrist_to_wrist_piece_centre": round((part["pos"]["wrist"] - cen("Wrist_Prosthetic_Mat_0")).length * 1000, 1)}
    L.OUT["anchors"] = anchors
    L.OUT["anchor_to_joint_pieces_mm"] = dist
    L.check("anchors sit where the pieces meet: shoulder at the disc/upper-arm seam, elbow on the hinge, wrist at the forearm/hand seam (mm; the review had 84, 0 and 221)", dist["shoulder_to_seam"] < 20.0 and dist["elbow_to_hinge_centre"] < 1.0 and dist["wrist_to_hand_seam"] < 60.0, **dist)
    # --- navigation during adjust
    w, a = L.area3d(); r = L.region(a, 'WINDOW'); rv = r.data
    q0 = rv.view_rotation.copy()
    cx, cy = 600, 560
    L.send('MOUSEMOVE', 'NOTHING', cx, cy); yield L.sleep(0.2)
    L.send('RIGHTMOUSE', 'PRESS', cx, cy); yield L.sleep(0.1)
    for k in range(1, 11):
        L.send('MOUSEMOVE', 'NOTHING', cx + 8 * k, cy - 6 * k); yield L.sleep(0.05)
    L.send('RIGHTMOUSE', 'RELEASE', cx + 80, cy - 60); yield L.sleep(0.6)
    L.OUT["orbit_deg"] = round(q0.rotation_difference(rv.view_rotation).angle * 57.2958, 1)
    L.screenshot("03_orbited")
    q1 = rv.view_rotation.copy()
    L.send('NUMPAD_1', 'PRESS', cx, cy); yield L.sleep(0.1); L.send('NUMPAD_1', 'RELEASE', cx, cy); yield L.sleep(0.7)
    L.OUT["numpad1_deg"] = round(q1.rotation_difference(rv.view_rotation).angle * 57.2958, 1)
    L.check("orbit (right-mouse drag) and numpad 1 work during adjust", L.OUT["orbit_deg"] > 5 and L.OUT["numpad1_deg"] > 5 and A.active(), orbit=L.OUT["orbit_deg"], numpad=L.OUT["numpad1_deg"])
    yield L.sleep(0.4)
    L.screenshot("04_front_again")
    # --- move the elbow handle by the mouse: a short drag; snapped to the middle of the piece under it
    e0 = part["pos"]["elbow"].copy()
    px = L.view_to_window(e0)
    L.send('MOUSEMOVE', 'NOTHING', px[0] + 2, px[1] + 2); yield L.sleep(0.3)
    L.send('MOUSEMOVE', 'NOTHING', *px); yield L.sleep(0.3)
    L.check("the elbow handle highlights under the mouse", A.ADJ.get("hot") is not None, hot=A.ADJ.get("hot"))
    L.send('LEFTMOUSE', 'PRESS', *px); yield L.sleep(0.2)
    tgt = (px[0] + 14, px[1] - 10)
    for k in range(1, 7):
        L.send('MOUSEMOVE', 'NOTHING', px[0] + (tgt[0] - px[0]) * k / 6, px[1] + (tgt[1] - px[1]) * k / 6); yield L.sleep(0.07)
    L.send('LEFTMOUSE', 'RELEASE', *tgt); yield L.sleep(0.5)
    e1 = part["pos"]["elbow"].copy()
    L.OUT["elbow_move"] = dict(before=[round(c, 3) for c in e0], after=[round(c, 3) for c in e1], moved_mm=round((e1 - e0).length * 1000, 1), last=A.ADJ.get("last_drag"))
    L.check("the elbow handle moved (and is marked moved)", (e1 - e0).length > 0.005 and "elbow" in part["moved"], **L.OUT["elbow_move"])
    L.screenshot("05_elbow_moved")
    # --- click an object of the target: it is left out of the parenting (and put back by a second click)
    cand = bpy.data.objects["Hand_Prosthetic_Mat_0"]
    lo_, hi_ = G._bbox(cand)
    pxo = L.view_to_window((lo_ + hi_) / 2)
    o_, d_ = drop.RegionView(r, rv).ray_at((pxo[0] - r.x, pxo[1] - r.y))
    hit_name = placement.all_hits(bpy.context.evaluated_depsgraph_get(), o_, d_, 1e4)[0]["obj"].name
    L.send('MOUSEMOVE', 'NOTHING', *pxo); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', *pxo); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', *pxo); yield L.sleep(0.6)
    L.check("a click on a piece took it out of the parenting set", A.ADJ.get("toggled") == (hit_name, False) and not A.ADJ["objs"][hit_name], toggled=A.ADJ.get("toggled"), hit=hit_name)
    L.screenshot("05b_piece_left_out")
    L.send('LEFTMOUSE', 'PRESS', *pxo); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', *pxo); yield L.sleep(0.6)
    L.check("a second click put it back", A.ADJ["objs"][hit_name] and all(A.ADJ["objs"].values()), toggled=A.ADJ.get("toggled"))
    # --- Build (header button)
    bx, by = BUILD_BTN
    L.send('MOUSEMOVE', 'NOTHING', bx, by); yield L.sleep(0.5)
    L.screenshot("05c_over_build")
    L.send('LEFTMOUSE', 'PRESS', bx, by); yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'RELEASE', bx, by)
    yield L.until(lambda: not A.active(), 4.0)
    if A.active():
        L.log("the first click on Build did not take; clicking again")
        L.OUT["build_clicks"] = 2
        L.send('LEFTMOUSE', 'PRESS', bx, by); yield L.sleep(0.1)
        L.send('LEFTMOUSE', 'RELEASE', bx, by)
        yield L.until(lambda: not A.active(), 6.0)
    yield L.sleep(0.8)
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    L.check("Build made the bones", len(rigs) == 1 and not A.active(), armatures=[o.name for o in rigs], adjusting=A.active())
    if not rigs:
        return
    rig = rigs[0]
    L.screenshot("06_built")
    bpy.context.view_layer.update()
    parented_top = [o for o in bpy.data.objects if o.parent == rig and o.parent_type == 'BONE']
    def under(o):
        while o.parent:
            if o.parent == rig:
                return True
            o = o.parent
        return False
    n_under = sum(1 for p_ in pieces if under(p_))
    worst = max(max(abs(a_ - b_) for r0, r1 in zip(Matrix(before[p_.name][2]), p_.matrix_world) for a_, b_ in zip(r0, r1)) for p_ in pieces)
    L.OUT["parenting"] = dict(pieces_following_the_rig=n_under, subtree_tops=[(o.name, o.parent_bone) for o in parented_top], world_matrix_max_abs=worst)
    L.check("28 pieces hang from the bones (through %d sub-tree tops) and none moved when parented" % len(parented_top), n_under == 28 and worst < 1e-4, **L.OUT["parenting"])
    # --- pose elbow and wrist controls
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones
    pb["ik_hand.R"]["ik"] = 0.0
    names = {n: n for n in pb.keys()}
    suf = [n for n in pb.keys() if n.startswith("fk_forearm")][0].replace("fk_forearm", "")
    rig.update_tag(); bpy.context.view_layer.update()
    rest_world = {p_.name: p_.matrix_world.copy() for p_ in pieces}
    pbn = pb["fk_forearm" + suf]; pbn.rotation_mode = 'XYZ'; pbn.rotation_euler = (0.7, 0.0, 0.0)
    pbw = pb["fk_hand" + suf]; pbw.rotation_mode = 'XYZ'; pbw.rotation_euler = (0.0, 0.9, 0.0)
    rig.update_tag(); bpy.context.view_layer.update()
    yield L.sleep(0.8)
    L.screenshot("07_posed")
    # each piece is rigid with the deform bone it hangs from: the change of one deform bone (posed matrix times the inverse of its rest matrix) must explain its move
    deform = [b.name for b in rig.data.bones if b.use_deform]
    worst_mm, moved = 0.0, 0
    chg = {}
    for bn in deform:
        b = rig.data.bones[bn]
        chg[bn] = rig.matrix_world @ pb[bn].matrix @ b.matrix_local.inverted() @ rig.matrix_world.inverted()
    unexplained = []
    for p_ in pieces:
        m1 = p_.matrix_world
        best = min((max(abs(a_ - b_) for r0, r1 in zip(chg[bn] @ rest_world[p_.name], m1) for a_, b_ in zip(r0, r1)) for bn in deform))
        worst_mm = max(worst_mm, best * 1000)
        if best > 1e-4:
            unexplained.append(p_.name)
        mv = (m1.translation - rest_world[p_.name].translation).length * 1000
        moved += mv > 1.0
    hash1 = {o.name: vhash(o) for o in pieces}
    L.OUT["pose"] = dict(pieces_moved=moved, pieces_static=len(pieces) - moved, rigid_with_a_deform_bone_max_mm=round(worst_mm, 5), unexplained=unexplained, vertex_data_changed=sum(1 for k in hash0 if hash0[k] != hash1[k]))
    L.check("posed elbow and wrist: every piece moves rigidly with one deform bone (max deviation mm) and no piece's own vertex data changed", not unexplained and L.OUT["pose"]["vertex_data_changed"] == 0 and moved >= 20, **L.OUT["pose"])
    pbn.rotation_euler = (0, 0, 0); pbw.rotation_euler = (0, 0, 0)
    bpy.ops.object.mode_set(mode='OBJECT')
    # --- undo restores the parents
    with L.override():
        bpy.ops.ed.undo()
    yield L.sleep(1.0)
    pieces = [bpy.data.objects[n] for n in before]          # an undo reloads the data: fetch the objects again
    bad = [p_.name for p_ in pieces if (p_.parent.name if p_.parent else None, p_.parent_type) != before[p_.name][:2]]
    L.check("one undo restores every piece's old parent and no armature is left", not bad and not [o for o in bpy.data.objects if o.type == 'ARMATURE'], parents_differ=bad[:5], armatures=[o.name for o in bpy.data.objects if o.type == 'ARMATURE'])
    L.screenshot("08_after_undo")

L.run(test, limit=170.0)
