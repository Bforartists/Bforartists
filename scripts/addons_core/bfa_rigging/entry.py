# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The way into Armature Edit Mode on a rig: the armature with its starter bone, the way back into Edit Mode after a build,
and the display options the drawing code reads.
"""
import json
import bpy
from mathutils import Vector

# BFA - slice 5 (#7201): from . import adjust as A

# on the armature data: {"name", "head", "tail", "roll"} of the starter bone as it was made (armature space)
STARTER_KEY = "bfa_rigging_starter"
# metres; long enough to see and select, short enough to be hidden by what is built over it
STARTER_LENGTH = 0.12
# defaults of the display options (window manager properties bfa_rig_disp_*)
DISPLAY = dict(labels=True, dots=True, lines=True, highlight=True, states=True)


# --------------------------------------------------------------------------------------------- display options
def disp(name):
    """a display option of the kit (labels, dots, lines, highlight) or the highlight opacity; read by the drawing code
    """
    wm = bpy.context.window_manager
    if name == "opacity":
        return float(getattr(wm, "bfa_rig_disp_opacity", 1.0))
    return bool(getattr(wm, "bfa_rig_disp_" + name, DISPLAY.get(name, True)))


# --------------------------------------------------------------------------------------------- the starter armature
def show_shelf(context):
    """the asset shelf region of the 3D View the artist is in (the shelf shows itself the first time by
    'DEFAULT_VISIBLE'; after the artist hid it, a way in shows it again)"""
    sp = context.space_data
    if sp is not None and getattr(sp, "type", "") == 'VIEW_3D' and hasattr(sp, "show_region_asset_shelf"):
        sp.show_region_asset_shelf = True
        return True
    for w in context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                a.spaces.active.show_region_asset_shelf = True
                a.tag_redraw()
                return True
    return False


def new_armature(context, name):
    """an armature with the starter bone at the 3D cursor, in Edit Mode (Object Mode before)"""
    for o in context.view_layer.objects:
        o.select_set(False)
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    (context.collection or context.scene.collection).objects.link(ob)
    ob.location = context.scene.cursor.location
    ob.select_set(True)
    context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones.new("Bone")
    eb.head, eb.tail, eb.roll = Vector((0, 0, 0)), Vector((0, 0, STARTER_LENGTH)), 0.0
    eb.use_deform = False          # a starter bone must not take weights from the first mesh an asset skins
    arm[STARTER_KEY] = json.dumps(dict(name=eb.name, head=list(eb.head), tail=list(eb.tail), roll=0.0))
    return ob


def starter_untouched(arm):
    """True when the armature's starter bone (data tag) is still exactly as made: same name, same place, no parent, no
    children"""
    raw = arm.get(STARTER_KEY)
    if not raw:
        return False
    try:
        st = json.loads(raw)
    except ValueError:
        return False
    eb = arm.edit_bones.get(st["name"])
    if eb is None or eb.parent is not None or len(eb.children) != 0:
        return False
    return ((eb.head - Vector(st["head"])).length < 1e-5 and (eb.tail - Vector(st["tail"])).length < 1e-5
            and abs(eb.roll - st["roll"]) < 1e-4)


def back_to_edit(context, rig, new_bones, first_build=False, others=()):
    """Edit Mode on the rig again after a build (the builders work in Object Mode), the new bones selected and the first
    of them active. With first_build the starter bone is removed when it is untouched, and its tag is dropped either way
    (a later build never removes a bone). -> names of the removed bones"""
    for o in context.view_layer.objects:
        # `others` = the armatures that were in Edit Mode together with this one; they go back too
        o.select_set(o == rig or o.name in others)
    context.view_layer.objects.active = rig
    if rig.mode != 'EDIT':
        bpy.ops.object.mode_set(mode='EDIT')
    arm = rig.data
    removed = []
    if first_build and STARTER_KEY in arm:
        if starter_untouched(arm):
            name = json.loads(arm[STARTER_KEY])["name"]
            arm.edit_bones.remove(arm.edit_bones[name])
            removed.append(name)
        del arm[STARTER_KEY]
    new = set(new_bones)
    for eb in arm.edit_bones:
        s = eb.name in new
        eb.select = eb.select_head = eb.select_tail = s
    built = [arm.edit_bones[n] for n in new_bones if n in arm.edit_bones]
    first = next((eb for eb in built if eb.use_deform), None) or next(iter(built), None)
    if first is not None:
        arm.edit_bones.active = first
    # BFA - slice 5 (#7201): A._redraw()
    return removed
