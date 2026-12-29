# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The picture of an armature asset (#7201). Guards: a picture the artist chose (captured, loaded, or set with the stock
preview tools) stays through Save Asset, a reload and Save to Library; Clear brings the diagram back at the next save;
a picture picked and not saved goes with Cancel. A capture needs a window: its result is set as the capture sets it.

    bforartists -b --factory-startup --python-exit-code 1 --python test_picture.py
"""

import os
import sys
import tempfile
import types

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_test
import kit_tool as kit
from kit_tool import bpy, check, section
from asset_kit import P, details, fresh, own, save, select_bones

from bfa_rigging import overlay, picture

TMP = tempfile.mkdtemp(prefix="bfa_rig_picture_")


def image(name, colour):
    """a plain picture file of one colour"""
    img = bpy.data.images.new(name, 256, 256, alpha=True)
    img.pixels = list(colour) * (256 * 256)
    path = os.path.join(TMP, name + ".png")
    img.filepath_raw, img.file_format = path, 'PNG'
    img.save()
    bpy.data.images.remove(img)
    return path


def centre(preview):
    """the colour in the middle of a preview, as (r, g, b) in 0..255"""
    w, h = preview.image_size
    if not w:
        return None
    p = preview.image_pixels[(h // 2) * w + w // 2] & 0xffffffff
    return (p & 255, p >> 8 & 255, p >> 16 & 255)


def is_colour(preview, colour):
    got = centre(preview)
    return got is not None and all(abs(a - b * 255) < 8 for a, b in zip(got, colour))


RED, GREEN, BLUE = (1.0, 0.0, 0.0, 1.0), (0.0, 1.0, 0.0, 1.0), (0.0, 0.0, 1.0, 1.0)


def rig():
    return bpy.data.objects["Own"]


def start():
    fresh()
    own()
    details()


def again():
    """the details of the saved asset once more, as Edit Asset opens them"""
    select_bones(["a", "b", "c"])
    bpy.ops.bfa_rig.asset_edit()


def stock_tool(path):
    with bpy.context.temp_override(id=rig()):
        return bpy.ops.ed.lib_id_load_custom_preview(filepath=path)


def to_library(folder, name):
    """Save to Library, then what the file holds -> (saved, the file's preview colour)"""
    bpy.context.window_manager.bfa_rig_library_folder = folder
    ok, path = P.save_to_library(bpy.context, overwrite=True)
    if not ok:
        return False, path
    with bpy.data.libraries.load(path) as (src, dst):
        dst.objects = [n for n in src.objects if n == name]
    ob = dst.objects[0]
    got = centre(ob.preview) if ob.preview else None
    bpy.data.objects.remove(ob)
    return True, got


def reload():
    path = os.path.join(TMP, "file.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    kit.forget()


@section
def the_diagram():
    start()
    save("Diagram")
    mark = rig().get(picture.TILE)
    check("no picture chosen: the diagram, marked as the kit's", mark not in (None, picture.OWN)
          and not picture.own(rig()), mark=mark)


@section
def loaded_and_captured():
    for how in ("loaded", "captured"):
        start()
        path = image(how, RED)
        if how == "loaded":
            bpy.ops.bfa_rig.picture_load(filepath=path)
        else:          # what Capture does once the square is taken
            picture._set(path, picture.key(*picture._current()))
        check("%s: waiting for the save" % how, picture.choice()["path"] == path)
        save("Arm")
        check("%s: the asset has it" % how, is_colour(rig().preview, RED) and picture.own(rig()),
              got=centre(rig().preview))
        check("%s: nothing left to hand on" % how, not picture.PICKED["path"])
        again()
        save()
        check("%s: kept by the next Save Asset" % how, is_colour(rig().preview, RED), got=centre(rig().preview))
        reload()
        check("%s: kept by save and reload" % how, is_colour(rig().preview, RED) and picture.own(rig()),
              got=centre(rig().preview))
        ok, got = to_library(os.path.join(TMP, "lib_" + how), "Arm")
        check("%s: Save to Library has it" % how, ok and got is not None and got[0] > 240 and got[1] < 16, got=got)


@section
def set_with_the_stock_tools():
    start()
    save("Arm")
    stock_tool(image("stock", GREEN))
    check("stock preview: counted as the artist's", picture.own(rig()))
    again()
    save()
    check("stock preview: kept by Save Asset", is_colour(rig().preview, GREEN), got=centre(rig().preview))
    ok, got = to_library(os.path.join(TMP, "lib_stock"), "Arm")
    check("stock preview: kept by Save to Library", ok and got is not None and got[1] > 240 and got[0] < 16, got=got)
    check("stock preview: the file's own asset keeps it", is_colour(rig().preview, GREEN))


@section
def clear():
    start()
    path = image("clear", BLUE)
    bpy.ops.bfa_rig.picture_load(filepath=path)
    bpy.ops.bfa_rig.picture_clear()
    check("Clear before a save: nothing picked", not picture.choice()["path"] and not picture.choice()["clear"])
    bpy.ops.bfa_rig.picture_load(filepath=path)
    save("Arm")
    again()
    check("a saved picture can be cleared", bpy.ops.bfa_rig.picture_clear.poll())
    bpy.ops.bfa_rig.picture_clear()
    check("Clear waits for the save", is_colour(rig().preview, BLUE) and picture.choice()["clear"])
    save()
    check("then the diagram is back", not is_colour(rig().preview, BLUE) and not picture.own(rig()),
          got=centre(rig().preview))


@section
def cancel_forgets():
    start()
    bpy.ops.bfa_rig.picture_load(filepath=image("cancel", RED))
    bpy.ops.bfa_rig.asset_cancel()
    details()
    check("Cancel: the picked picture is gone", not picture.choice()["path"])
    save("Arm")
    check("and the save draws the diagram", not picture.own(rig()))


@section
def some_bones():
    """an asset of some of the bones lives on a copy: the picture goes to the new copy"""
    fresh()
    own(extra=(("other", (0, 0, 0), (0, 0, 0.3)),))
    select_bones(["a", "b", "c"])
    details()
    bpy.ops.bfa_rig.picture_load(filepath=image("some", RED))
    save("Part")
    ob = bpy.data.objects.get("Part")
    check("some bones: the copy has the picture", ob is not None and is_colour(ob.preview, RED))
    with bpy.context.temp_override(id=ob):
        bpy.ops.ed.lib_id_load_custom_preview(filepath=image("some_stock", GREEN))
    again()
    save()
    ob = bpy.data.objects.get("Part")
    check("some bones: the next copy keeps the artist's picture", ob is not None and is_colour(ob.preview, GREEN),
          got=ob and centre(ob.preview))


@section
def another_asset():
    """a picture picked for one asset is not taken by the next one, whose answers are opened without Cancel"""
    start()
    bpy.ops.bfa_rig.picture_load(filepath=image("another", RED))
    P.end_session(bpy.context, quiet=True)
    own(name="Second")
    details()
    check("another asset: nothing picked for it", not picture.choice()["path"])
    save("Second")
    check("another asset: it gets its diagram", not picture.own(bpy.data.objects["Second"]))


@section
def files_of_a_picture():
    """a captured picture's own file goes with the choice, a file the artist loaded never does"""
    start()
    of = picture.key(*picture._current())
    mine = image("bfa_rig_picture_mine", RED)
    bpy.ops.bfa_rig.picture_load(filepath=mine)
    picture.clear()
    check("a loaded file stays on disk, whatever its name", os.path.isfile(mine))
    shot = picture._shot_file()
    os.replace(mine, shot)
    picture._set(shot, of)
    picture.clear()
    check("a captured one is removed", not os.path.exists(shot))


@section
def the_shot_shows_the_bones():
    """the overlays are off for a capture, the asset's bones and joints are not: what is drawn is counted, as there is
    no window here"""
    fresh()
    own(extra=(("other", (0, 0, 0), (0, 0, 0.3)),))
    select_bones(["a", "b", "c"])
    details()
    drawn = {"bones": 0, "marks": []}
    stubs = dict(project=lambda _region, _rv3d, co: (co[0] * 100, co[2] * 100), flush=lambda: None, ui=lambda: 1.0,
                 capsule=lambda *_a, **_k: drawn.update(bones=drawn["bones"] + 1),
                 draw_handle=lambda _q, kind, *_a, **_k: drawn["marks"].append(kind))
    kept, had_gpu = {n: getattr(overlay, n) for n in stubs}, picture.gpu
    for n, f in stubs.items():
        setattr(overlay, n, f)
    picture.gpu = types.SimpleNamespace(state=types.SimpleNamespace(blend_set=lambda _mode: None))
    try:
        picture.draw_asset(None, None)
    finally:
        picture.gpu = had_gpu
        for n, f in kept.items():
            setattr(overlay, n, f)
    joints = len(P.PE["c"]["variants"][0]["joints"])
    check("the shot: the asset's three bones, not the other one", drawn["bones"] == 3, drawn=drawn)
    check("the shot: every joint, one of them the plug", drawn["marks"].count("plug") == 1
          and drawn["marks"].count("plug") + drawn["marks"].count("joint") == joints, drawn=drawn, joints=joints)


@section
def a_file_opened_in_the_moment_of_a_shot():
    """what a capture switched off is on again, and its timer does not run in the other file"""
    start()

    def timer():
        return None

    picture.CLEAN.update(on=True, spaces=[], timer=timer)
    bpy.app.timers.register(timer, first_interval=60.0)
    reload()
    check("a file opened during a shot: nothing of it is left", not picture.taking() and picture.CLEAN["timer"] is None
          and not bpy.app.timers.is_registered(timer), clean=dict(picture.CLEAN))


kit_test.main("test_picture")
