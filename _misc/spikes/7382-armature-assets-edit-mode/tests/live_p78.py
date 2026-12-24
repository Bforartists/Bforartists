# SPDX-License-Identifier: GPL-2.0-or-later
"""P7 and P8 (live): the shelf's context menu. P7: Edit Part on the Hand arm of the user library (a copy opens in Part Edit), a joint is moved to another bone end by dragging its handle, the
part is marked again under a new name and dropped again. P8: Edit Part on the shipped Part Arm: read-only notice, Duplicate to edit makes an armature part from it. -- <backend> <tag>"""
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

EDIT_ITEM_DY = -60        # the "Edit Part" entry of the shelf context menu: pixels below/above the right-click (set from the calibration screenshot)


def tile_index(name):
    """which tile is `name`: found by the right-click context menu's asset... the tiles are in this order for the live library (found in P2 to P6: Hand arm 0, shipped arm 1, leg 2, spine 3, Rigify leg 4, Tail six 5, Torso 6)"""
    return {"Hand arm": 0, "Part Arm": 1, "Part Leg": 2, "Part Spine": 3, "Rigify leg": 4, "Tail six": 5, "Torso simple": 6}[name]


def rclick(p, settle=0.9):
    L.send('MOUSEMOVE', 'NOTHING', p[0] + 2, p[1] + 2)
    yield L.sleep(0.2)
    L.send('MOUSEMOVE', 'NOTHING', *p)
    yield L.sleep(0.3)
    L.send('RIGHTMOUSE', 'PRESS', *p)
    yield L.sleep(0.1)
    L.send('RIGHTMOUSE', 'RELEASE', *p)
    yield L.sleep(settle)


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    LP.register_user_library()
    yield L.sleep(1.2)
    body = bpy.data.objects["BIPED Light"]
    L.set_selected([body])
    yield from L.frame_on([body, bpy.data.objects["GEO-body_female_stylized"]], 'FRONT', height_px=330, centre_px=(520, 420))
    yield from LP.settle_view()
    WHICH = L.ARGS[2] if len(L.ARGS) > 2 else "p7"
    if WHICH == "p7":
        yield from p7(body)
    else:
        yield from p8(body)


def p7(body):
    tp = L.shelf_item_pos(tile_index("Hand arm"))
    yield from rclick(tp)
    L.screenshot("p7_00_context_menu")
    L.OUT["tile_pos"] = tp
    L.OUT["calibrate"] = True
    # the menu opens at the cursor: "Place Part" first, "Edit Part" second; the second entry is about 22 px below the first
    ex, ey = tp[0] + 45, tp[1] - 23
    yield from LP.click((ex, ey), settle=1.0)
    L.check("P7: Edit Part from the shelf's context menu opened Part Edit on a copy of the library part", P.active() and not P.PE["readonly"] and P.PE["c"]["name"] == "Hand arm", active=P.active(), part_name=P.PE.get("c", {}).get("name"))
    L.screenshot("p7_01_part_edit_open")
    if not P.active():
        return
    rig = P.rig_of()
    v = P.view()
    L.check("P7: the joints and the socket of the part are there", len(v["joints"]) == 4 and len(v["sockets"]) == 1, joints=[j["id"] for j in v["joints"]], sockets=[s["id"] for s in v["sockets"]])
    # frame the part and drag the last joint's handle to another bone end
    pts = [rig.matrix_world @ b.head_local for b in rig.data.bones] + [rig.matrix_world @ b.tail_local for b in rig.data.bones]
    yield from LP.frame_points(pts, 430, (470, 430))
    yield from LP.settle_view()
    tip = v["joints"][3]
    p_tip = LP.end_px(rig, tip["bone"], tip["end"])
    cand = [(n, e, p) for n, e, p in P.candidates() if n == "span.L" and e == "tail"] or P.candidates()[:1]
    cn, ce, cp = cand[0]
    p_dot = L.view_to_window(cp)
    L.screenshot("p7_02_before_drag")
    yield from LP.drag(p_tip, p_dot, steps=12)
    j3 = P.view()["joints"][3]
    L.check("P7: dragging the last joint's handle onto another bone end rebinds it (snaps to the end)", (j3["bone"], j3["end"]) == (cn, ce), joint=j3, wanted=(cn, ce))
    L.screenshot("p7_03_rebound")
    P.PE["c"]["name"], P.PE["c"]["label"] = "Hand arm v2", "Hand arm v2"
    P.sync_props()
    yield from LP.click(LP.hdr("mark"), settle=1.5)          # Mark as Part
    L.check("P7: marked again as a part under the new name", not P.active() and rig.asset_data is not None and rig.name == "Hand arm v2", asset_name=rig.name)
    yield L.sleep(0.8)
    L.screenshot("p7_04_remarked")
    c2 = C.read(rig)
    L.check("P7: the contract holds the moved joint", c2["variants"][0]["joints"][3]["bone"] == cn, joints=[(j["id"], j["bone"], j["end"]) for j in c2["variants"][0]["joints"]])
    # drop it again: the new tile (the part is in the current file now)
    R = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in R["L"].items() if v}
    L.set_selected([body])
    yield from L.frame_on([body, bpy.data.objects["GEO-body_female_stylized"]], 'FRONT', height_px=330, centre_px=(520, 420))
    yield from LP.settle_view()
    ok = yield from LP.drag_named_part("Hand arm v2", L.view_to_window((J["elbow"] + J["wrist"]) / 2))
    L.check("P7: the re-marked part is in the shelf and can be dragged", ok, tile=L.OUT.get("tile_index"))
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.5)
    L.screenshot("p7_05_drop_again")
    yield from L.release_and_wait()
    yield L.sleep(1.0)
    how = yield from LP.build_released("p7")
    rig2 = next((o for o in bpy.data.objects if o.type == 'ARMATURE' and o.data.get("bfa_rigging_kit")), None)
    L.check("P7: dropped again: a rig was built from the changed part", rig2 is not None, how=how)
    if rig2 is not None:
        pc = next(c for c in rig2.data.collections_all if c.get("bfa_rigging_builder") == "armature")
        L.check("P7: the built part records the changed contract (hand tip bound to the moved bone end)", json.loads(pc["bfa_rigging_contract"])["variants"][0]["joints"][3]["bone"] == cn, bone=json.loads(pc["bfa_rigging_contract"])["variants"][0]["joints"][3]["bone"])


def p8(body):
    L.set_selected([body])
    yield L.sleep(0.5)
    tp = L.shelf_item_pos(tile_index("Part Arm"))
    L.OUT["shipped_tile"] = tp
    yield from rclick(tp)
    L.screenshot("p8_00_context_menu")
    yield from LP.click((tp[0] + 45, tp[1] - 23), settle=1.0)
    L.check("P8: Edit Part on the shipped Part Arm opens read-only with a notice", P.active() and P.PE["readonly"] and "read-only" in P.PE["notice"], active=P.active(), notice=P.PE.get("notice"))
    L.screenshot("p8_01_readonly")
    if P.active() and P.PE["readonly"]:
        cc = P.PE["c"]
        L.check("P8: the shipped part's joints and plug are shown", [j["id"] for j in P.view()["joints"]] and cc["plug"]["accepts"] == ["limb_root", "digit_root"], joints=[j["id"] for j in P.view()["joints"]])
        ok_b, m = P.mark_as_part(bpy.context)
        L.check("P8: Mark as Part is refused on a shipped part", not ok_b, msg=m)
        # Duplicate to edit: the header button (second element of the block)
        x = L.OUT.get("dup_x")
        with L.override():
            pass
        L.OUT["dup_probe"] = "see p8_01_readonly"
        yield from LP.click((950, LP.sy(93)), settle=1.5)
        L.check("P8: Duplicate to edit made an armature part and opened it for editing", P.active() and not P.PE["readonly"] and C.read(P.rig_of())["builder"]["kind"] == "armature", active=P.active(), readonly=P.PE.get("readonly"))
        L.screenshot("p8_02_duplicated")

L.run(test, limit=175.0)
