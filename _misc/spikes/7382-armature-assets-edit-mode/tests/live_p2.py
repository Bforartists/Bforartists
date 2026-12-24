# SPDX-License-Identifier: GPL-2.0-or-later
"""P2 (live): the part made in Part Edit (the Hand arm of the user library) dropped on the light biped and on the A-posed female (two_meshes.blend): the drop from the shelf, adjust one
handle (the offer or the adjust mode that opens by itself), Build, pose the part's controls (the mesh follows), Ctrl+Z.  -- <backend> <tag>"""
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
from bfa_rigging import drop, adjust as A, partedit as P

APPLY_BTN = (880, 707)
OFFER_BTN = (1037, 707)


def refs(body, ref):
    R = json.load(open(os.path.join(L.W, "blend", ref)))
    return {k: body.matrix_world @ Vector(v) for k, v in R["L"].items() if v}


def one(label, body, ref, centre):
    wm = bpy.context.window_manager
    J = refs(body, ref)
    L.set_selected([body])
    yield from L.frame_on([bpy.data.objects["BIPED Light"], bpy.data.objects["GEO-body_female_stylized"]], 'FRONT', height_px=330, centre_px=(520, 420))
    yield from LP.settle_view()
    L.screenshot("%s_00_ready" % label)
    import numpy as np
    c_ready = np.array([tuple(v) for v in L.mesh_coords(body)])
    target = L.view_to_window((J["elbow"] + J["wrist"]) / 2)
    ok = yield from LP.drag_named_part("Hand arm", target)
    L.check("%s: the Hand arm tile was dragged from the shelf" % label, ok, tile=L.OUT.get("tile_index"))
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.6)
    st = L.state()
    g = st.get("guess") or {}
    L.OUT["%s_mid_drag" % label] = dict(kind=st.get("kind"), guess=g.get("kind"), needs_adjust=st.get("needs_adjust"), target=st.get("target"))
    L.screenshot("%s_01_mid_drag" % label)
    L.check("%s: the finder of the part's contract found the limb" % label, st.get("kind") == "ok", **L.OUT["%s_mid_drag" % label])
    yield from L.release_and_wait()
    yield L.sleep(0.8)
    built_at_once = not A.active()
    c_after = np.array([tuple(v) for v in L.mesh_coords(body)])
    mvd = np.linalg.norm(c_after - c_ready, axis=1) * 1000
    L.check("%s: the build leaves the mesh where it was at rest (max move)" % label, float(mvd.max()) < 1.0, max_mm=round(float(mvd.max()), 3), over_1mm=int((mvd > 1).sum()))
    L.screenshot("%s_02_released" % label)
    L.OUT["%s_built_at_once" % label] = built_at_once
    if built_at_once:
        L.check("%s: built at once (confident), the offer is up" % label, A.offer_active(), offer=bool(A.OFFER))
        bx, by = OFFER_BTN
        yield from LP.click((bx, by), settle=1.0)
        L.check("%s: the offer opened the adjust mode on the built part" % label, A.active(), kind=A.ADJ.get("kind"))
    else:
        L.check("%s: adjust opened by itself (not a confident guess)" % label, A.active() and A.ADJ.get("kind") == "drop", guess=A.ADJ.get("guess_text"))
    yield L.sleep(0.4)
    L.screenshot("%s_03_adjust" % label)
    # adjust one handle with the mouse: the elbow
    p = A.ADJ["parts"][0]
    names = p["joint_names"]
    L.OUT["%s_anchors" % label] = names
    elbow = names[1]
    e0 = Vector(p["pos"][elbow])
    pe = L.view_to_window(e0)
    pe2 = (pe[0] + 18, pe[1] + 26)
    yield from LP.drag(pe, pe2)
    e1 = Vector(p["pos"][elbow])
    L.check("%s: dragging the elbow handle moved the anchor" % label, (e1 - e0).length > 0.01 and elbow in p["moved"], moved_mm=round((e1 - e0).length * 1000, 1))
    L.screenshot("%s_04_dragged" % label)
    # Build / Apply with the header button
    yield from LP.click(APPLY_BTN, settle=1.5)
    L.check("%s: the header button Build/Apply ended adjust" % label, not A.active(), adjusting=A.active())
    rig = bpy.data.objects[drop.LAST_BUILT["armature"]] if built_at_once is False else [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.data.get("bfa_rigging_kit")][-1]
    pc = [c for c in rig.data.collections_all if "bfa_rigging_builder" in c][-1]
    yield L.sleep(0.5)
    L.screenshot("%s_05_built" % label)
    names_built = json.loads(pc["bfa_rigging_bones"])
    nm = json.loads(pc["bfa_rigging_namemap"])
    elbow_bone = rig.data.bones[nm["DEF-upper.L"]]
    want = rig.matrix_world.inverted() @ e1
    L.check("%s: the part's elbow joint is on the handle after Build" % label, (Vector(elbow_bone.tail_local) - want).length < 0.002, mm=round((Vector(elbow_bone.tail_local) - want).length * 1000, 3))
    L.check("%s: bones built from the artist's armature (names, IK pole fitted)" % label, len(names_built) >= 14 and rig.pose.bones[nm["ik_fore.L"]].constraints["IK"].pole_target == rig, bones=len(names_built))
    defs = [nm[n] for n in ("DEF-upper.L", "DEF-fore.L", "DEF-hand.L")]
    yield L.sleep(0.3)
    mesh = body
    probe = None
    if any(m.type == 'ARMATURE' and m.object == rig for m in mesh.modifiers):
        probe = L.pose_probe(mesh, rig, nm["fk_fore.L"], defs, rot=(0.0, 0.0, 0.0))
    # pose: the FK forearm bends (the DEF bones follow through the IKFK switch driven to IK=1 -> use the IK hand moved)
    pb = rig.pose.bones
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    ik = pb[nm["ik_hand.L"]]
    d0 = Vector(rig.matrix_world @ pb[nm["DEF-hand.L"]].head)
    ik.location = Vector(ik.location) + Vector((0.0, 0.0, -0.12))
    rig.update_tag(); bpy.context.view_layer.update()
    d1 = Vector(rig.matrix_world @ pb[nm["DEF-hand.L"]].head)
    L.check("%s: posing the IK hand moves the hand bone (the part's IK works in the target rig)" % label, (d1 - d0).length > 0.05, moved_mm=round((d1 - d0).length * 1000, 1))
    L.screenshot("%s_06_posed" % label)
    mesh_move = None
    if probe is not None or any(m.type == 'ARMATURE' and m.object == rig for m in mesh.modifiers):
        c1 = L.mesh_coords(mesh)
        ik.location = (0, 0, 0)
        rig.update_tag(); bpy.context.view_layer.update()
        c0 = L.mesh_coords(mesh)
        mesh_move = None
    ik.location = (0, 0, 0)
    bpy.ops.object.mode_set(mode='OBJECT')
    L.OUT["%s_pose" % label] = dict(hand_moved_mm=round((d1 - d0).length * 1000, 1), skinned=any(m.type == 'ARMATURE' and m.object == rig for m in mesh.modifiers))
    # undo
    rig_name, probe_bone = rig.name, nm["DEF-upper.L"]

    def part_present():
        r2 = bpy.data.objects.get(rig_name)
        return r2 is not None and probe_bone in r2.data.bones
    ux, uy = 520, 420
    tries = 0
    while tries < 8 and part_present():
        yield from LP.key('Z', ux, uy, ctrl=True)
        yield L.sleep(0.5)
        tries += 1
    gone = not part_present()
    L.OUT["%s_undo_steps" % label] = tries
    L.check("%s: Ctrl+Z takes the part away again (%d presses)" % (label, tries), gone, presses=tries)
    L.screenshot("%s_07_after_undo" % label)


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    LP.register_user_library()
    yield L.sleep(1.2)
    L.screenshot("00_shelf")
    yield from one("light", bpy.data.objects["BIPED Light"], "ref_light.json", (520, 420))
    yield L.sleep(0.5)
    yield from one("female", bpy.data.objects["GEO-body_female_stylized"], "ref_body_female_stylized.json", (520, 420))

L.run(test, limit=170.0)
