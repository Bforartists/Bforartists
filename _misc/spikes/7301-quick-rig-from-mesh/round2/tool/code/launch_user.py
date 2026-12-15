# SPDX-License-Identifier: GPL-2.0-or-later
"""launch_user.py - loaded by launch_user_window.ps1 with --python into the animator's own Bforartists window. No event simulation, no watchdog.
Loads bfa_quick_rig AND bfa_quick_bendy (from the folders given), gets the view ready (solid shading, sidebar open on the Tool tab, view framed on
the mesh, the mesh selected) and prints QUICK RIG READY. Nothing else is done to the file.
Test flag (off by default, builder's check only): QR_SELFTEST=<seconds> makes the window, after that time, run the operator on the mesh with an undo push
(as a menu call does), take two screenshots (before, after), write a status file and quit.
Usage (from the launcher): bforartists --factory-startup <session copy> --python launch_user.py -- <quick_rig dir> <quick_bendy dir> <mesh tag> <log dir>"""
import sys, os, json, time, traceback
import bpy

A = sys.argv[sys.argv.index('--') + 1:]
RIGDIR, BENDYDIR, TAG, LOGS = A[0], A[1], A[2], A[3]
SELFTEST = float(os.environ.get('QR_SELFTEST', '0') or 0)
for d in (RIGDIR, BENDYDIR):
    if d not in sys.path:
        sys.path.insert(0, d)
ST = {'step': 0, 'errors': [], 't0': time.perf_counter()}


def win_area():
    wm = bpy.context.window_manager
    win = wm.windows[0]
    for a in win.screen.areas:
        if a.type == 'VIEW_3D':
            return win, a, [r for r in a.regions if r.type == 'WINDOW'][0], a.spaces.active
    raise RuntimeError('no 3D view')


def override():
    win, a, r, sp = win_area()
    return bpy.context.temp_override(window=win, area=a, region=r, screen=win.screen)


def meshes_of_tag():
    """the objects the window starts with: the whole file for one test mesh; for the grid file nothing is selected (the animator clicks one)."""
    ms = [o for o in bpy.data.objects if o.type == 'MESH']
    return ms


def select_group(name):
    """select the objects of a collection (grid file)."""
    c = bpy.data.collections.get(name)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    if c is None:
        return []
    objs = [o for o in c.objects if o.type == 'MESH']
    for o in objs:
        o.select_set(True)
    if objs:
        bpy.context.view_layer.objects.active = objs[0]
    return objs


def frame(objs):
    win, a, r, sp = win_area()
    with override():
        if objs:
            for o in bpy.context.view_layer.objects:
                o.select_set(o in objs)
            bpy.ops.view3d.view_selected()
        else:
            bpy.ops.view3d.view_all()


def tick():
    try:
        if ST['step'] == 0:
            ST['step'] = 1
            import bfa_quick_rig, bfa_quick_bendy
            bfa_quick_rig.register()
            bfa_quick_bendy.register()
            win, a, r, sp = win_area()
            sp.shading.type = 'SOLID'
            sp.show_region_ui = True
            sp.overlay.show_wireframes = False
            ms = meshes_of_tag()
            if TAG == 'all':
                for o in bpy.context.view_layer.objects:
                    o.select_set(False)
                frame([])
                ST['objs'] = []
            else:
                for o in bpy.context.view_layer.objects:
                    o.select_set(o.type == 'MESH')
                bpy.context.view_layer.objects.active = ms[0] if ms else None
                ST['objs'] = ms
                frame(ms)
            print('QUICK RIG READY', TAG, 'meshes', len(ms), flush=True)
            return 1.0
        if ST['step'] == 1:
            ST['step'] = 2
            win, a, r, sp = win_area()
            for rg in a.regions:
                if rg.type == 'UI':
                    pass
            os.makedirs(LOGS, exist_ok=True)
            if SELFTEST > 0:
                return SELFTEST
            return None
        if ST['step'] == 2 and SELFTEST > 0:
            ST['step'] = 3
            shots = os.path.join(os.path.dirname(os.path.abspath(LOGS)), 'screens')
            os.makedirs(shots, exist_ok=True)
            if TAG == 'all':
                objs = select_group('duck_rubber')
                frame(objs)
            else:
                objs = ST['objs']
            with override():
                bpy.ops.screen.screenshot(filepath=os.path.join(shots, 'selftest_%s_1_before.png' % TAG))
            return 1.0
        if ST['step'] == 3:
            ST['step'] = 4
            objs = [o for o in bpy.context.view_layer.objects if o.select_get() and o.type == 'MESH']
            t0 = time.perf_counter()
            with override():
                r = bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True)
            ST['op'] = (list(r), time.perf_counter() - t0)
            arm = bpy.context.view_layer.objects.active
            win, a, rg, sp = win_area()
            with override():
                if arm is not None and arm.type == 'ARMATURE':
                    bpy.ops.object.mode_set(mode='POSE')
                    # rotate the first bone of the longest child chain a little so the screenshot shows the rig works
                    pbs = [pb for pb in arm.pose.bones if pb.parent is not None and not pb.bone.use_connect or (pb.parent is not None and pb.parent.parent is None)]
                    if pbs:
                        pbs[-1].rotation_mode = 'XYZ'
                        pbs[-1].rotation_euler = (0.5, 0, 0)
                    sp.overlay.show_bones = True
                bpy.ops.view3d.view_selected() if arm is not None else None
            return 1.0
        if ST['step'] == 4:
            ST['step'] = 5
            shots = os.path.join(os.path.dirname(os.path.abspath(LOGS)), 'screens')
            with override():
                bpy.ops.screen.screenshot(filepath=os.path.join(shots, 'selftest_%s_2_after.png' % TAG))
            arm = bpy.context.view_layer.objects.active
            s = {'tag': TAG, 'operator': ST.get('op'), 'armature': arm.name if arm else None, 'bones': len(arm.data.bones) if arm and arm.type == 'ARMATURE' else None,
                 'mode': arm.mode if arm else None, 'errors': ST['errors'],
                 'menu_entries': [t for t in ('VIEW3D_MT_object_parent', 'VIEW3D_MT_armature_add') if hasattr(bpy.types, t)]}
            json.dump(s, open(os.path.join(LOGS, 'selftest_%s.json' % TAG), 'w'), indent=1, default=str)
            print('SELFTEST DONE', json.dumps(s, default=str), flush=True)
            return 1.5
        if ST['step'] == 5:
            bpy.ops.wm.quit_blender()
    except Exception:
        ST['errors'].append(traceback.format_exc())
        print('QUICK RIG ERROR', traceback.format_exc(), flush=True)
        if SELFTEST > 0:
            ST['step'] = 5
            return 1.0
    return None


bpy.app.timers.register(tick, first_interval=1.5, persistent=True)
