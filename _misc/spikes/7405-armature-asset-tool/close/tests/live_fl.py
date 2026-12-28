# SPDX-License-Identifier: GPL-2.0-or-later
"""Flat character in a real window: Add > Armature Assets, drop spine, arm, leg; drag a handle of the second and third drop first thing; a single click on another
limb's piece changes nothing, a double click switches; a click on the active limb's piece takes it out and in; a handle over a piece moves, the piece stays; Build,
one Ctrl+Z. Then UI scale 1.25, a narrow view, sidebar and tool settings hidden. run_t.ps1 -Script live_fl.py -Tag fl -Blend blend\\simple\\flat_image.blend"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L
import live_e as E
import bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A, editor, overlay, tool, hint
from live_t_common import *

T = json.load(open(os.path.join(L.W, "blend", "simple", "flat_image.json")))


def on_limb(limb, i=0, f=0.55):
    n = list(T["joints"][limb])
    return Vector(T["joints"][limb][n[i]]).lerp(Vector(T["joints"][limb][n[i + 1]]), f)


def chosen():
    return {p["label"]: sorted(p["model"]["chosen"]) for p in A.pending_new() if p.get("model") is not None}


def positions():
    return {(p["uid"], n): v.copy() for p in A.parts() for n, v in p["pos"].items()}


def same(a):
    b = positions()
    return all((b[k] - v).length < 1e-6 for k, v in a.items())


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    yield from L.frame_on(meshes, height_px=430, centre_px=(520, 465))
    yield from E.add_armature_assets()
    yield L.sleep(1.0)
    rig = bpy.context.edit_object
    L.check("tool on", rig is not None and tool.tool_on(bpy.context))
    yield from L.frame_on(meshes, height_px=420, centre_px=(520, 470))
    torso = next(o for o in meshes if "torso" in o.name.lower())
    c = sum((torso.matrix_world @ Vector(v) for v in torso.bound_box), Vector()) / 8
    yield from drop_tile("spine", rpos(c))
    L.check("spine waits", len(A.pending_new()) == 1, parts=[p["label"] for p in A.parts()])
    yield from drop_tile("arm", rpos(on_limb("arm.L")))
    L.check("arm waits", len(A.pending_new()) == 2, parts=[p["label"] for p in A.parts()])
    if len(A.pending_new()) < 2:
        return
    arm = A.current()
    n = arm["joint_names"][2]
    p0, b, ch = handle(arm["uid"], n), arm["pos"][n].copy(), chosen()
    yield from drag(p0, (p0[0] + 25, p0[1]))
    L.check("second drop: first drag moves the handle, no piece toggled", (A.part(arm["uid"])["pos"][n] - b).length > 0.01 and chosen() == ch, d=round((A.part(arm["uid"])["pos"][n] - b).length, 4))
    L.screenshot("01_second_dragged")
    yield from drop_tile("leg", rpos(on_limb("leg.L")))
    L.check("leg waits", len(A.pending_new()) == 3, parts=[p["label"] for p in A.parts()])
    leg = A.current()
    n = leg["joint_names"][1]
    p0, b, ch = handle(leg["uid"], n), leg["pos"][n].copy(), chosen()
    yield from drag(p0, (p0[0] + 25, p0[1]))
    L.check("third drop: first drag moves the handle, no piece toggled", (A.part(leg["uid"])["pos"][n] - b).length > 0.01 and chosen() == ch, d=round((A.part(leg["uid"])["pos"][n] - b).length, 4))
    L.screenshot("02_third_dragged")
    arm = next(p for p in A.pending_new() if p["variant"] == "arm")
    # a piece of the arm while the leg is active
    at = rpos(on_limb("arm.L", 0, 0.45))
    ch, pos = chosen(), positions()
    L.send('MOUSEMOVE', 'NOTHING', *at)
    yield L.sleep(0.8)
    h = hint_now()
    L.check("hover over another limb's piece says double-click", h["lit"] == 'other' and any("Double-click to switch to Arm" in x for x in h["lines"]), lit=h["lit"], lines=h["lines"])
    L.screenshot("03_other_piece_hover")
    yield from E.click(at)
    L.check("single click on another limb's piece: nothing changes", A.ADJ["sel"] == leg["uid"] and chosen() == ch and same(pos), sel=A.ADJ["sel"], chosen=chosen())
    yield L.sleep(0.8)
    yield from E.click(at, shift=True)
    L.check("shift click on another limb's piece: nothing changes", A.ADJ["sel"] == leg["uid"] and chosen() == ch and same(pos))
    yield L.sleep(0.8)
    yield from dbl(at)
    L.check("double click on a piece switches", A.ADJ["sel"] == arm["uid"] and chosen() == ch, sel=A.ADJ["sel"], want=arm["uid"])
    L.screenshot("04_switched")
    # click a piece of the active limb: out and in
    j = arm["joint_names"]
    at = rpos(on_limb("arm.L", 2, 0.6))
    yield L.sleep(0.8)
    before = chosen()["Arm.L"]
    yield from E.click(at)
    after = chosen()["Arm.L"]
    L.check("click on the active limb's piece takes it out or in", after != before, before=before, after=after, lit=hint_now()["lit"])
    L.screenshot("05_piece_out")
    yield L.sleep(0.8)
    at = rpos(on_limb("arm.L", 2, 0.95))          # the joints moved up to the forearm's end: a press there would be the handle's
    yield from E.click(at)
    L.check("and back", chosen()["Arm.L"] == before, now=chosen()["Arm.L"])
    # Build (the question about parents is answered in the strip)
    yield from E.key('RET', 800, 300)
    yield L.sleep(1.0)
    if A.ADJ.get("ask_parent"):
        L.screenshot("06_parent_question")
        yield from E.click(button_at("Replace"))
    yield L.sleep(2.0)
    yield from back()
    rig = bpy.context.edit_object
    L.check("built", rig is not None and len(A.asset_colls(rig)) == 3, colls=rig and [c.name for c in A.asset_colls(rig)], mode=bpy.context.mode)
    L.screenshot("07_built")
    names = [o.name for o in meshes]
    parented = sum(1 for n in names if bpy.data.objects[n].parent_type == 'BONE')
    yield from E.key('Z', 800, 300, ctrl=True)
    yield L.sleep(2.0)
    rig = bpy.context.edit_object
    left = sum(1 for n in names if bpy.data.objects[n].parent_type == 'BONE')
    L.check("one ctrl z takes the build back", rig is not None and not A.asset_colls(rig) and left == 0, parented_built=parented, parented_after=left, mode=bpy.context.mode)
    yield from E.key('Z', 800, 300, ctrl=True, shift=True)
    yield L.sleep(2.0)
    rig = bpy.context.object
    L.check("redo", rig is not None and len(A.asset_colls(rig)) == 3 and sum(1 for n in names if bpy.data.objects[n].parent_type == 'BONE') == parented)
    yield from back()
    # UI scale 1.25, narrow view, sidebar and tool settings hidden
    bpy.context.preferences.view.ui_scale = 1.25
    yield L.sleep(1.5)
    h = hint_now()
    L.check("scale 1.25: strip inside the view, under the headers", strip_ok(h), rect=h["rect"], top=h["top"], region=h["region"], free=h["free"])
    L.screenshot("08_scale125")
    bpy.context.preferences.view.ui_scale = 1.0
    w, a = L.area3d()
    with bpy.context.temp_override(window=w, area=a, region=L.region(a, 'WINDOW')):
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.52)
    yield L.sleep(1.5)
    h = hint_now()
    L.check("narrow view: strip inside", strip_ok(h), rect=h and h["rect"], region=h and h["region"], free=h and h["free"])
    L.screenshot("09_narrow")
    w, a = L.area3d()
    a.spaces.active.show_region_ui = False
    a.spaces.active.show_region_tool_header = False
    yield L.sleep(1.0)
    h = hint_now()
    L.check("sidebar and tool settings hidden: strip inside", strip_ok(h), rect=h and h["rect"], region=h and h["region"])
    L.screenshot("10_hidden")


def strip_ok(h):
    if not h:
        return False
    x0, y0, x1, y1 = h["rect"]
    left, free = h["free"]
    return x0 >= left - 1 and x1 <= left + free + 1 and y1 <= h["top"] + 1 and y0 > 0


L.run(test)
