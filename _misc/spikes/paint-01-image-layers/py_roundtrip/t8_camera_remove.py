# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Item 8: after Send to Camera the painting must come off every camera again, whatever happened in between.
"""Regression test, headless: Send to Camera, then Remove, in every situation that left the painting behind or
changed the user's own camera settings.

Situations: remove from the Image Editor, from the 3D View / a script that names no painting (the entry points
differ in the context they give the operator: ``space_data``), by the popover toggle; a camera switch in between (the
entry moves to the new scene camera, Remove must find it where it is now); two paintings (the second one open when
Remove is pressed, the first still in the camera: the Paint Over menu entry "Remove All Paintings from Cameras");
a camera that already has background images of the user's (they stay, and ``show_background_images`` is given back
as it was); two camera objects sharing one camera datablock; a save and reload in between.
Undo / redo of the same buttons: r9_camera_remove_gui.py (needs a window)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *      # noqa: E402,F401,F403


def entries(scene=None):
    """{camera data name: [image names]} of every camera datablock."""
    return {c.name: [b.image.name if b.image else None for b in c.background_images] for c in bpy.data.cameras}


def painting_names():
    return [f.name for f in stack_min.all_stacks()]


def new_painting(s, render=True):
    if render:
        bpy.ops.render.render()
    bpy.ops.bfa_paint.paint_over_render()
    return stack_min.all_stacks()[-1]


def fresh():
    reset()
    s = make_scene()
    s.render.filter_size = 0.01
    return s


def holds(flat):
    return [c.name for c in bpy.data.cameras if any(b.image == flat for b in c.background_images)]


if __name__ == "__main__":
    # ---- 1. plain send / remove, with the user's own background image and show_background_images off
    s = fresh()
    flat = new_painting(s)
    cd = s.camera.data
    own = bpy.data.images.new("own_bg", 8, 8)
    b0 = cd.background_images.new()
    b0.image = own
    cd.show_background_images = False
    bpy.ops.bfa_paint.show_in_camera(image_name=flat.name)
    check("1 send: the painting is a background image next to the user's", sorted(entries()["Cam"]) == sorted(["own_bg", flat.name]), str(entries()))
    check("1 send: background images are shown", cd.show_background_images)
    bpy.ops.bfa_paint.show_in_camera_remove(image_name=flat.name)
    check("1 remove (named): only the user's image is left", entries()["Cam"] == ["own_bg"], str(entries()))
    check("1 remove: show_background_images is back to the user's setting (off)", cd.show_background_images is False)
    check("1 remove: the user's own background image is untouched", cd.background_images[0].image == own)

    # ---- 2. remove without a name (3D View header / script): the painting is found
    bpy.ops.bfa_paint.show_in_camera(image_name=flat.name)
    check("2 remove poll is true without a painting named", bpy.ops.bfa_paint.show_in_camera_remove.poll())
    r = bpy.ops.bfa_paint.show_in_camera_remove()
    check("2 remove without a name finishes and takes the painting off", 'FINISHED' in r and holds(flat) == [], "%s %s" % (r, holds(flat)))

    # ---- 3. camera switch between send and remove
    bpy.ops.bfa_paint.show_in_camera(image_name=flat.name)
    c2d = bpy.data.cameras.new("Cam2")
    c2 = bpy.data.objects.new("Cam2", c2d)
    s.collection.objects.link(c2)
    s.camera = c2
    bpy.context.view_layer.update()
    check("3 switch: the entry follows the scene camera", holds(flat) == ["Cam2"], str(entries()))
    bpy.ops.bfa_paint.show_in_camera_remove(image_name=flat.name)
    check("3 remove after the switch: gone from every camera", holds(flat) == [], str(entries()))
    check("3 remove after the switch: the old camera keeps the user's image, setting restored",
          entries()["Cam"] == ["own_bg"] and bpy.data.cameras["Cam"].show_background_images is False and bpy.data.cameras["Cam2"].show_background_images is False,
          "Cam %s Cam2 %s" % (bpy.data.cameras["Cam"].show_background_images, bpy.data.cameras["Cam2"].show_background_images))
    s.camera = bpy.data.objects["Cam"]
    bpy.context.view_layer.update()

    # ---- 4. two paintings, the second is open when Remove is used
    flat2 = new_painting(s)
    bpy.ops.bfa_paint.show_in_camera(image_name=flat.name)
    bpy.ops.bfa_paint.show_in_camera(image_name=flat2.name)
    check("4 both paintings are camera backgrounds", holds(flat) == ["Cam"] and holds(flat2) == ["Cam"], str(entries()))
    bpy.ops.bfa_paint.show_in_camera_remove(image_name=flat2.name)
    check("4 remove of the second leaves the first and the user's image", sorted(entries()["Cam"]) == sorted(["own_bg", flat.name]), str(entries()))
    check("4 background images stay on while a painting is still there", cd.show_background_images)
    check("4 Remove All Paintings from Cameras is available", bpy.ops.bfa_paint.camera_clear.poll())
    bpy.ops.bfa_paint.camera_clear()
    check("4 remove all: no painting on any camera, the user's image stays, setting restored",
          entries()["Cam"] == ["own_bg"] and cd.show_background_images is False, str(entries()))
    check("4 remove all: poll is false when nothing is left", not bpy.ops.bfa_paint.camera_clear.poll())

    # ---- 5. two camera OBJECTS on one camera datablock
    twin = bpy.data.objects.new("Cam twin", cd)
    s.collection.objects.link(twin)
    bpy.ops.bfa_paint.show_in_camera(image_name=flat.name)
    s.camera = twin
    bpy.context.view_layer.update()
    check("5 shared camera data: switching to the twin object keeps one entry", entries()["Cam"].count(flat.name) == 1, str(entries()))
    bpy.ops.bfa_paint.show_in_camera_remove(image_name=flat.name)
    check("5 shared camera data: removed", holds(flat) == [], str(entries()))
    s.camera = bpy.data.objects["Cam"]

    # ---- 6. the popover toggle (CAMERA) on and off, with and without a camera
    bpy.ops.bfa_paint.toggle_target(target='CAMERA', image_name=flat.name)
    check("6 toggle on", holds(flat) == ["Cam"])
    cam_obj = s.camera
    s.camera = None
    r = bpy.ops.bfa_paint.toggle_target(target='CAMERA', image_name=flat.name)
    check("6 toggle off works although the scene has no camera (the painting is not stuck)", holds(flat) == [], "%s %s" % (r, holds(flat)))
    s.camera = cam_obj

    # ---- 7. save and reload with the painting in the camera, then remove
    cd.show_background_images = False
    bpy.ops.bfa_paint.show_in_camera(image_name=flat.name)
    path = os.path.join(TMP, "t8.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, check_existing=False)
    bpy.ops.wm.open_mainfile(filepath=path)
    s = bpy.context.scene
    flat = stack_min.all_stacks()[0]
    check("7 reload: still in the camera", holds(flat) == ["Cam"], str(entries()))
    check("7 reload: Remove is available", bpy.ops.bfa_paint.show_in_camera_remove.poll())
    bpy.ops.bfa_paint.show_in_camera_remove(image_name=flat.name)
    check("7 reload + remove: gone, setting back to off", holds(flat) == [] and bpy.data.cameras["Cam"].show_background_images is False, str(entries()))

    # ---- 8. the entry of a deleted painting does not make Remove fail
    flat = stack_min.all_stacks()[0]
    bpy.ops.bfa_paint.show_in_camera(image_name=flat.name)
    bpy.ops.bfa_paint.show_in_camera_remove(image_name=flat.name)
    check("8 send / remove / send / remove leaves no entry and no stray custom property",
          holds(flat) == [] and "bfa_paint_show_bg_prev" not in bpy.data.cameras["Cam"].keys(), str(bpy.data.cameras["Cam"].keys()))
    finish("t8")
