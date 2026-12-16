# SPDX-License-Identifier: GPL-2.0-or-later
"""Runs inside the hands-on window started by launch_user_window.ps1: loads the Quick Bendy Bone add-on from the work folder (nothing is installed),
puts the armature of the file in Edit Mode with its chain selected, frames it, opens the sidebar Item tab and prints QUICK BENDY READY.
args after "--": <tag> <logs folder> [<self-test seconds> <status file> <screenshot file>].
Without the self-test arguments nothing here simulates events or quits the window. With them (launch_user_window.ps1 -SelfTestSeconds N) the window
waits N seconds after it is ready, writes the status file, takes a screenshot of the window and quits, so the launcher can be checked without a person."""
import sys, os
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.dirname(HERE)
sys.path.insert(0, W)
A = sys.argv[sys.argv.index("--") + 1:]
tag, logs = A[0], A[1]
SELFTEST = float(A[2]) if len(A) > 4 else 0.0
STATUS = A[3] if len(A) > 4 else None
SHOT = A[4] if len(A) > 4 else None
import bpy
import bfa_quick_bendy

LOG = os.path.join(logs, "launch_user_%s.log" % tag)


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    try:
        open(LOG, "a").write(s + "\n")
    except OSError:
        pass


bfa_quick_bendy.register()
step = [0]


def prepare():
    """Armature in Edit Mode, the chain selected (for the mirrored arms only the left arm: X-mirror brings the right one), view framed."""
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    if not arms:
        log("QUICK BENDY READY (no armature in this file: nothing to convert; add bones in Edit Mode)")
        return
    arm = arms[0]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    arm.show_in_front = True
    win = bpy.context.window_manager.windows[0]
    for area in win.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        region = [r for r in area.regions if r.type == 'WINDOW'][0]
        area.spaces.active.shading.type = 'SOLID'
        area.spaces.active.show_region_ui = True
        for r in area.regions:
            if r.type == 'UI':
                r.active_panel_category = "Item"
        with bpy.context.temp_override(window=win, area=area, region=region):
            bpy.ops.object.mode_set(mode='EDIT')
            eb = arm.data.edit_bones
            left = [b for b in eb if b.name.endswith(".L")]
            pick = [b for b in left] if left else [b for b in eb if b.name != "chest"]
            # frame ALL bones (both arms, a coil seen from where it is widest), then leave only the wanted chain selected
            for b in eb:
                b.select = b.select_head = b.select_tail = True
            ext = [max(v) - min(v) for v in zip(*[tuple(p3) for b in eb for p3 in (b.head, b.tail)])]     # x, y, z extents
            view = 'FRONT'
            if ext[2] < 0.35 * max(ext[0], ext[1]) and ext[1] > 0.4 * ext[0]:
                view = 'TOP'              # wide in x and y, flat in z: a coil lying down
            bpy.ops.view3d.view_axis(type=view)
            bpy.ops.view3d.view_selected()
            area.spaces.active.region_3d.view_distance *= 1.15
            for b in eb:
                b.select = b.select_head = b.select_tail = False
            for b in pick:
                b.select = b.select_head = b.select_tail = True
            if pick:
                eb.active = pick[0]
    log("QUICK BENDY READY: armature", arm.name, "in Edit Mode,", len([b for b in arm.data.edit_bones if b.select]), "bones selected; Armature menu > Quick Bendy Bone")


def selftest_finish():
    """Self-test only: status file (what the window looks like to Python), screenshot, quit. Written before the quit so a crash on exit loses nothing."""
    import json
    info = dict(tag=tag, blender=bpy.app.version_string, build=bpy.app.build_hash.decode(), addon_registered=hasattr(bpy.types, "ARMATURE_OT_bfa_quick_bendy_bone"),
                file=os.path.basename(bpy.data.filepath), windows=len(bpy.context.window_manager.windows))
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    if arms:
        a = arms[0]
        info.update(armature=a.name, mode=a.mode, bones=len(a.data.edit_bones) if a.mode == 'EDIT' else len(a.data.bones),
                    selected_edit_bones=[b.name for b in a.data.edit_bones if b.select] if a.mode == 'EDIT' else [],
                    mirror_x=a.data.use_mirror_x,
                    meshes=[(o.name, len(o.data.vertices), len(o.vertex_groups)) for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)])
    win = bpy.context.window_manager.windows[0]
    for area in win.screen.areas:
        if area.type == 'VIEW_3D':
            info["sidebar_width_px"] = [r.width for r in area.regions if r.type == 'UI'][0]
            info["sidebar_tab"] = [r.active_panel_category for r in area.regions if r.type == 'UI'][0]
            with bpy.context.temp_override(window=win, area=area, region=[r for r in area.regions if r.type == 'WINDOW'][0]):
                try:
                    bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
                except Exception as e:
                    info["redraw_error"] = str(e)
    try:
        with bpy.context.temp_override(window=win, screen=win.screen):
            bpy.ops.screen.screenshot(filepath=SHOT)
        info["screenshot"] = os.path.basename(SHOT)
    except Exception as e:
        info["screenshot_error"] = str(e)
    info["status"] = "ok" if info["addon_registered"] and info.get("screenshot") else "problem"
    with open(STATUS, "w") as fh:
        json.dump(info, fh, indent=1)
    log("SELFTEST", json.dumps(info))
    bpy.ops.wm.quit_blender()
    return None


def selftest_safe():
    try:
        return selftest_finish()
    except Exception:
        import traceback
        log("selftest failed:", traceback.format_exc())
        os._exit(3)


def tick():
    step[0] += 1
    if not bpy.context.window_manager.windows:
        return 0.5
    if step[0] == 1:
        return 0.8
    try:
        prepare()
    except Exception:
        import traceback
        log("prepare failed:", traceback.format_exc())
    if SELFTEST > 0:
        bpy.app.timers.register(selftest_safe, first_interval=SELFTEST)
    return None


bpy.app.timers.register(tick, first_interval=1.0)
