# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: the closing round's points in a real window, by simulated events, on the flat test character: the hint part above the guide, the tool shelf panels (Edit Mode
only), the Snap button and Ctrl, Build staying in Edit Mode, the make tool's start prompt, state tints and Edit Asset, Test Drop and the way back.
run_live.ps1 -Script live_close.py -Tag close -Blend blend/simple/flat_image.blend [-Extra 1.25]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L
import live_e as E
import bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A, editor, overlay, tool, hint, states, testdrop, partedit, wizard, picture
from live_t_common import *

T = json.load(open(os.path.join(L.W, "blend", "simple", "flat_image.json")))
SCALE = next((float(a) for a in L.ARGS[2:]), 1.0)


def on_limb(limb, i=0, f=0.55):
    n = list(T["joints"][limb])
    return Vector(T["joints"][limb][n[i]]).lerp(Vector(T["joints"][limb][n[i + 1]]), f)


def key(k, at, **kw):
    yield from E.key(k, *at, **kw)


def click(p, **kw):
    yield from E.click(p, **kw)


def hover(p, rest=0.7):
    L.send('MOUSEMOVE', 'NOTHING', p[0] + 2, p[1] + 2)
    yield L.sleep(0.1)
    L.send('MOUSEMOVE', 'NOTHING', *p)
    yield L.sleep(rest)


def words_at():
    """a point on the guide's words"""
    ox, oy = region_origin()
    h = hint_now()
    return (int(ox + h["mark"][2] + 30), int(oy + (h["rect"][1] + h["rect"][3]) / 2))


def cur_tool():
    return tool._tool_idname(bpy.context.workspace)


def panels():
    """which of the kit's panels would show now"""
    out = []
    w, a = L.area3d()
    for name in ("VIEW3D_PT_bfa_rig_tools_build", "VIEW3D_PT_bfa_rig_tools_make", "VIEW3D_PT_bfa_rig_asset", "VIEW3D_PT_bfa_rig_make"):
        cls = getattr(bpy.types, name)
        region = L.region(a, cls.bl_region_type)
        with bpy.context.temp_override(window=w, area=a, region=region, screen=w.screen):
            in_mode = not getattr(cls, "bl_context", "") or bpy.context.mode == 'EDIT_ARMATURE'
            if in_mode and cls.poll(bpy.context):
                out.append(name.replace("VIEW3D_PT_bfa_rig_", ""))
    return out


def shelf(show=True):
    """the tool shelf on its Rig tab"""
    w, a = L.area3d()
    a.spaces.active.show_region_toolbar = show
    yield L.sleep(0.6)
    try:
        L.region(a, 'TOOLS').active_panel_category = "Rig"
    except Exception as e:
        L.log("tab", repr(e))
    yield L.sleep(0.6)


def op(idname, **kw):
    with L.override():
        mod, name = idname.split(".")
        return getattr(getattr(bpy.ops, mod), name)(**kw)


def pick(idname):
    with L.override():
        bpy.ops.wm.tool_set_by_id(name=idname)


def select_bones(names):
    for b in bpy.context.edit_object.data.edit_bones:
        b.select = b.select_head = b.select_tail = b.name in names
    w, a = L.area3d()
    a.tag_redraw()


def meshes_state():
    return {o.name: (o.parent.name if o.parent else None, [m.name for m in o.modifiers], sorted(g.name for g in o.vertex_groups),
                     sum(g.weight for v in o.data.vertices for g in v.groups)) for o in bpy.data.objects if o.type == 'MESH'}


def armatures():
    return sorted(o.name for o in bpy.data.objects if o.type == 'ARMATURE')


def bones():
    rig = bpy.context.edit_object
    return sorted(b.name for b in rig.data.edit_bones) if rig else []


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    if SCALE != 1.0:
        bpy.context.preferences.view.ui_scale = SCALE
        yield L.sleep(1.0)
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    yield from L.frame_on(meshes, height_px=430, centre_px=(560, 465))
    yield from E.add_armature_assets() if SCALE == 1.0 else add_by_op()
    yield L.sleep(1.0)
    rig = bpy.context.edit_object
    L.check("tool on", rig is not None and tool.tool_on(bpy.context), mode=bpy.context.mode)
    w, a = L.area3d()
    a.spaces.active.show_region_ui = False
    yield from shelf()
    yield from L.frame_on(meshes, height_px=420, centre_px=(580, 470))
    L.check("build tool, Edit Mode: its tool shelf panel and no make panel", "tools_build" in panels() and "tools_make" in panels() and "make" not in panels(), panels=panels())
    L.screenshot("00_tools")
    try:          # the two tools' own icons in the tool shelf
        L.region(a, 'TOOLS').active_panel_category = "Tools"
    except Exception as e:
        L.log("tab", repr(e))
    yield L.sleep(0.8)
    L.screenshot("00b_tool_icons")
    yield from shelf()
    torso = next(o for o in meshes if "torso" in o.name.lower())
    c = sum((torso.matrix_world @ Vector(v) for v in torso.bound_box), Vector()) / 8
    yield from drop_tile("spine", rpos(c))
    yield from drop_tile("arm", rpos(on_limb("arm.L")))
    L.check("two assets wait", len(A.pending_new()) == 2, parts=[p["label"] for p in A.parts()])
    if len(A.pending_new()) < 2:
        return

    # ------------------------------------------------------------------ the hint part above the guide
    arm = A.current()
    elbow = arm["joint_names"][1]
    ox, oy = region_origin()
    far = (ox + 500, oy + 620)
    yield from hover(far)
    L.check("away from everything: no hint part", not hint_now()["panel"], panel=hint_now()["panel"])
    yield from hover(handle(arm["uid"], elbow), 0.9)
    h = hint_now()
    g, p = h["rect"], h["panel"]
    L.check("over a handle: one line above the guide, on its left edge, not covering it", bool(p) and p[1] >= g[3] and abs(p[0] - g[0]) <= 1 and p[3] - p[1] < 45 * SCALE, guide=g, panel=p, lit=h["lit"])
    L.check("that line fades like the opened part: closed state, full after a rest", h["alpha"] == 0.0 and h["panel_alpha"] == 1.0, alpha=h["alpha"], panel_alpha=h["panel_alpha"])
    L.screenshot("01_hint_line")
    yield from hover(far, 0.8)
    L.check("away again: faded out", not hint_now()["panel"], panel=hint_now()["panel"])
    yield from hover(words_at(), 0.9)
    h = hint_now()
    g, p = h["rect"], h["panel"]
    L.check("over the guide's words: the keys and the legend, same place", bool(p) and p[1] >= g[3] and abs(p[0] - g[0]) <= 1 and h["alpha"] == 1.0, guide=g, panel=p)
    L.screenshot("02_hint_open")

    # ------------------------------------------------------------------ Snap and Ctrl
    scene = bpy.context.scene
    L.check("Snap is on by default", scene.bfa_rig_snap is True and scene.tool_settings.use_snap is False)

    def moved(mods):
        """drag the elbow 14 px across the arm and report where it ended against where the mouse let go (px), then put it back"""
        p0 = handle(arm["uid"], elbow)
        before = A.part(arm["uid"])["pos"][elbow].copy()
        p1 = (p0[0] + 11, p0[1] + 8)
        yield from drag(p0, p1, **mods)
        end = handle(arm["uid"], elbow)
        off = ((end[0] - p1[0]) ** 2 + (end[1] - p1[1]) ** 2) ** 0.5
        A.part(arm["uid"])["pos"][elbow] = before
        w, a = L.area3d()
        a.tag_redraw()
        yield L.sleep(0.5)
        return off

    yield from moved({})          # a first drag: from then on the joint has the place it started from to snap back to
    on = yield from moved({})
    on_ctrl = yield from moved(dict(ctrl=True))
    L.check("Snap on: the joint snaps back to where it started; Ctrl held: it stays with the mouse", on > 4 and on_ctrl <= 2.5, snap_px=round(on, 1), ctrl_px=round(on_ctrl, 1))
    op("bfa_rig.snap_toggle")
    yield L.sleep(0.4)
    off = yield from moved({})
    off_ctrl = yield from moved(dict(ctrl=True))
    L.check("Snap off: the joint stays with the mouse; Ctrl held: it snaps", scene.bfa_rig_snap is False and off <= 2.5 and off_ctrl > 4, free_px=round(off, 1), ctrl_px=round(off_ctrl, 1))
    L.screenshot("03_snap_off")
    op("bfa_rig.snap_toggle")
    yield L.sleep(0.4)

    # ------------------------------------------------------------------ Build stays in Edit Mode
    yield from hover(far)
    L.log("GUIDE", hint_now()["buttons"], hint_now()["title"])
    yield from click(button_at("Build 2"), settle=2.5)
    built = bones()
    L.check("Build stays in Edit Mode with the Tweak tool", bpy.context.mode == 'EDIT_ARMATURE' and cur_tool() == "builtin.select" and len(built) > 5 and not A.pending_new(),
            mode=bpy.context.mode, tool=cur_tool(), bones=len(built))
    L.check("Tweak: no kit panel but the tool shelf's", panels() == ["tools_build", "tools_make"], panels=panels())
    L.screenshot("04_built")
    yield from key('Z', (ox + 500, oy + 500), ctrl=True)
    yield L.sleep(1.5)
    L.check("Ctrl+Z: back in the build tool, the assets wait", cur_tool() == tool.TOOL_ID and len(A.pending_new()) == 2 and bpy.context.mode == 'EDIT_ARMATURE', tool=cur_tool(), parts=[p["label"] for p in A.parts()])
    yield from key('Z', (ox + 500, oy + 500), ctrl=True, shift=True)
    yield L.sleep(1.5)
    L.check("redo: built, Tweak again", cur_tool() == "builtin.select" and bones() == built and bpy.context.mode == 'EDIT_ARMATURE', tool=cur_tool())

    # ------------------------------------------------------------------ nothing of the two tools outside Edit Mode
    for mode in ('OBJECT', 'POSE'):
        op("object.mode_set", mode=mode)
        yield L.sleep(1.0)
        L.check("%s Mode: no panel of the two tools" % mode.title(), panels() == [], panels=panels(), tool=cur_tool())
        if mode == 'OBJECT':
            L.screenshot("05_object_mode")
    op("object.mode_set", mode='EDIT')
    yield L.sleep(1.0)

    # ------------------------------------------------------------------ make tool: start prompt
    pick(tool.MAKE_ID)
    yield L.sleep(0.8)
    select_bones(())
    yield L.sleep(0.8)
    h = hint_now()
    start = next((x for x in overlay.HIT[L.region(L.area3d()[1], 'WINDOW').as_pointer()] if x[4] == "bfa_rig.make_asset"), None)
    L.check("nothing selected: the guide asks for bones, Start is disabled", "Select the bones you want to make an asset of" in (h["row"] + h["next"]) and start is not None and start[6] is False,
            row=h["row"], next=h["next"], start=start and start[6])
    L.screenshot("06_make_ask")
    arm_bones = sorted(next(e["bones"] for e in states.entries(bpy.context.edit_object) if e["name"] == "Arm.L"))
    select_bones(arm_bones[:1])
    yield L.sleep(0.8)
    h = hint_now()
    L.check("a bone of the built arm: the guide names that asset and offers Edit Asset", "is an asset (saved)" in h["row"] + h["next"] + h["title"], row=h["row"], n=len(arm_bones))
    # bones of one's own, beside the character
    eb = bpy.context.edit_object.data.edit_bones
    prev = None
    for n, hd, tl in (("own_a", (0.72, 0, 1.55), (0.92, 0, 1.56)), ("own_b", (0.92, 0, 1.56), (1.1, 0, 1.54)), ("own_c", (1.1, 0, 1.54), (1.22, 0, 1.53))):
        e = eb.new(n)
        e.head, e.tail = hd, tl
        if prev:
            e.parent, e.use_connect = prev, True
        prev = e
    op("ed.undo_push", message="own bones")
    chain = ["own_a", "own_b", "own_c"]
    select_bones(chain)
    yield L.sleep(0.8)
    h = hint_now()
    L.check("bones selected: the guide counts them", "3 bones selected" in h["row"] + h["next"] + h["title"], row=h["row"], next=h["next"])
    L.screenshot("07_selected")

    # ------------------------------------------------------------------ an asset, its state and Edit Asset
    op("bfa_rig.make_asset")
    yield L.sleep(1.0)
    L.check("Start runs the steps", wizard.active(), step=wizard.active() and wizard.step())
    op("bfa_rig.wizard_leave")
    yield L.sleep(1.0)
    L.check("the details open with the answers", partedit.active())
    if not partedit.active():
        return
    chosen = set(partedit.PE.get("subset") or ())
    ent = states.entries(bpy.context.edit_object)
    L.check("while open: the asset's state is 'being edited'", any(e["state"] == "editing" for e in ent), states=[(e["name"], e["state"], len(e["bones"])) for e in ent])
    L.screenshot("07b_editing")
    before_meshes, before_arms, before_bones = meshes_state(), armatures(), bones()
    own = bpy.context.edit_object.name

    # ------------------------------------------------------------------ the picture is taken when the drag ends
    def capture():
        with L.override():
            bpy.ops.bfa_rig.picture_capture('INVOKE_DEFAULT')
        yield L.sleep(0.6)

    a_, b_ = (ox + 120, oy + 380), (ox + 260, oy + 240)
    picture.clear()
    yield from capture()
    yield from click(a_)
    L.check("Capture: a click without a drag does nothing", bool(picture.CAPTURE["handles"]) and not picture.PICKED["path"])
    yield from drag(a_, b_)
    yield L.sleep(0.8)
    L.check("Capture: taken when the drawn square is let go", not picture.CAPTURE["handles"] and bool(picture.PICKED["path"]), path=os.path.basename(picture.PICKED["path"] or ""))
    picture.clear()
    for cancel in ('ESC', 'RIGHTMOUSE'):
        yield from capture()
        L.send('MOUSEMOVE', 'NOTHING', *a_)
        L.send('LEFTMOUSE', 'PRESS', *a_)
        yield L.sleep(0.2)
        L.send('MOUSEMOVE', 'NOTHING', *b_)
        yield L.sleep(0.3)
        yield from key(cancel, b_)
        L.send('LEFTMOUSE', 'RELEASE', *b_)
        yield L.sleep(0.6)
        L.check("Capture: %s during the drag cancels" % cancel, not picture.CAPTURE["handles"] and not picture.PICKED["path"] and partedit.active())

    # ------------------------------------------------------------------ Test Drop and back
    op("bfa_rig.part_test")
    yield L.sleep(1.5)
    test_rig = bpy.context.edit_object
    L.check("Test Drop: build tool on a marked armature of its own", cur_tool() == tool.TOOL_ID and testdrop.info(test_rig) is not None and test_rig.name != own,
            tool=cur_tool(), rig=test_rig and test_rig.name, arms=armatures())
    spot = rpos(on_limb("arm.R"))
    yield from hover(spot, 1.0)
    yield from click(spot, settle=2.0)
    L.check("the asset is dropped where one clicks and waits", len(A.pending_new()) >= 1, parts=[p["label"] for p in A.parts()], invokes=drop.INVOKES[-1:])
    h = hint_now()
    L.check("the guide says it is a test and offers Back", "Testing asset" in h["title"] and "Back to Make Asset" in h["buttons"], title=h["title"], buttons=h["buttons"])
    L.screenshot("08_test")
    if A.pending_new():
        yield from click(button_at(next(b for b in hint_now()["buttons"] if b.startswith("Build"))), settle=2.5)
        L.log("TEST BUILD", [p["label"] for p in A.parts()], hint_now()["title"])
        L.check("Build in the test: built, still in the test", cur_tool() == tool.TOOL_ID and testdrop.info(bpy.context.edit_object) is not None and not A.pending_new(),
                tool=cur_tool(), bones=len(bones()))
        L.screenshot("09_test_built")
    yield from click(button_at("Back to Make Asset"), settle=2.5)
    L.check("Back: the make tool, the details as they were left", cur_tool() == tool.MAKE_ID and partedit.active() and bpy.context.edit_object.name == own, tool=cur_tool(),
            rig=bpy.context.edit_object and bpy.context.edit_object.name, details=partedit.active())
    L.check("Back: no trace in the armatures, bones and meshes", armatures() == before_arms and bones() == before_bones and meshes_state() == before_meshes,
            arms=armatures(), meshes={k: (before_meshes[k], v) for k, v in meshes_state().items() if before_meshes.get(k) != v})
    L.screenshot("10_back")

    # leaving by another tool
    op("bfa_rig.part_test")
    yield L.sleep(1.5)
    yield from click(rpos(on_limb("arm.R")), settle=2.0)
    if A.pending_new():
        yield from click(button_at(next(b for b in hint_now()["buttons"] if b.startswith("Build"))), settle=2.5)
    pick("builtin.move")
    yield L.sleep(2.0)
    L.check("no drop left waiting after it", not drop._session_handles, handles=len(drop._session_handles))
    L.check("another tool ends the test without a trace", not testdrop.rigs() and armatures() == before_arms and meshes_state() == before_meshes and bones() == before_bones,
            arms=armatures(), tool=cur_tool())
    pick(tool.MAKE_ID)
    yield L.sleep(1.5)
    L.check("the make tool again: the details are back", partedit.active(), tool=cur_tool())
    # a save does not write a test
    op("bfa_rig.part_test")
    yield L.sleep(1.5)
    path = os.path.join(L.W, "tmp", "close_saved_%s.blend" % L.BACKEND)
    op("wm.save_as_mainfile", filepath=path, copy=True)
    yield L.sleep(1.5)
    with bpy.data.libraries.load(path) as (src, _dst):
        inside = list(src.objects)
    L.check("a drop that waited for its click is gone with the test", not drop._session_handles, handles=len(drop._session_handles))
    L.check("a save ends the test first: none in the file", not testdrop.rigs() and not any(n.startswith("Test ") for n in inside), inside=inside)

    # Ctrl+Z out of a test
    pick(tool.MAKE_ID)
    yield L.sleep(1.5)
    op("bfa_rig.part_test")
    yield L.sleep(1.5)
    yield from click(rpos(on_limb("arm.R")), settle=2.0)
    n = 0
    while testdrop.rigs() and n < 6:
        yield from key('Z', (ox + 500, oy + 500), ctrl=True)
        yield L.sleep(1.5)
        n += 1
    L.check("Ctrl+Z out of a test: no trace, no error", not testdrop.rigs() and meshes_state() == before_meshes and armatures() == before_arms and not drop._session_handles,
            presses=n, tool=cur_tool(), arms=armatures())

    # ------------------------------------------------------------------ saved: tints, list, Edit Asset emphasised
    pick(tool.MAKE_ID)
    yield L.sleep(1.0)
    if not partedit.active():
        select_bones(chain)
        op("bfa_rig.part_edit")
        yield L.sleep(1.0)
    op("bfa_rig.part_mark")
    yield L.sleep(1.5)
    L.log("AFTER SAVE", bpy.context.edit_object and bpy.context.edit_object.name, partedit.active(), armatures())
    if partedit.active():
        op("bfa_rig.part_done")
        yield L.sleep(1.0)
    a = L.area3d()[1]
    a.spaces.active.show_region_ui = True
    yield L.sleep(0.6)
    try:
        L.region(a, 'UI').active_panel_category = "Rig"
    except Exception as e:
        L.log("tab", repr(e))
    select_bones(chain[:1])
    yield L.sleep(1.0)
    ent = states.entries(bpy.context.edit_object)
    h = hint_now()
    mine = states.selected_entry(bpy.context)
    L.check("saved: state 'saved', a selected bone of it names the asset and offers Edit Asset", mine is not None and mine["state"] == "saved" and "is an asset (saved)" in h["row"] + h["next"] + h["title"],
            states=[(e["name"], e["state"]) for e in ent], row=h["row"], next=h["next"])
    yield from hover(words_at(), 0.9)
    L.check("legend of the tints", any(str(k).startswith("st_") for k in hint_now()["legend"]), legend=hint_now()["legend"])
    L.screenshot("11_saved_tint_list")
    yield from hover((ox + 500, oy + 620))
    b = bpy.context.edit_object.data.edit_bones["own_c"]
    b.tail = b.tail + Vector((0.03, 0, 0.02))
    a.tag_redraw()
    yield L.sleep(1.0)
    ent = states.entries(bpy.context.edit_object)
    L.check("a moved bone: 'unsaved changes'", any(e["state"] == "changed" for e in ent), states=[(e["name"], e["state"]) for e in ent])
    L.screenshot("12_changed_tint")


def tile_pos(part):          # the shelf's tiles grow with the interface
    w, a = L.area3d()
    r = L.region(a, 'ASSET_SHELF')
    return (int(r.x + (40 + 70 * L.TILE[part]) * SCALE), int(r.y + r.height / 2.0 - 2))


L.tile_pos = tile_pos


def add_by_op():
    with L.override():
        bpy.ops.bfa_rig.armature_assets_add()
    yield L.sleep(1.0)


L.run(test)
