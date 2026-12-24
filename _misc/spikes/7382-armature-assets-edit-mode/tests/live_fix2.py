# SPDX-License-Identifier: GPL-2.0-or-later
"""FIX2 (live, #7324 fix round). Part A: Flip bend in the adjust header options turns the bend side of a built chain part (the arrow shows the side). Part B: Mark as Part on a leg cut from a
rig lists what points outside it in plain words and offers Keep and warn / Remove them. -- <backend> <tag> [a|b]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_p as LP
import bpy
from mathutils import Vector
from bfa_rigging import partedit as P, adjust as A, drop, contract as C

WHICH = L.ARGS[2] if len(L.ARGS) > 2 else "a"
OPTIONS_BTN = (1040, LP.sy(93))
FLIP_ITEM = (1050, LP.sy(223))          # the Flip bend entry of the options popover (read off 03_options)
DLG_MARK = (729, LP.sy(171))          # the Mark as Part button of the outside-references question (read off 11_outside_question)
DLG_REMOVE = (897, LP.sy(141))          # the "Remove them" choice


def part_a():
    body = bpy.data.objects["BIPED Light"]
    R = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in R["L"].items() if v}
    L.set_selected([body])
    yield from L.frame_on([body, bpy.data.objects["GEO-body_female_stylized"]], 'FRONT', height_px=330, centre_px=(520, 420))
    yield from LP.settle_view()
    ok = yield from LP.drag_named_part("Hand arm", L.view_to_window((J["elbow"] + J["wrist"]) / 2))
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.5)
    yield from L.release_and_wait()
    yield L.sleep(1.0)
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.data.get("bfa_rigging_kit"))
    pc = next(c for c in rig.data.collections_all if c.get("bfa_rigging_builder") == "armature")
    nm = json.loads(pc["bfa_rigging_namemap"])

    def pole_side():
        pole = rig.matrix_world @ rig.data.bones[nm["pole.L"]].head_local
        elbow = rig.matrix_world @ rig.data.bones[nm["DEF-fore.L"]].head_local
        return round((pole - elbow).y, 3)
    s0 = pole_side()
    yield from LP.click((1037, 707), settle=1.0)          # the offer: Adjust
    L.check("adjust opened on the built part", A.active())
    L.screenshot("02_adjust_arrow")
    yield from LP.click(OPTIONS_BTN, settle=0.8)
    L.screenshot("03_options")
    yield from LP.click(FLIP_ITEM, settle=0.8)
    p = A.ADJ["parts"][0]
    L.check("Flip bend (clicked in the adjust header options) flipped the part's bend side", bool(p.get("flip_bend")), flip=p.get("flip_bend"))
    L.screenshot("04_flipped_arrow")
    L.send('ESC', 'PRESS', *OPTIONS_BTN)
    yield L.sleep(0.4)
    x = yield from LP.click_header_green("fix2")
    yield L.sleep(1.0)
    s1 = pole_side()
    L.check("Apply rebuilt in place with the other bend side: the pole is on the other side of the elbow (y offset m)", s0 * s1 < 0, before=s0, after=s1)
    L.screenshot("05_after_apply")


def part_b():
    rig = bpy.data.objects["Leg Rigify L"]
    for k in ("bfa_rigging_part", "bfa_rigging_part_version"):
        if k in rig.keys():
            del rig[k]
    L.set_selected([rig])
    pts = [rig.matrix_world @ b.head_local for b in rig.data.bones] + [rig.matrix_world @ b.tail_local for b in rig.data.bones]
    yield from LP.frame_points(pts, 430, (470, 420), rot=(1.2, 0.0, 0.3))
    yield from LP.settle_view()
    yield from LP.click((1068, LP.sy(337)), settle=0.5)
    with L.override():
        bpy.ops.bfa_rig.part_make()
    yield L.sleep(1.0)
    L.screenshot("10_cut_leg_guess")
    yield from LP.click(LP.hdr("mark"), settle=1.0)
    L.screenshot("11_outside_question")
    L.check("Mark as Part on the cut leg opened the question about what points outside (nothing marked yet)", P.active() and rig.asset_data is None, active=P.active())
    L.OUT["outside_lines"] = list(getattr(bpy.types.WindowManager, "bfa_rig_pe_name", None) and [] or [])
    yield from LP.click(DLG_REMOVE, settle=1.2)
    L.screenshot("12_remove_chosen")
    L.send("MOUSEMOVE", "NOTHING", *DLG_MARK)
    yield L.sleep(0.5)
    yield from LP.key("RET", DLG_MARK[0], DLG_MARK[1])          # Enter confirms the question (the button under the mouse)
    yield L.sleep(1.0)
    L.check("the part was marked with the policy Remove them", not P.active() and rig.asset_data is not None and C.read(rig)["builder"]["payload"].get("outside") == "remove", policy=C.read(rig)["builder"]["payload"].get("outside") if C.has(rig) else None)
    L.screenshot("13_marked")


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    LP.register_user_library()
    yield L.sleep(1.0)
    yield from (part_a() if WHICH == "a" else part_b())

L.run(test, limit=120.0)
