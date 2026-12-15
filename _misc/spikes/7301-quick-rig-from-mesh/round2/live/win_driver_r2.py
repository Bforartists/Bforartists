"""win_driver_rv.py - review live test of Quick Rig from Mesh with REAL simulated events (mouse clicks, keys). Started only by run_win_rv.ps1.
Args after "--": <scenario> <tag> <review dir> <add-on dir (contains bfa_quick_rig)> <bendy dir (contains bfa_quick_bendy)>
Scenarios: explore (screenshots of menus opened by real clicks, to find where to click) | tryme (TRY_ME as written, see test_tryme).
Every step is logged and flushed before it runs. The window quits itself (time limit 260 s inside, the launcher's watchdog outside)."""
import sys, os, json, time, traceback, math
sys.dont_write_bytecode = True
import bpy
import numpy as np
from bpy_extras import view3d_utils

argv = sys.argv[sys.argv.index('--') + 1:]
SCEN, TAG, REV, CODE, BENDY = argv[:5]
sys.path.insert(0, CODE)
sys.path.insert(0, BENDY)
LOG = open(os.path.join(REV, 'logs', 'win_%s.log' % TAG), 'w')
OUT = dict(tag=TAG, scenario=SCEN, code=os.path.basename(CODE), steps=[], checks=[], notes=[])
perf = time.perf_counter
T0 = perf()


def log(*a):
    s = '%7.2f ' % (perf() - T0) + ' '.join(str(x) for x in a)
    LOG.write(s + '\n'); LOG.flush(); print(s, flush=True)


def check(name, ok, **kw):
    OUT['checks'].append(dict(name=name, ok=bool(ok), **kw)); log('CHECK', 'PASS' if ok else 'FAIL', name, json.dumps(kw, default=str)[:400])


def step(name):
    OUT['steps'].append(name); log('STEP', name)


def win():
    return bpy.context.window_manager.windows[0]


def area3d():
    for a in win().screen.areas:
        if a.type == 'VIEW_3D':
            return a


def wregion(a, t='WINDOW'):
    return [r for r in a.regions if r.type == t][0]


def override():
    a = area3d()
    return bpy.context.temp_override(window=win(), area=a, region=wregion(a), screen=win().screen)


def sleep(s):
    return ('sleep', s)


def WH():
    return win().height


def mouse(x, y):
    """x, y in SCREENSHOT pixels (from the top left of the window)"""
    win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=int(x), y=int(WH() - y))


def click(x, y, button='LEFTMOUSE', ctrl=False, shift=False):
    win().event_simulate(type='MOUSEMOVE', value='NOTHING', x=int(x), y=int(WH() - y))
    win().event_simulate(type=button, value='PRESS', x=int(x), y=int(WH() - y), ctrl=ctrl, shift=shift)
    win().event_simulate(type=button, value='RELEASE', x=int(x), y=int(WH() - y), ctrl=ctrl, shift=shift)


KEYS = {'.': 'PERIOD', ' ': 'SPACE', '0': 'ZERO', '1': 'ONE', '2': 'TWO', '3': 'THREE', '4': 'FOUR', '5': 'FIVE', '6': 'SIX',
        '7': 'SEVEN', '8': 'EIGHT', '9': 'NINE', '-': 'MINUS'}


def key(k, ctrl=False, shift=False, alt=False, at=None):
    x, y = at if at else view_centre()
    win().event_simulate(type=k, value='PRESS', x=int(x), y=int(WH() - y), ctrl=ctrl, shift=shift, alt=alt)
    win().event_simulate(type=k, value='RELEASE', x=int(x), y=int(WH() - y), ctrl=ctrl, shift=shift, alt=alt)


def type_text(s, at=None):
    x, y = at if at else view_centre()
    for ch in s:
        t = KEYS.get(ch, ch.upper())
        win().event_simulate(type=t, value='PRESS', x=int(x), y=int(WH() - y), unicode=ch)
        win().event_simulate(type=t, value='RELEASE', x=int(x), y=int(WH() - y))


def view_centre():
    a = area3d(); r = wregion(a)
    return r.x + r.width // 2, WH() - (r.y + r.height // 2)


def to_screen(p):
    """3D point -> screenshot pixel (x from left, y from top)"""
    a = area3d(); r = wregion(a); rv3d = a.spaces.active.region_3d
    v = view3d_utils.location_3d_to_region_2d(r, rv3d, p)
    return (r.x + v[0], WH() - (r.y + v[1])) if v is not None else None


def shot(name):
    p = os.path.join(REV, 'screens', '%s_%s.png' % (TAG, name))
    with override():
        bpy.ops.screen.screenshot(filepath=p)
    log('screenshot', os.path.basename(p))


def meshes():
    return [o for o in bpy.data.objects if o.type == 'MESH']


def state():
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    ms = meshes()
    st = dict(arms=[a.name for a in arms], nbones=[len(a.data.bones) for a in arms], mods=[[m.type for m in o.modifiers] for o in ms],
              groups=[len(o.vertex_groups) for o in ms], mode=bpy.context.object.mode if bpy.context.object else None,
              active=bpy.context.object.name if bpy.context.object else None, selected=[o.name for o in bpy.context.selected_objects])
    dg = bpy.context.evaluated_depsgraph_get(); mx = 0.0
    for o in ms:
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v)
        v0 = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', v0)
        if len(v) == len(v0):
            mx = max(mx, float(np.abs(v - v0).max()))
        ev.to_mesh_clear()
    st['mesh_move'] = round(mx, 5)
    if arms:
        st['bbones'] = sum(1 for b in arms[0].data.bones if b.bbone_segments > 1)
    return st


def last_props():
    ops = bpy.context.window_manager.operators
    if not ops:
        return None
    o = ops[-1]
    d = {'op': o.bl_idname}
    for k in ('shape', 'detail', 'bone_length_auto', 'bone_length', 'weights', 'in_front'):
        if hasattr(o.properties, k):
            d[k] = getattr(o.properties, k)
    return d


def setup():
    import bfa_quick_rig, bfa_quick_bendy
    bfa_quick_rig.register(); bfa_quick_bendy.register()
    log('add-ons', bfa_quick_rig.__file__, bfa_quick_bendy.__file__)
    OUT['addons'] = [os.path.relpath(bfa_quick_rig.__file__, os.path.dirname(REV)), os.path.relpath(bfa_quick_bendy.__file__, os.path.dirname(REV))]
    sp = area3d().spaces.active
    sp.shading.type = 'SOLID'
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    with override():
        bpy.ops.view3d.view_all()
        bpy.ops.ed.undo_push(message='start')
    return sp


def test_explore():
    sp = setup()
    yield sleep(1.0)
    shot('e0_start')
    step('real click on the header menu Object'); click(407, 67); yield sleep(1.0); shot('e1_object_menu'); key('ESC'); yield sleep(0.5)
    ms = meshes()
    if os.environ.get('RV_EXPLORE_SCROLL'):
        ms[0].select_set(True); bpy.context.view_layer.objects.active = ms[0]; yield sleep(0.5)
        click(407, 67); yield sleep(1.0)
        mouse(470, 700); yield sleep(0.3)
        for _ in range(12):
            win().event_simulate(type='WHEELDOWNMOUSE', value='PRESS', x=470, y=WH() - 700); yield sleep(0.05)
        yield sleep(0.5); shot('e1b_object_menu_scrolled'); key('ESC'); yield sleep(0.5)
        click(364, 67); yield sleep(1.0); shot('e1c_add_menu'); key('ESC'); yield sleep(0.5)
    p = to_screen(sum((o.matrix_world.translation for o in ms), ms[0].matrix_world.translation * 0) / len(ms))
    log('mesh origin on screen', p)
    OUT['notes'].append(dict(mesh_origin=p))
    # rig by a script call (explore only), then the Edit Mode header and the Armature menu
    for o in ms:
        o.select_set(True)
    bpy.context.view_layer.objects.active = ms[0]
    with override():
        bpy.ops.object.bfa_quick_rig_from_mesh('EXEC_DEFAULT', True)
    yield sleep(2.0)
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    with override():
        bpy.ops.object.mode_set(mode='EDIT')
    yield sleep(1.0); shot('e2_edit_header')
    hx = float(os.environ.get('RV_ARM_HEADER_X', '0') or 0)
    if hx:
        click(hx, 67); yield sleep(1.0); shot('e3_armature_menu'); key('ESC'); yield sleep(0.5)


def test_explore2():
    """Object menu > Parent sub-menu: where are the Quick Rig entries (round 2 moved them there)."""
    sp = setup()
    ms = meshes()
    for o in ms:
        o.select_set(True)
    bpy.context.view_layer.objects.active = ms[0]
    yield sleep(1.0)
    click(407, 67); yield sleep(1.0)
    mouse(432, 455); yield sleep(1.2); shot('x1_parent_open')
    mouse(560, 455); yield sleep(0.8); shot('x2_parent_submenu')
    key('ESC'); yield sleep(0.3); key('ESC'); yield sleep(0.3)


def find_entry_y(menu_shot_rows):
    return None


def test_tryme():
    """TRY_ME items 1, 2, 3, 4, 7, 8 and Remove, with real events only (clicks at screenshot positions found by the explore run)."""
    sp = setup()
    yield sleep(1.0)
    s0 = state(); log('S0', s0); shot('t00_start')
    # 1. select the mesh by a real click on it
    step('1. click the mesh')
    ms = meshes()
    c = ms[0].matrix_world @ (sum((v.co for v in ms[0].data.vertices), ms[0].data.vertices[0].co * 0) / len(ms[0].data.vertices))
    p = to_screen(c); log('mesh centre on screen', p)
    click(*p); yield sleep(0.8)
    st = state(); check('a real click selects the mesh', ms[0].name in st['selected'], st=st)
    # Object menu > Quick Rig from Mesh by real clicks
    step('1. Object menu > Quick Rig from Mesh (real clicks)')
    yield from click_entry('QR_ENTRY')
    yield sleep(3.0)
    s1 = state(); log('S1', s1); shot('t02_after_run')
    check('Object menu entry ran the operator: one armature, Armature modifier, vertex groups', len(s1['arms']) == 1 and 'ARMATURE' in s1['mods'][0] and s1['groups'][0] > 0, s1=s1, last=last_props())
    OUT['bones_first'] = s1['nbones']
    # 2./3. redo panel: Last button in the top bar, Shape, Detail, Auto Bone Length off, Bone Length 4 and 16, Weights Smooth
    results = []
    def open_last():
        click(1220, 41); yield sleep(1.2)
    def pick_enum(row_y, idx, tagname):
        click(1195, row_y); yield sleep(0.8); shot('t03_%s_menu' % tagname)
        click(1170, row_y + 22 + 22 * idx); yield sleep(2.5)
    def type_field(row_y, text, tagname):
        click(1195, row_y); click(1195, row_y); yield sleep(0.6)
        win().event_simulate(type='A', value='PRESS', x=1195, y=WH() - row_y, ctrl=True); win().event_simulate(type='A', value='RELEASE', x=1195, y=WH() - row_y)
        yield sleep(0.2); type_text(text, at=(1195, row_y)); yield sleep(0.3); shot('t04_%s_typing' % tagname)
        key('RET', at=(1195, row_y)); yield sleep(3.0)
    step('2. redo panel: Shape > Blob'); yield from open_last(); shot('t03_last_panel'); yield from pick_enum(112, 2, 'shape_blob')
    results.append(('shape BLOB', state()['nbones'], last_props()))
    step('2. redo panel: Shape > Limbs and Sheets'); yield from open_last(); yield from pick_enum(112, 1, 'shape_limbs')
    results.append(('shape LIMBS', state()['nbones'], last_props()))
    step('2. redo panel: Shape > Auto'); yield from open_last(); yield from pick_enum(112, 0, 'shape_auto')
    results.append(('shape AUTO', state()['nbones'], last_props()))
    step('2. redo panel: Detail 0.2'); yield from open_last(); yield from type_field(134, '0.2', 'detail02')
    results.append(('detail 0.2', state()['nbones'], last_props()))
    step('2. redo panel: Detail 0.9'); yield from open_last(); yield from type_field(134, '0.9', 'detail09')
    results.append(('detail 0.9', state()['nbones'], last_props()))
    step('3. redo panel: untick Auto Bone Length (click the checkbox)'); yield from open_last(); click(991, 156); yield sleep(3.0); shot('t05_auto_off')
    results.append(('bone length auto off', state()['nbones'], last_props()))
    for bl in ('4', '16'):
        step('3. redo panel: Bone Length %s' % bl); yield from open_last(); yield from type_field(178, bl, 'bl%s' % bl)
        results.append(('bone length %s' % bl, state()['nbones'], last_props()))
    step('4. redo panel: Weights > Smooth'); yield from open_last(); yield from pick_enum(266, 0, 'weights_smooth')
    results.append(('weights SMOOTH', state()['nbones'], last_props()))
    yield from open_last(); shot('t06_last_panel_end'); key('ESC', at=(1195, 300)); yield sleep(0.5)
    for r in results:
        log('REDO', r)
    OUT['redo'] = results
    s_last = state()
    # Ctrl+Z, Ctrl+Shift+Z
    mouse(*view_centre()); yield sleep(0.4)
    step('1. Ctrl+Z'); key('Z', ctrl=True); yield sleep(1.5)
    u = state(); check('Ctrl+Z takes the rig away', not u['arms'] and u['groups'] == s0['groups'], u=u); shot('t07_undo')
    step('1. Ctrl+Shift+Z'); key('Z', ctrl=True, shift=True); yield sleep(1.5)
    r = state(); check('Ctrl+Shift+Z brings the last result back', r['arms'] == s_last['arms'] and r['nbones'] == s_last['nbones'], r=r, last=s_last)
    # 4. Pose Mode, select a limb bone by a click, rotate it with the keymap's rotate key (Ctrl+E), type 30, Enter
    arm = bpy.data.objects[r['arms'][0]]
    step('4. click a bone of the rig (selects the armature), Shift+2 = Pose Mode')
    # the first bone of a limb = a bone whose parent link is not connected (round 2: the hip or shoulder joint at the surface); the longest of them
    cands = [x for x in arm.data.bones if x.parent is not None and not x.use_connect] or list(arm.data.bones)
    cands = [x for x in cands if x.name.startswith(('arm', 'leg', 'wing'))] or cands      # prefer the hip or shoulder joint when the rig has roles
    b = max(cands, key=lambda x: x.length)
    mid = arm.matrix_world @ ((b.head_local + b.tail_local) / 2)
    p = to_screen(mid); log('bone', b.name, 'on screen', p)
    click(*p); yield sleep(0.8)
    st = state(); check('a click on a bone selects the armature (bones are drawn in front)', arm.name in st['selected'], st=st)
    key('TWO', shift=True, at=p); yield sleep(1.0)
    st = state(); check('Shift+2 enters Pose Mode', st['mode'] == 'POSE', st=st)
    click(*p); yield sleep(0.8)
    act = arm.data.bones.active
    check('a click selects the bone', act is not None and act.name == b.name, active=act.name if act else None, wanted=b.name)
    shot('t08_pose_selected')
    step('4. Ctrl+E (rotate in the Bforartists keymap), type 30, Enter')
    key('E', ctrl=True, at=p); yield sleep(0.5); type_text('30', at=p); yield sleep(0.3); key('RET', at=p); yield sleep(1.0)
    st = state(); check('Ctrl+E 30 Enter rotates the limb and the mesh follows', st['mesh_move'] > 1e-3, mesh_move=st['mesh_move'], bone=b.name)
    shot('t10_posed')
    # 8. Quick Bendy Bone on a chain: Edit Mode (2), click the bone, select its chain (Ctrl+L? we use A = select all on a single-chain mesh)
    step('8. Edit Mode (key 2), select the limb chain by clicks (Shift+click every bone of the chain), Armature menu > Quick Bendy Bone')
    key('TWO', at=p); yield sleep(1.0)      # from Pose Mode straight to Edit Mode: the armature stays the active object
    st = state(); check('key 2 enters Edit Mode on the armature', st['mode'] == 'EDIT', st=st)
    chain, cur = [b], b          # the limb's chain: its first bone and the connected bones below it
    while True:
        nxt = [k for k in cur.children if k.use_connect]
        if not nxt:
            break
        cur = nxt[0]; chain.append(cur)
    log('chain', [x.name for x in chain])
    first = True
    for x in chain:
        q = to_screen(arm.matrix_world @ ((x.head_local + x.tail_local) / 2))
        click(*q, shift=not first); first = False; yield sleep(0.5)
    shot('t11_edit_chain_selected')
    sel = [e.name for e in arm.data.edit_bones if e.select]
    check('the chain is selected by clicks', set(sel) >= {x.name for x in chain}, selected=sel, chain=[x.name for x in chain])
    OUT['chain'] = [x.name for x in chain]
    yield from click_entry('ARM_MENU')
    yield sleep(2.5)
    st = state(); shot('t12_after_bendy')
    check('Quick Bendy Bone from the Armature menu made a bendy bone', st.get('bbones', 0) >= 1, st=st, last=last_props())
    # Remove: Object Mode (key 1), click the mesh, Object menu > Remove Quick Rig
    step('7. Object Mode (1), click the mesh, Object menu > Remove Quick Rig')
    key('ONE', at=view_centre()); yield sleep(1.0)
    p = to_screen(c); click(*p); yield sleep(0.8)
    st = state(); log('before remove', st)
    # the Object menu is shorter when the armature is the active object (the bones in front take the click): no scrolling then
    yield from click_entry('QR_REMOVE' if (bpy.context.object and bpy.context.object.type == 'MESH') else 'QR_REMOVE_ARM')
    yield sleep(2.0)
    st = state(); shot('t14_after_remove')
    check('Remove Quick Rig takes armature, modifier and groups away', not st['arms'] and all('ARMATURE' not in m for m in st['mods']) and st['groups'] == s0['groups'], st=st)
    check('Remove Quick Rig also took the bendy shape object away', not [o.name for o in bpy.data.objects if 'Bendy' in o.name], objects=[o.name for o in bpy.data.objects])
    OUT['survived'] = True


ENTRY = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'entries.json')))   # positions found by the explore runs


def click_entry(name):
    """click a menu entry at the position found by the explore runs (env RV_ENTRIES: name -> {header: [x, y], scroll: n, pos: [x, y]});
    the header menu is opened by a real click, a long menu is scrolled with real wheel events over its lower part."""
    e = ENTRY.get(name)
    if not e:
        OUT['notes'].append('no position for ' + name); log('no position for', name); return
    if e.get('header'):
        click(*e['header']); yield sleep(1.0)
    for vx, vy in e.get('via', []):          # round 2: the entries sit in the Parent sub-menu: hover the sub-menu's name first (real mouse moves)
        mouse(vx, vy); yield sleep(1.0)
    if e.get('scroll'):
        mouse(e['pos'][0], e['pos'][1] - 56); yield sleep(0.3)
        for _ in range(e['scroll']):
            win().event_simulate(type='WHEELDOWNMOUSE', value='PRESS', x=int(e['pos'][0]), y=int(WH() - e['pos'][1] + 56)); yield sleep(0.05)
        yield sleep(0.5)
    mouse(*e['pos']); yield sleep(0.4); shot('t_hover_' + name); click(*e['pos'])


def run():
    gen = test_explore() if SCEN == 'explore' else (test_explore2() if SCEN == 'explore2' else test_tryme())
    st = dict(wait=None)

    def finish():
        OUT['elapsed_s'] = round(perf() - T0, 1)
        OUT['all_ok'] = all(c['ok'] for c in OUT['checks']) and 'error' not in OUT
        json.dump(OUT, open(os.path.join(REV, 'results', 'win_%s.json' % TAG), 'w'), indent=1, default=str)
        log('RESULT survived=%s all_ok=%s' % (OUT.get('survived'), OUT['all_ok']))
        try:
            bpy.ops.wm.quit_blender()
        except Exception:
            os._exit(0)

    def tick():
        if perf() - T0 > 260:
            OUT['error'] = 'time limit 260 s'; finish(); return None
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
