# SPDX-License-Identifier: GPL-2.0-or-later
"""Review of #7405, closing round, in a real window by simulated events, on the flat test character. Parts: undo, cost, files, look, off.
run_live.ps1 -Script c_live.py -Tag c_<part> -Blend blend/simple/flat_image.blend -Extra <part>[,<scale>[,<theme>]]"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "live_close.py")).read().split("def test():")[0].replace("SCALE = next((float(a) for a in L.ARGS[2:]), 1.0)", "SCALE = float(L.ARGS[3]) if len(L.ARGS) > 3 else 1.0"))
exec("def tile_pos(part):" + open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "live_close.py")).read().split("def tile_pos(part):")[1].split("L.run(test)")[0])
PART = L.ARGS[2]
THEME = L.ARGS[4] if len(L.ARGS) > 4 else ""
from bfa_rigging import adjust_ui, contract as C


def st():
    rig = bpy.context.edit_object
    return [(e["name"], e["state"], len(e["bones"])) for e in states.entries(rig)] if rig else None


def assets():
    return sorted(o.name for o in bpy.data.objects if o.asset_data)


def begin(own=True):
    """window ready; `own`: an armature "Own" with a chain of three and one bone beside it, make tool active"""
    yield L.sleep(1.0)
    yield from E.escape_splash()
    if THEME:
        import glob
        f = glob.glob(os.path.join(bpy.utils.resource_path('LOCAL'), "scripts", "presets", "interface_theme", THEME + ".xml"))
        L.log("theme", f)
        with L.override():
            bpy.ops.script.execute_preset(filepath=f[0], menu_idname="USERPREF_MT_interface_theme_presets")
    if SCALE != 1.0:
        bpy.context.preferences.view.ui_scale = SCALE
        yield L.sleep(1.0)
    global meshes
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    if own:
        arm = bpy.data.armatures.new("Own"); ob = bpy.data.objects.new("Own", arm)
        bpy.context.scene.collection.objects.link(ob)
        with L.override():
            bpy.context.view_layer.objects.active = ob; ob.select_set(True)
            bpy.ops.object.mode_set(mode='EDIT')
            prev = None
            for n, hd, tl in (("own_a", (0.72, 0, 1.55), (0.92, 0, 1.56)), ("own_b", (0.92, 0, 1.56), (1.1, 0, 1.54)), ("own_c", (1.1, 0, 1.54), (1.22, 0, 1.53))):
                e = arm.edit_bones.new(n); e.head, e.tail = hd, tl
                if prev:
                    e.parent, e.use_connect = prev, True
                prev = e
            e = arm.edit_bones.new("beside"); e.head, e.tail = (-0.7, 0, 0.2), (-0.7, 0, 0.5)
            bpy.ops.ed.undo_push(message="own bones")
        pick(tool.MAKE_ID)
    else:
        with L.override():
            bpy.ops.bfa_rig.armature_assets_add()
    yield L.sleep(1.0)
    yield from L.frame_on(meshes, height_px=420, centre_px=(580, 470))


CHAIN = ["own_a", "own_b", "own_c"]


def save_chain(name=None):
    select_bones(CHAIN)
    if not partedit.active():
        if states.selected_entry(bpy.context):
            op("bfa_rig.part_edit")
        else:
            op("bfa_rig.make_asset"); yield L.sleep(0.4); op("bfa_rig.wizard_leave")
        yield L.sleep(0.6)
    if name:
        partedit.PE["c"]["name"] = name
    with L.override():
        bpy.ops.bfa_rig.part_mark('INVOKE_DEFAULT', True)          # with an undo step, as a click does
    yield L.sleep(1.2)
    if partedit.active():
        op("bfa_rig.part_done"); yield L.sleep(0.6)


def undo(redo=False):
    ox, oy = region_origin()
    yield from key('Z', (ox + 500, oy + 520), ctrl=True, **(dict(shift=True) if redo else {}))
    yield L.sleep(1.2)


def truthful():
    """what the view says against the file: 'saved' only with a saved asset there"""
    return all(s != "saved" for _n, s, _b in st() or ()) or bool(assets())


def undo_part():
    yield from begin()
    yield from save_chain("Limb")
    L.check("saved from the selected bones", assets() != [] and [s for _n, s, _b in st()] == ["saved"], got=st(), assets=assets(), arms=armatures())
    yield from undo()
    L.log("UNDO1", bpy.context.mode, st(), assets(), armatures(), cur_tool())
    L.check("Ctrl+Z of the save: list and file agree", truthful(), got=st(), assets=assets(), mode=bpy.context.mode)
    yield from undo(True)
    L.log("REDO1", bpy.context.mode, st(), assets(), armatures(), cur_tool())
    L.check("redo: list and file agree", truthful(), got=st(), assets=assets(), mode=bpy.context.mode)
    if bpy.context.mode != 'EDIT_ARMATURE':
        op("object.mode_set", mode='EDIT'); yield L.sleep(0.6)
    pick(tool.MAKE_ID); yield L.sleep(0.6)
    yield from save_chain("Limb")
    n = len(assets())
    yield from save_chain()
    L.check("saved again: one asset", len(assets()) == n, assets=assets(), got=st())
    for k in range(4):
        yield from undo()
        L.log("UNDO", k, bpy.context.mode, st(), assets(), armatures())
        L.check("undo %d after saving twice: agree" % k, truthful(), got=st(), assets=assets(), mode=bpy.context.mode)
    for k in range(4):
        yield from undo(True)
        L.check("redo %d: agree" % k, truthful(), got=st(), assets=assets(), mode=bpy.context.mode)
    # a drag from the shelf after a Build under Tweak
    if bpy.context.mode == 'EDIT_ARMATURE':
        op("object.mode_set", mode='OBJECT'); yield L.sleep(0.5)
    op("bfa_rig.armature_assets_add"); yield L.sleep(1.0)
    L.set = None
    yield from build_chain()


def build_chain():
    rig = bpy.context.edit_object
    L.TILE.update({"arm": 0, "leg": 1, "spine": 2})
    yield from drop_first()
    L.check("an asset waits", len(A.pending_new()) >= 1, parts=[p["label"] for p in A.parts()], tool=cur_tool())
    ox, oy = region_origin()
    yield from key('RET', (ox + 500, oy + 520)); yield L.sleep(1.8)
    L.check("Enter builds: Edit Mode, Tweak", bpy.context.mode == 'EDIT_ARMATURE' and cur_tool() == tool.TWEAK, tool=cur_tool())
    n = len(bones())
    for turn in range(2):
        yield from undo()
        L.check("undo %d: build tool, waiting" % turn, cur_tool() == tool.TOOL_ID and len(A.pending_new()) >= 1 and bpy.context.mode == 'EDIT_ARMATURE', tool=cur_tool())
        yield from undo(True)
        L.check("redo %d: built, Tweak" % turn, cur_tool() == tool.TWEAK and len(bones()) == n, tool=cur_tool(), bones=len(bones()))
    b = bpy.context.edit_object.data.edit_bones[0]; b.tail.x += 0.1; op("ed.undo_push", message="bone work"); yield L.sleep(0.4)
    yield from undo()
    L.check("bone work after a Build is undone alone", cur_tool() == tool.TWEAK and len(bones()) == n, tool=cur_tool(), bones=len(bones()))
    n0 = len(A.asset_colls(bpy.context.edit_object))
    yield from drop_first(limb="arm.R")
    L.check("a new drag from the shelf switches to the build tool", cur_tool() == tool.TOOL_ID and len(A.pending_new()) >= 1, tool=cur_tool(), waiting=len(A.pending_new()), built=n0)


def drop_first(limb="arm.L"):
    global meshes
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]          # an undo makes new ones
    # the last asset of the shelf's order may be one of ours: take the shipped arm by its name's place
    yield from L.frame_on(meshes, height_px=420, centre_px=(580, 470))
    i = sorted([a.lower() for a in assets()] + ["part arm", "part leg", "part spine"]).index("part arm")
    L.TILE["arm"] = i
    yield from drop_tile("arm", rpos(on_limb(limb)))


def cost_part():
    yield from begin()
    rig = bpy.context.edit_object
    w, a = L.area3d()
    a.spaces.active.show_region_ui = True
    yield from shelf()
    try:
        L.region(a, 'UI').active_panel_category = "Rig"
    except Exception as e:
        L.log(repr(e))
    calls = [0]
    real = states.entries

    def counted(rig):
        calls[0] += 1
        return real(rig)

    def ms(k=25):
        t = time.perf_counter()
        for _ in range(k):
            for r in a.regions:
                r.tag_redraw()
            with L.override():
                bpy.ops.wm.redraw_timer(type='DRAW', iterations=1)
        return (time.perf_counter() - t) / k * 1000
    wm = bpy.context.window_manager
    for n in (0, 1, 10, 40):
        rig = bpy.context.edit_object
        for i in range(n):
            if ("x%d_0" % i) in rig.data.edit_bones:
                continue
            names, prev = [], None
            for k in range(6):
                e = rig.data.edit_bones.new("x%d_%d" % (i, k)); e.head, e.tail = (-0.9 + i * 0.045, 0, k * 0.15 + 0.4), (-0.9 + i * 0.045, 0, k * 0.15 + 0.55); names.append(e.name)
            c = C.new_contract("A%d" % i); c["variants"][0]["joints"] = [dict(id="j%d" % k, label="J", bone=names[k], end="head") for k in range(6)]
            o = bpy.data.objects.new("A%d" % i, bpy.data.armatures.new("A%d" % i)); o.asset_mark()
            states.note_saved(rig, names, c, o.name)
        select_bones(["x0_0"] if n else [])
        yield L.sleep(1.0)
        states.entries = counted; calls[0] = 0; ms(1); per = calls[0]; states.entries = real
        best = dict(tint=[], notint=[], tweak=[])
        for _ in range(4):
            wm.bfa_rig_disp_states = True; best["tint"].append(ms())
            wm.bfa_rig_disp_states = False; best["notint"].append(ms())
            wm.bfa_rig_disp_states = True
        L.screenshot("assets_%d" % n)
        pick(tool.TWEAK); yield L.sleep(0.8)
        for _ in range(4):
            best["tweak"].append(ms())
        pick(tool.MAKE_ID); yield L.sleep(0.8)
        L.log("COST", n, "assets: entries() calls in one redraw", per, {k: round(min(v), 2) for k, v in best.items()}, "ms per redraw, smallest of 4 x 25; states:", len([1 for x in st() if x[1] == "saved"]))
    L.check("measured", True)


def files_part():
    yield from begin()
    select_bones(CHAIN); op("bfa_rig.make_asset"); yield L.sleep(0.5); op("bfa_rig.wizard_leave"); yield L.sleep(0.8)
    before, arms, own = meshes_state(), armatures(), bpy.context.edit_object.name
    # opening a file that holds a test (an auto save: written without the save handler)
    op("bfa_rig.part_test"); yield L.sleep(1.2)
    yield from click(rpos(on_limb("arm.R")), settle=2.0)
    if A.pending_new():
        yield from click(button_at(next(b for b in hint_now()["buttons"] if b.startswith("Build"))), settle=2.5)
    L.check("a built test stands", testdrop.info(bpy.context.edit_object) is not None and len(A.asset_colls(bpy.context.edit_object)) == 1, arms=armatures())
    path = os.path.join(L.W, "tmp", "c_autosave_%s.blend" % L.BACKEND)
    bpy.app.handlers.save_pre.remove(tool._save_pre)
    op("wm.save_as_mainfile", filepath=path, copy=True)
    bpy.app.handlers.save_pre.append(tool._save_pre)
    # another armature edited
    other = bpy.data.objects.new("Other", bpy.data.armatures.new("Other")); bpy.context.scene.collection.objects.link(other)
    op("object.mode_set", mode='OBJECT')
    for o in bpy.context.view_layer.objects:
        o.select_set(o == other)
    bpy.context.view_layer.objects.active = other
    op("object.mode_set", mode='EDIT'); yield L.sleep(2.0)
    L.check("another armature edited: the test is gone, meshes as before", not testdrop.rigs() and meshes_state() == before, arms=armatures(), active=bpy.context.view_layer.objects.active.name, mode=bpy.context.mode, tool=cur_tool())
    with L.override():
        bpy.ops.wm.open_mainfile(filepath=path)
    yield L.sleep(3.0)
    L.check("a file that holds a test: taken out on opening", not testdrop.rigs() and armatures() == arms and meshes_state() == before, arms=armatures(), diff={k: (before.get(k), v) for k, v in meshes_state().items() if before.get(k) != v})
    # a save in a test, then Ctrl+Z
    if bpy.context.mode != 'EDIT_ARMATURE':
        bpy.context.view_layer.objects.active = bpy.data.objects[own]; op("object.mode_set", mode='EDIT')
    yield L.sleep(0.6); pick(tool.MAKE_ID); yield L.sleep(1.0)
    if not partedit.active():
        select_bones(CHAIN); op("bfa_rig.part_edit"); yield L.sleep(0.8)
    op("bfa_rig.part_test"); yield L.sleep(1.2)
    yield from click(rpos(on_limb("arm.R")), settle=2.0)
    op("wm.save_as_mainfile", filepath=os.path.join(L.W, "tmp", "c_save_%s.blend" % L.BACKEND)); yield L.sleep(1.5)
    L.check("a save ends the test, details open", not testdrop.rigs() and partedit.active() and meshes_state() == before, details=partedit.active(), tool=cur_tool())
    for k in range(3):
        yield from undo()
        L.log("UNDO after save", k, bpy.context.mode, armatures(), cur_tool(), partedit.active())
    yield L.sleep(1.0)
    L.check("Ctrl+Z three times after it: no test left, meshes as before", not testdrop.rigs() and meshes_state() == before, arms=armatures(), tool=cur_tool())


def look_part():
    yield from begin(own=False)
    yield from shelf()
    yield from drop_first()
    p = A.current()
    if p is None:
        L.check("arm dropped", False); return
    elbow = p["joint_names"][1]
    yield from hover(handle(p["uid"], elbow), 1.0)
    h = hint_now(); g, b = h["rect"], h["panel"]
    L.check("hint line above the guide, not over it", bool(b) and b[1] >= g[3], guide=g, hint=b)
    L.screenshot("hint")
    yield from hover(words_at(), 1.0)
    L.screenshot("help")
    # Snap: all four, with the program's magnet
    ts = bpy.context.scene.tool_settings
    ts.snap_elements_base = {'INCREMENT'} if hasattr(ts, "snap_elements_base") else ts.snap_elements_base

    def step(mods, magnet, snap):
        ts.use_snap = magnet; bpy.context.scene.bfa_rig_snap = snap
        p0 = handle(p["uid"], elbow); before = A.part(p["uid"])["pos"][elbow].copy()
        yield from drag(p0, (p0[0] + 47, p0[1] + 23), **mods)
        d = A.part(p["uid"])["pos"][elbow] - before
        A.part(p["uid"])["pos"][elbow] = before; L.area3d()[1].tag_redraw(); yield L.sleep(0.3)
        return any(all(abs(v / s - round(v / s)) < 1e-3 for v in d) for s in (0.1, 0.01)) and d.length > 0
    res = {}
    for magnet in (False, True):
        for snap in (True, False):
            for ctrl in (False, True):
                res[(magnet, snap, ctrl)] = yield from step(dict(ctrl=True) if ctrl else {}, magnet, snap)
    L.check("the program's steps are taken with its magnet on and Snap in effect, only then", all(v == (k[0] and (k[1] != k[2])) for k, v in res.items()), res={str(k): v for k, v in res.items()})
    ts.use_snap = False; bpy.context.scene.bfa_rig_snap = True
    # tool shelf with each tool, narrow and wide
    yield from hover((region_origin()[0] + 500, region_origin()[1] + 600))
    L.screenshot("shelf_build")
    op("bfa_rig.adjust_cancel"); yield L.sleep(0.6)
    pick(tool.TWEAK); yield L.sleep(0.8); L.screenshot("shelf_tweak")
    pick(tool.MAKE_ID); yield L.sleep(0.8); L.screenshot("shelf_make")
    # tiny capture drags
    select_bones(bones()); op("bfa_rig.make_asset"); yield L.sleep(0.8)
    ox, oy = region_origin()
    for px in (3, 10, 20):
        picture.clear()
        with L.override():
            bpy.ops.bfa_rig.picture_capture('INVOKE_DEFAULT')
        yield L.sleep(0.4)
        yield from drag((ox + 300, oy + 400), (ox + 300 + px, oy + 400 - px)); yield L.sleep(0.6)
        L.log("CAPTURE drag of", px, "px: taken", bool(picture.PICKED["path"]), "still drawing", bool(picture.CAPTURE["handles"]))
        if px < picture.MIN_SIDE:
            L.check("a drag of %d px takes no picture and stays ready" % px, not picture.PICKED["path"] and bool(picture.CAPTURE["handles"]))
        if picture.CAPTURE["handles"]:
            yield from key('ESC', (ox + 300, oy + 400))
    picture.clear()


def off_part():
    import bfa_rigging
    h = bpy.app.handlers

    def left():
        out = [f.__module__ + "." + f.__name__ for lst in (h.save_pre, h.load_pre, h.load_post, h.undo_post, h.redo_post, h.depsgraph_update_post) for f in lst if f.__module__.startswith("bfa_rigging")]
        out += [n for n in dir(bpy.types) if ("bfa_rig" in n.lower())]
        out += [n for n in ("bfa_rig_snap",) if hasattr(bpy.types.Scene, n)] + [n for n in dir(bpy.types.WindowManager) if n.startswith("bfa_rig")]
        out += [m for m in ("sync",) if any(bpy.app.timers.is_registered(f) for f in (tool._tick, tool._resume, tool._drop_test, overlay._tip_tick))]
        return out
    yield from begin(own=False)
    yield from shelf()
    yield from drop_first()
    p = A.current()
    yield from hover(handle(p["uid"], p["joint_names"][1]), 1.0)
    L.check("hint and guide show", bool(hint_now()["panel"]))
    bfa_rigging.unregister(); yield L.sleep(1.0)
    L.screenshot("off_build")
    L.check("off with guide and hint: nothing left", left() == [], left=left())
    bfa_rigging.register(); yield L.sleep(1.0)
    pick(tool.TOOL_ID); yield L.sleep(1.0)
    L.check("on again: the asset still waits", len(A.pending_new()) == 1, waiting=len(A.pending_new()))
    op("bfa_rig.adjust_cancel"); yield L.sleep(0.6)
    with L.override():
        bpy.ops.object.mode_set(mode='OBJECT')
    own = bpy.data.objects.new("Own", bpy.data.armatures.new("Own")); bpy.context.scene.collection.objects.link(own)
    for o in bpy.context.view_layer.objects:
        o.select_set(o == own)
    bpy.context.view_layer.objects.active = own; op("object.mode_set", mode='EDIT')
    prev = None
    for n, hd, tl in (("own_a", (0.72, 0, 1.55), (0.92, 0, 1.56)), ("own_b", (0.92, 0, 1.56), (1.1, 0, 1.54)), ("own_c", (1.1, 0, 1.54), (1.22, 0, 1.53))):
        e = own.data.edit_bones.new(n); e.head, e.tail = hd, tl
        if prev:
            e.parent, e.use_connect = prev, True
        prev = e
    pick(tool.MAKE_ID); yield L.sleep(0.8)
    yield from save_chain("Limb")
    select_bones(["own_a"]); yield from hover(words_at(), 1.0)
    L.check("tints and legend show", any(str(k).startswith("st_") for k in hint_now()["legend"]), legend=hint_now()["legend"]); L.screenshot("tints")
    bpy.context.window_manager.bfa_rig_disp_states = False; yield L.sleep(0.6); L.screenshot("tints_switched_off")
    L.log("LEGEND with the switch off", hint_now()["legend"])
    L.check("switch off: no legend of tints that are not drawn", not any(str(k).startswith("st_") for k in hint_now()["legend"]), legend=hint_now()["legend"])
    bpy.context.window_manager.bfa_rig_disp_states = True
    bfa_rigging.unregister(); yield L.sleep(1.0); L.screenshot("off_make")
    L.check("off with tints: nothing left", left() == [], left=left())
    bfa_rigging.register(); yield L.sleep(1.0)
    pick(tool.MAKE_ID); yield L.sleep(0.6); select_bones(CHAIN)
    op("bfa_rig.part_edit"); yield L.sleep(0.8)
    before, arms = meshes_state(), armatures()
    op("bfa_rig.part_test"); yield L.sleep(1.2)
    bfa_rigging.unregister(); yield L.sleep(1.5)
    L.check("off while a test waits for its click: no test, nothing left", armatures() == arms and meshes_state() == before and left() == [] and not drop._session_handles, arms=armatures(), left=left(), handles=len(drop._session_handles))
    bfa_rigging.register(); yield L.sleep(0.8)


def test():
    yield from dict(undo=undo_part, cost=cost_part, files=files_part, look=look_part, off=off_part)[PART]()


L.run(test)
