# SPDX-License-Identifier: GPL-2.0-or-later
"""Runs inside the hands-on window (started by launch_user_window.ps1): enables the add-on from the work folder, switches the kit on,
frames the subject and prints KIT READY with the active shelf and the backend.
args after "--": <subject stand|light|apose|sculpt|... partarm|parttail|parttorso|partleg|tube> <logs folder> [selfquit]
#7324: partarm, parttail, parttorso, partleg open an ordinary armature (the contract removed) to try Make Part on; tube is the light biped with a tapered tube beside it; every subject has the
user parts library (library\live) registered, so the four test parts are in the shelf."""
import sys, os, json
sys.dont_write_bytecode = True      # Blender ignores PYTHONDONTWRITEBYTECODE: keep caches out of the add-on folder
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, W)
sys.path.insert(0, HERE)
A = sys.argv[sys.argv.index("--") + 1:]
subject, logs = A[0], A[1]
selfquit = len(A) > 2 and A[2] == "selfquit"
import bpy
import intree_swap          # #7382: the changed interface script, for this window only; before the add-on registers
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
from bfa_rigging import partedit as _P
_P.register_library(bpy.context, os.path.join(W, "library", "live"))          # BFA #7324: the user parts library of the test parts
bodies = {"stand": "BIPED Light", "light": "BIPED Light", "flow": "BIPED Light", "apose": "GEO-body_female_stylized", "sculpt": None, "two": None, "robot": None, "alien": None, "bones": None, "rigged": "RGF BIPED Light",
          "partarm": None, "parttail": None, "parttorso": None, "partleg": None, "tube": "BIPED Light", "dog": None, "wing": None, "neck": None, "start": None,
          "wzarm": None, "wztail": None, "wzleg": None, "wzhindleg": None, "wzwing": None, "wzneck": None, "wzinsect": None}   # review patch: sculpt selects nothing (a selected mesh is the only target)
body = bpy.data.objects[bodies[subject]] if bodies[subject] else None
if subject == "sculpt":
    bpy.context.window_manager.bfa_rig_max_radius = 0.3          # the sculpted arms are giants (an arm 2 m long, radius up to 0.3 m); round 3 used 0.2
if subject == "stand":
    # the stand's spine socket points up; an arm built on it with no mesh under the cursor goes out to the side
    for o in bpy.data.objects:
        if o.type == 'ARMATURE' and "spine_3" in o.data.bones:
            o.data.bones["spine_3"]["bfa_rig_socket_dir"] = [-1.0, 0.0, 0.0]
WZ_OBJ = {"wz" + n: n for n in ("arm", "tail", "leg", "hindleg", "wing", "neck", "insect")}
PART_OBJ = {"partarm": "Arm FKIK", "parttail": "Tail Six", "parttorso": "Torso Simple", "partleg": "Leg Rigify L", "dog": "rv_hindleg", "wing": "rv_wing", "neck": "rv_neck"}
part_rig = None
if subject in WZ_OBJ:          # no asset yet: the wizard's test rigs as tests/w_rigs.py wrote them
    part_rig = bpy.data.objects[json.load(open(os.path.join(W, "blend", "wz_%s.json" % WZ_OBJ[subject])))["rig"]]
if subject in PART_OBJ:
    part_rig = bpy.data.objects[PART_OBJ[subject]]
    for k in ("bfa_rigging_part", "bfa_rigging_part_version"):
        if k in part_rig.keys():
            del part_rig[k]          # an ordinary armature again: Make Part offers the first guess
if subject == "tube":
    import bmesh, math
    from mathutils import Vector
    me = bpy.data.meshes.new("TubeMesh"); bm = bmesh.new(); rings = []
    for i in range(45):
        t = i / 44; a_ = 1.2 * t; c_ = Vector((1.3 + 0.75 * math.sin(a_), 0.0, 1.3 - 0.75 * (1 - math.cos(a_)))); tg = Vector((math.cos(a_), 0.0, -math.sin(a_))); r_ = 0.065 - 0.04 * t
        up_ = tg.cross(Vector((0, 1, 0))).normalized()
        rings.append([bm.verts.new(c_ + (Vector((0, 1, 0)) * math.cos(2 * math.pi * k / 14) + up_ * math.sin(2 * math.pi * k / 14)) * r_) for k in range(14)])
    for i in range(44):
        for k in range(14):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % 14], rings[i + 1][(k + 1) % 14], rings[i + 1][k]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1]); bm.normal_update(); bm.to_mesh(me); bm.free()
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("Tube", me))
log("part objects linked into the scene (must be empty):", [o.name for o in bpy.context.scene.objects if o.name.startswith("Part")])
step = [0]


def setup():
    step[0] += 1
    wm = bpy.context.window_manager
    win = wm.windows[0] if wm.windows else None
    if win is None:
        return 0.5
    if step[0] == 1:
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        if part_rig is not None:
            bpy.context.view_layer.objects.active = part_rig
            part_rig.select_set(True)
        if body is not None:          # "two": nothing selected, so both meshes are targets (a selected mesh would be the only one: the preselection filter)
            bpy.context.view_layer.objects.active = body
            body.select_set(True)
        for area in win.screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.show_region_asset_shelf = True
                region = [r for r in area.regions if r.type == 'WINDOW'][0]
                with bpy.context.temp_override(window=win, area=area, region=region):
                    bpy.ops.view3d.view_axis(type='FRONT')
                    if body is not None or part_rig is not None:
                        bpy.ops.view3d.view_selected()
                    elif subject in ("sculpt", "robot", "alien", "bones"):
                        if subject == "robot":          # BFA #7288: frame the limb of the file the subject is about, then select nothing (a selected mesh would be the only target)
                            arms = [o for o in bpy.data.collections["NoRig-Arm-RobotParts"].objects if o.type == 'MESH']
                        elif subject == "alien":
                            arms = [bpy.data.objects["Volume173_Volume172_0"], bpy.data.objects["Volume173_Volume81_copy000_0"]]
                        elif subject == "bones":
                            arms = [bpy.data.objects["Object_4"]]
                        else:
                            arms = [o for o in bpy.context.view_layer.objects if o.type == 'MESH']      # review patch: frame both arms, then select nothing
                        for o in arms:
                            o.select_set(True)
                        bpy.ops.view3d.view_selected()
                        for o in arms:
                            o.select_set(False)
                    else:
                        bpy.ops.view3d.view_all()
        return 1.0
    shelf = None
    for area in win.screen.areas:
        if area.type == 'VIEW_3D':
            reg = [r for r in area.regions if r.type == 'ASSET_SHELF']
            if reg:
                with bpy.context.temp_override(window=win, area=area, region=reg[0]):
                    sh = getattr(bpy.context, "asset_shelf", None)
                    shelf = sh.bl_idname if sh else None
    import gpu
    log("KIT READY subject=%s shelf=%s backend=%s" % (subject, shelf, gpu.platform.backend_type_get()))
    if selfquit:
        try:
            bpy.ops.screen.screenshot(filepath=os.path.join(W, "screens", "launcher_%s_%s.png" % (subject, gpu.platform.backend_type_get())))
        except Exception as ex:
            log("screenshot failed", ex)
        bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(setup, first_interval=1.5)
