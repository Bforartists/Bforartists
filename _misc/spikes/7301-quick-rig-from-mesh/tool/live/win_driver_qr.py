"""win_driver_qr.py - R7: one self-quitting test window for Quick Rig from Mesh with REAL simulated events. Started only by run_win.ps1.
Args after "--": <scenario> <tag> <work dir> <code_ref dir>
Scenarios: explore (screenshots of the header and the Object menu to find where to click) | run (the full scenario below)
Every step is logged and flushed BEFORE it runs, so a crash shows the step that crashed."""
import sys, os, json, time, traceback, math
sys.dont_write_bytecode = True
import bpy
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
SCEN, TAG, WORK, CODEREF = argv[0], argv[1], argv[2], argv[3]
sys.path.insert(0, WORK)
sys.path.insert(0, CODEREF)
LOG = open(os.path.join(WORK, 'logs', 'win_%s.log' % TAG), 'w')
OUT = dict(tag=TAG, scenario=SCEN, blender=bpy.app.version_string, build=bpy.app.build_hash.decode(), steps=[], checks=[])
perf = time.perf_counter
T0 = perf()


def log(*a):
    s = '%7.2f ' % (perf() - T0) + ' '.join(str(x) for x in a)
    LOG.write(s + '\n'); LOG.flush(); print(s, flush=True)


def check(name, ok, **kw):
    OUT['checks'].append(dict(name=name, ok=bool(ok), **kw))
    log('CHECK', 'PASS' if ok else 'FAIL', name, json.dumps(kw, default=str)[:300])


def step(name):
    OUT['steps'].append(name); log('STEP', name)


def win():
    return bpy.context.window_manager.windows[0]


def area3d():
    for a in win().screen.areas:
        if a.type == 'VIEW_3D':
            return a
    raise RuntimeError('no 3D view')


def wregion(a, t='WINDOW'):
    return [r for r in a.regions if r.type == t][0]


def override():
    a = area3d()
    return bpy.context.temp_override(window=win(), area=a, region=wregion(a), screen=win().screen)


def sleep(s):
    return ('sleep', s)


def mouse(x, y):
    win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=int(x), y=int(y))


def click(x, y, button='LEFTMOUSE'):
    win().event_simulate(type=button, value='PRESS', x=int(x), y=int(y))
    win().event_simulate(type=button, value='RELEASE', x=int(x), y=int(y))


def key(k, ctrl=False, shift=False, alt=False, unicode=None, x=None, y=None):
    a = area3d(); r = wregion(a)
    if x is None:
        x, y = r.x + r.width // 2, r.y + r.height // 2
    win().event_simulate(type=k, value='PRESS', x=x, y=y, ctrl=ctrl, shift=shift, alt=alt, unicode=unicode)
    win().event_simulate(type=k, value='RELEASE', x=x, y=y, ctrl=ctrl, shift=shift, alt=alt)


def shot(name):
    p = os.path.join(WORK, 'screens', '%s_%s.png' % (TAG, name))
    with override():
        bpy.ops.screen.screenshot(filepath=p)
    log('screenshot', p)


def objs():
    return [o for o in bpy.data.objects if o.type == 'MESH']


def state():
    ob = bpy.data.objects
    arms = [o for o in ob if o.type == 'ARMATURE']
    meshes = objs()
    st = dict(arms=[a.name for a in arms], nbones=[len(a.data.bones) for a in arms],
              mods=[[m.type for m in o.modifiers] for o in meshes], groups=[len(o.vertex_groups) for o in meshes],
              mode=bpy.context.object.mode if bpy.context.object else None, active=bpy.context.object.name if bpy.context.object else None)
    dg = bpy.context.evaluated_depsgraph_get()
    mx = 0.0
    for o in meshes:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v)
        v0 = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', v0)
        if len(v) == len(v0):
            mx = max(mx, float(np.abs(v - v0).max()))
        ev.to_mesh_clear()
    st['mesh_move'] = round(mx, 5)
    return st


def same_scene(a, b):
    return (a['arms'], a['nbones'], a['mods'], a['groups']) == (b['arms'], b['nbones'], b['mods'], b['groups'])


def header_menu_positions():
    """x of the header menu buttons: not exposed; found by the screenshot in the explore scenario."""
    return None


def test_explore():
    import bfa_quick_rig
    bfa_quick_rig.register()
    area3d().spaces.active.shading.type = 'SOLID'
    for o in bpy.context.view_layer.objects:
        o.select_set(o.type == 'MESH')
    bpy.context.view_layer.objects.active = objs()[0]
    with override():
        bpy.ops.view3d.view_selected()
    yield sleep(1.0)
    a = area3d()
    log('area', a.x, a.y, a.width, a.height, [(r.type, r.x, r.y, r.width, r.height) for r in a.regions])
    shot('0_start')
    # open the Object menu by a call; screenshot
    with override():
        bpy.ops.wm.call_menu('INVOKE_DEFAULT', name='VIEW3D_MT_object')
    yield sleep(1.0)
    shot('1_object_menu')
    key('ESC'); yield sleep(0.5)


def test_cube():
    key('ESC'); yield sleep(0.4)
    with override():
        bpy.ops.ed.undo_push(message='start')
        bpy.ops.mesh.primitive_cube_add('INVOKE_DEFAULT', True, size=2.0)
    yield sleep(1.0)
    wh = win().height
    mouse(1220, wh - 41); yield sleep(0.3); click(1220, wh - 41); yield sleep(1.0)
    shot('c1_panel')
    o = bpy.context.object
    log('cube dims before', tuple(o.dimensions))
    # first numeric field of the panel: Size at about y=112
    mouse(1195, wh - 112); yield sleep(0.3); click(1195, wh - 112); click(1195, wh - 112); yield sleep(0.8)
    win().event_simulate(type='A', value='PRESS', x=1195, y=wh - 112, ctrl=True); win().event_simulate(type='A', value='RELEASE', x=1195, y=wh - 112); yield sleep(0.3)
    for ch, t in (('5', 'FIVE'),):
        win().event_simulate(type=t, value='PRESS', x=1195, y=wh - 112, unicode=ch); win().event_simulate(type=t, value='RELEASE', x=1195, y=wh - 112)
    shot('c2_typing')
    win().event_simulate(type='RET', value='PRESS', x=1195, y=wh - 112); win().event_simulate(type='RET', value='RELEASE', x=1195, y=wh - 112)
    yield sleep(1.5)
    o = bpy.context.object
    log('cube dims after', tuple(o.dimensions))
    shot('c3_after')
    OUT['survived'] = True


def test_run():
    import bfa_quick_rig, bfa_quick_bendy
    bfa_quick_rig.register()
    bfa_quick_bendy.register()
    sp = area3d().spaces.active
    sp.shading.type = 'SOLID'
    key('ESC'); yield sleep(0.4)
    for o in bpy.context.view_layer.objects:
        o.select_set(o.type == 'MESH')
    bpy.context.view_layer.objects.active = objs()[0]
    with override():
        bpy.ops.ed.undo_push(message='select mesh')
        bpy.ops.view3d.view_selected()
    yield sleep(0.8)
    s0 = state(); log('S0', s0)
    shot('00_start')
    # ---- 1. the operator from the Add menu (Shift+A, type to search, Enter)
    step('Shift+A, type "quick rig", Enter (real key events)')
    a = area3d(); r = wregion(a)
    cx, cy = r.x + r.width // 2, r.y + r.height // 2
    mouse(cx, cy); yield sleep(0.3)
    key('A', shift=True, x=cx, y=cy); yield sleep(0.8)
    shot('01_add_menu')
    for ch in 'quick rig':
        if ch == ' ':
            win().event_simulate(type='SPACE', value='PRESS', x=cx, y=cy, unicode=' ')
            win().event_simulate(type='SPACE', value='RELEASE', x=cx, y=cy)
        else:
            win().event_simulate(type=ch.upper(), value='PRESS', x=cx, y=cy, unicode=ch)
            win().event_simulate(type=ch.upper(), value='RELEASE', x=cx, y=cy)
        yield sleep(0.05)
    yield sleep(0.8)
    shot('02_add_menu_search')
    key('RET', x=cx, y=cy); yield sleep(3.0)
    s1 = state(); log('S1', s1)
    check('operator ran from the Add menu search (an armature exists, the mesh has an Armature modifier and vertex groups)',
          len(s1['arms']) == 1 and 'ARMATURE' in s1['mods'][0] and s1['groups'][0] > 0, s1=s1)
    nb1 = s1['nbones'][0] if s1['nbones'] else 0
    shot('03_after_run')
    # undo the menu run and run again the way the interface calls an operator from a button (INVOKE_DEFAULT, undo pushed): its redo panel is then the real one
    step('Ctrl+Z, then INVOKE_DEFAULT run'); key('Z', ctrl=True); yield sleep(1.5)
    with override():
        bpy.ops.object.bfa_quick_rig_from_mesh('INVOKE_DEFAULT', True)
    yield sleep(3.0)
    s1b = state(); log('S1b', s1b)
    # Bforartists shows the redo panel as the 'Last' button popover in the top bar: one real click on it
    wh = win().height
    mouse(1220, wh - 41); yield sleep(0.4); click(1220, wh - 41); yield sleep(1.2)
    shot('03b_last_panel')
    # ---- 2. the redo panel with REAL clicks: Shape menu > Limbs and Sheets, then Detail typed 0.2, then Shape > Blob
    nbones = []
    nb1 = state()['nbones'][0]
    def open_last():
        mouse(1220, wh - 41); yield sleep(0.3); click(1220, wh - 41); yield sleep(1.0)
    def pick_shape(idx):
        # panel is open: click the Shape drop-down (row y=112 in screenshot pixels), then item idx (0 Auto, 1 Limbs, 2 Blob), rows 22 px apart below it
        mouse(1195, wh - 112); yield sleep(0.3); click(1195, wh - 112); yield sleep(0.8)
        shot('04_shape_menu_%d' % idx)
        y = 112 + 22 + 22 * idx
        mouse(1170, wh - y); yield sleep(0.3); click(1170, wh - y); yield sleep(2.0)
    step('real clicks: Last panel, Shape > Limbs and Sheets'); yield from open_last(); yield from pick_shape(1)
    st = state(); nbones.append(st['nbones'][0] if st['nbones'] else 0); log('S_click1', st)
    _o = bpy.context.window_manager.operators[-1]; log('ops.LAST_REPORT', __import__('bfa_quick_rig.ops', fromlist=['x']).LAST_REPORT[0]); log('last op props after click1: shape', _o.properties.shape, 'detail', _o.properties.detail, 'n ops', len(bpy.context.window_manager.operators))
    shot('05_after_shape_click')
    step('real clicks: Last panel, Detail typed 0.2'); yield from open_last()
    mouse(1195, wh - 134); yield sleep(0.3)
    click(1195, wh - 134); click(1195, wh - 134); yield sleep(0.8)
    win().event_simulate(type='A', value='PRESS', x=1195, y=wh - 134, ctrl=True); win().event_simulate(type='A', value='RELEASE', x=1195, y=wh - 134); yield sleep(0.3)
    for ch in ('0', '.', '2'):
        win().event_simulate(type={'.': 'PERIOD'}.get(ch, 'ZERO' if ch == '0' else 'TWO'), value='PRESS', x=1195, y=wh - 134, unicode=ch)
        win().event_simulate(type={'.': 'PERIOD'}.get(ch, 'ZERO' if ch == '0' else 'TWO'), value='RELEASE', x=1195, y=wh - 134)
        yield sleep(0.1)
    shot('06_detail_typing')
    win().event_simulate(type='RET', value='PRESS', x=1195, y=wh - 134); win().event_simulate(type='RET', value='RELEASE', x=1195, y=wh - 134)
    yield sleep(2.5)
    st = state(); nbones.append(st['nbones'][0] if st['nbones'] else 0); log('S_click2', st)
    _o = bpy.context.window_manager.operators[-1]; log('last op props after click2: shape', _o.properties.shape, 'detail', _o.properties.detail)
    shot('07_after_detail')
    step('real clicks: Last panel, Shape > Blob'); yield from open_last(); yield from pick_shape(2)
    st = state(); nbones.append(st['nbones'][0] if st['nbones'] else 0); log('S_click3', st)
    for k, st_ in enumerate([st]):
        check('after the real clicks one armature and one modifier', len(st_['arms']) == 1 and st_['mods'][0].count('ARMATURE') == 1, st=st_)
    log('bones after the four redo changes', nbones, '(first run %d)' % nb1)
    check('the real redo-panel clicks change the rig (bone counts differ)', len(set(nbones + [nb1])) > 1, bones=nbones, first=nb1)
    s_last = state()
    shot('06_after_redo')
    # ---- 3. Ctrl+Z and Ctrl+Shift+Z with real keys
    key('ESC'); yield sleep(0.4); mouse(cx, cy); yield sleep(0.5)      # close the Last panel, mouse back over the viewport
    step('Ctrl+Z'); key('Z', ctrl=True); yield sleep(1.5)
    u1 = state(); log('U1', u1)
    check('Ctrl+Z (after three redo-panel changes) takes the rig away completely', same_scene(u1, s0), u1=u1, s0=s0)
    shot('07_after_undo')
    step('Ctrl+Shift+Z'); key('Z', ctrl=True, shift=True); yield sleep(1.5)
    r1 = state(); log('R1', r1)
    check('Ctrl+Shift+Z brings back the last result', same_scene(r1, s_last), r1=r1, last=s_last)
    shot('08_after_redo_key')
    # ---- 4. Pose Mode with a limb rotated
    step('Pose Mode, rotate a limb')
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    with override():
        bpy.ops.ed.undo_push(message='select rig')
        bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='POSE')
    yield sleep(0.8)
    # first bone of a child chain, the one with the most descendants
    def depth(b):
        return 1 + max([depth(c) for c in b.children] or [0])
    kids = [b for b in arm.data.bones if b.parent is not None and b.name.startswith('limb')]
    kids = [b for b in kids if b.parent.name.split('.')[0:2] != b.name.split('.')[0:2]] or kids
    first = max(kids, key=depth) if kids else arm.data.bones[-1]
    pb = arm.pose.bones[first.name]
    pb.rotation_mode = 'XYZ'
    pb.rotation_euler = (math.radians(40), 0, 0)
    arm.data.bones.active = first
    with override():
        bpy.ops.ed.undo_push(message='pose a limb')
        bpy.ops.view3d.view_selected()
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
    yield sleep(1.0)
    sp.overlay.show_bones = True
    st = state(); log('S_pose', st)
    check('a rotated limb moves the mesh', st['mesh_move'] > 1e-4, mesh_move=st['mesh_move'], bone=first.name)
    with override():
        bpy.ops.view3d.view_all()
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
    yield sleep(0.8)
    shot('09_pose_limb')
    step('back to Object Mode, Remove Quick Rig through the Object menu operator (undo pushed)')
    with override():
        bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode='OBJECT')
        for o in bpy.context.view_layer.objects:
            o.select_set(o.type == 'MESH')
        bpy.context.view_layer.objects.active = objs()[0]
        rr = bpy.ops.object.bfa_quick_rig_remove('EXEC_DEFAULT', True)
    yield sleep(1.0)
    s_rm = state(); log('S_removed', s_rm, rr)
    check('Remove takes armature, modifier and groups away', not s_rm['arms'] and 'ARMATURE' not in s_rm['mods'][0] and s_rm['groups'][0] == 0, s=s_rm)
    shot('10_after_remove')
    OUT['survived'] = True


def run():
    gen = test_explore() if SCEN == 'explore' else test_cube() if SCEN == 'cube' else test_run()
    st = dict(wait=None)

    def finish():
        OUT['elapsed_s'] = round(perf() - T0, 1)
        OUT['all_ok'] = all(c['ok'] for c in OUT['checks']) and 'error' not in OUT
        json.dump(OUT, open(os.path.join(WORK, 'results', 'win_%s.json' % TAG), 'w'), indent=1, default=str)
        log('RESULT survived=%s all_ok=%s' % (OUT.get('survived'), OUT['all_ok']))
        try:
            bpy.ops.wm.quit_blender()
        except Exception:
            os._exit(0)

    def tick():
        if perf() - T0 > 200:
            OUT['error'] = 'time limit 200 s'; finish(); return None
        if st['wait'] is not None:
            if perf() < st['wait']:
                return 0.02
            st['wait'] = None
        try:
            r = next(gen)
        except StopIteration:
            finish(); return None
        except Exception:
            OUT['error'] = traceback.format_exc(); log(OUT['error']); finish(); return None
        if r and r[0] == 'sleep':
            st['wait'] = perf() + r[1]
        return 0.02
    bpy.app.timers.register(tick, first_interval=1.5, persistent=True)


run()
