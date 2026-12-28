# SPDX-License-Identifier: GPL-2.0-or-later
"""Runs inside the hands-on window (started by launch_user_window.ps1): swaps in the changed interface script, enables the add-on from the work folder, prepares the
subject, shows it from the front and prints KIT READY.  args after "--": <subject> <logs folder> [selfquit]"""
import sys, os
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, W)
sys.path.insert(0, HERE)
A = sys.argv[sys.argv.index("--") + 1:]
subject, logs = A[0], A[1]
selfquit = len(A) > 2 and A[2] == "selfquit"
import bpy
import intree_swap
intree_swap.swap(quiet=True)
import bfa_rigging

LOG = os.path.join(logs, "launch_user_%s.log" % subject)


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    try:
        open(LOG, "a").write(s + "\n")
    except OSError:
        pass


bfa_rigging.register()
step = [0]


def armature(name, bones, at):
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = at
    for o in bpy.context.view_layer.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    prev = None
    for n, h, t in bones:
        e = arm.edit_bones.new(n)
        e.head, e.tail = h, t
        if prev is not None:
            e.parent, e.use_connect = prev, True
        prev = e
        e.select = e.select_head = e.select_tail = True
    return ob


def prepare():
    """what the subject needs beside its file: run once, inside a 3D View"""
    from mathutils import Vector
    from bfa_rigging import drop, adjust, tool
    if subject not in ("body", "skinned", "rig", "own"):
        return
    body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    body.location.x = 0.0          # the model in the middle of the world: the mirror and Add work as with any centred model
    bpy.context.view_layer.update()
    if subject == "skinned":
        ob = armature("Armature", [("root", (0, 0, 0), (0, 0, 0.3))], (0, 0, 0))
        body.modifiers.new("Armature", 'ARMATURE').object = ob
        tool.activate(bpy.context)
    elif subject == "own":
        armature("Own", [("a", (0.22, 0, 1.43), (0.45, 0.02, 1.43)), ("b", (0.45, 0.02, 1.43), (0.68, 0, 1.43)), ("c", (0.68, 0, 1.43), (0.82, 0, 1.43))], (0, 0, 0))
        tool.activate(bpy.context, tool.MAKE_ID)          # BFA #7405: own bones are for Make Armature Asset
    elif subject == "rig":
        bpy.ops.bfa_rig.armature_assets_add()
        rig = bpy.context.edit_object
        rig.data.use_mirror_x = True
        for part, kind, x, z in (("Part Spine", "spine", 0.0, 1.15), ("Part Leg", "leg", 0.11, 0.55)):
            drop._defs.clear()
            d = drop.read_definition_from_file(os.path.join(W, "bfa_rigging", "parts.blend"), part)
            rig.update_from_editmode()
            socks = [s for s in drop.find_sockets(bpy.context.scene, d["plug"]) if s["armature"] == rig.name]
            st = drop.make_state(bpy.context.evaluated_depsgraph_get(), bpy.context.scene, d, kind, Vector((x, -5.0, z)), Vector((0, 1, 0)), sockets=socks)
            if st.get("kind") == "ok":
                st["attach"] = None
                drop.prepare_build(bpy.context, st)
                adjust.add_new(bpy.context, st, d)
        if adjust.pending():
            bpy.ops.bfa_rig.adjust_apply(parents='REPLACE')
            bpy.ops.object.mode_set(mode='EDIT')          # BFA #7405: this subject is for adjusting again (Build stays in Edit Mode)


def setup():
    step[0] += 1
    wm = bpy.context.window_manager
    win = wm.windows[0] if wm.windows else None
    if win is None:
        return 0.5
    if step[0] == 1:
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        for area in win.screen.areas:
            if area.type == 'VIEW_3D':
                space = area.spaces.active
                space.show_region_asset_shelf = True
                if subject in ("flat", "real"):
                    space.shading.type = 'MATERIAL'
                region = [r for r in area.regions if r.type == 'WINDOW'][0]
                with bpy.context.temp_override(window=win, area=area, region=region):
                    bpy.ops.view3d.view_axis(type='FRONT')
                    bpy.ops.view3d.view_all()
                    try:
                        prepare()
                    except Exception:
                        import traceback
                        log(traceback.format_exc())
                    bpy.ops.view3d.view_all()
        return 1.0
    if selfquit and step[0] < 12:          # the shaders compile first
        return 1.5
    import gpu
    log("KIT READY subject=%s backend=%s" % (subject, gpu.platform.backend_type_get()))
    if selfquit:
        try:
            bpy.ops.screen.screenshot(filepath=os.path.join(W, "local", "screens", "launcher_%s_%s.png" % (subject, gpu.platform.backend_type_get())))
        except Exception as ex:
            log("screenshot failed", ex)
        bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(setup, first_interval=1.5)
