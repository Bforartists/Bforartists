"""win_review.py - REVIEW OF ROUND 2: copy of the builder's live/win_driver_r2.py (unchanged parts) plus the review scenarios pieces, recog, explore15 at the end.
Original header: win_driver_rv.py - review live test of Quick Rig from Mesh with REAL simulated events (mouse clicks, keys). Started only by run_win_rv.ps1.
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
    bpy.context.view_layer.objects.active = None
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


def free_point(arm, x):
    """REVIEW (point 7): the point along bone x (20 to 80 % of its length) whose screen position is farthest from every other bone's projected centre line,
    so the click cannot land on another bone drawn over it (the builder's glove run clicked the middle of limb.K.001 and got main.008)."""
    others = [b for b in arm.data.bones if b != x]
    segs = []
    for b in others:
        h, t = to_screen(arm.matrix_world @ b.head_local), to_screen(arm.matrix_world @ b.tail_local)
        if h is not None and t is not None:
            segs.append((np.array(h), np.array(t)))
    best, bd = None, -1
    for f in np.linspace(0.2, 0.8, 13):
        q = np.array(to_screen(arm.matrix_world @ (x.head_local * (1 - f) + x.tail_local * f)))
        d = min(float(np.linalg.norm(q - (a + (bb - a) * np.clip(np.dot(q - a, bb - a) / max(np.dot(bb - a, bb - a), 1e-9), 0, 1)))) for a, bb in segs) if segs else 1e9
        if d > bd:
            best, bd = q, d
    log('free point of', x.name, 'clearance px', round(bd, 1))
    return tuple(best)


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
    if os.environ.get('RV_DESELECT_FIRST'):
        # REVIEW (point 7): a click in empty space first (deselects everything), so the first chain click does not land on a bone that is already selected
        # (Blender then cycles to the next bone under the mouse)
        click(700, 640); yield sleep(0.6)
        log('after empty click, selected', [e.name for e in arm.data.edit_bones if e.select])
    first = True
    for x in chain:
        q = free_point(arm, x) if os.environ.get('RV_FREE_CLICK') else to_screen(arm.matrix_world @ ((x.head_local + x.tail_local) / 2))
        log('chain click', x.name, q)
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



# =====================================================================================================================================
# REVIEW scenarios (real events unless marked "script")
# =====================================================================================================================================
def centre_of(o):
    import mathutils
    vs = o.data.vertices
    c = sum((v.co for v in vs), mathutils.Vector()) / len(vs)
    return o.matrix_world @ c


def data_counts():
    return dict(objects=len(bpy.data.objects), meshes=len(bpy.data.meshes), armatures=len(bpy.data.armatures), collections=len(bpy.data.collections),
                curves=len(bpy.data.curves), actions=len(bpy.data.actions), object_names=sorted(o.name for o in bpy.data.objects))


def world_mats():
    return {o.name: [round(x, 6) for r in o.matrix_world for x in r] for o in meshes()}


def object_moves():
    dg = bpy.context.evaluated_depsgraph_get(); out = {}
    for o in meshes():
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v)
        v0 = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', v0)
        out[o.name] = round(float(np.abs(v - v0).max()), 5) if len(v) == len(v0) else None
        ev.to_mesh_clear()
    return out


def test_pieces():
    """Separate Pieces in a window (lamp, chair) and the trousers: select every part by real clicks (Shift+click), Object > Parent > Quick Rig from Mesh by clicks,
    rigid weights checked (script read), one part posed by Shift+2, click, Ctrl+E 40 Enter; the trousers also get Shape > Limbs and Sheets in the redo panel."""
    sp = setup()
    yield sleep(1.0)
    ms = meshes(); s0 = state(); d0 = data_counts(); log('S0', s0); shot('p00_start')
    step('select every part: a real click on the biggest part, then the key A (Select All in the Bforartists keymap)')
    big = max(ms, key=lambda o: len(o.data.vertices))
    click(*to_screen(centre_of(big))); yield sleep(0.6)
    key('A', at=view_centre()); yield sleep(0.6)
    st = state(); check('a click and the key A select every part', set(st['selected']) == {o.name for o in ms}, selected=st['selected'], parts=[o.name for o in ms])
    step('Object > Parent > Quick Rig from Mesh (real clicks); when the sub-menu opened elsewhere (it depends on the selection), the sidebar button (real click)')
    yield from click_entry('QR_ENTRY'); yield sleep(3.0)
    if not [o for o in bpy.data.objects if o.type == 'ARMATURE']:
        key('ESC'); yield sleep(0.3); key('ESC'); yield sleep(0.3)
        OUT['notes'].append('menu position missed: the sidebar button was clicked')
        yield from click_entry('QR_SIDEBAR'); yield sleep(3.0)
    s1 = state(); shot('p02_after_run'); log('S1', s1)
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    check('one armature', len(arm) == 1, s1=s1)
    if not arm:
        return
    arm = arm[0]
    OUT['bones'] = [b.name for b in arm.data.bones]
    # rigid: every vertex has exactly one group with weight 1 (script read)
    rig_ok = True
    for o in [o for o in ms if any(m.type == 'ARMATURE' for m in o.modifiers)]:
        for v in o.data.vertices:
            gs = [g.weight for g in v.groups if g.weight > 1e-6]
            if len(gs) != 1 or abs(gs[0] - 1) > 1e-4:
                rig_ok = False; break
    check('every vertex follows exactly one bone with weight 1 (rigid pieces)', rig_ok, bones=len(arm.data.bones))
    if TAG.find('trousers') >= 0 or os.environ.get('RV_SHAPE_LIMBS'):
        results = []
        def open_last():
            click(1220, 41); yield sleep(1.2)
        step('redo panel: Shape > Limbs and Sheets (real clicks)'); yield from open_last(); shot('p03_last_panel')
        click(1195, 112); yield sleep(0.8); shot('p03_shape_menu'); click(1170, 112 + 22 + 22 * 1); yield sleep(3.0)
        results.append(('LIMBS', state()['nbones'], last_props())); shot('p04_limbs')
        step('redo panel: Shape > Auto again'); yield from open_last(); click(1195, 112); yield sleep(0.8); click(1170, 112 + 22); yield sleep(3.0)
        results.append(('AUTO', state()['nbones'], last_props())); shot('p05_auto_again')
        OUT['redo'] = results; log('REDO', results)
        arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    # pose: the bone with the most descendants that is not the root of the rig, at its middle
    def ndesc(b):
        return len(b.children_recursive)
    cands = [b for b in arm.data.bones if b.parent is not None]
    b = max(cands, key=lambda x: (ndesc(x), x.length))
    mid = arm.matrix_world @ ((b.head_local + b.tail_local) / 2)
    p = to_screen(mid); log('bone', b.name, 'descendants', ndesc(b), 'on screen', p)
    click(*p); yield sleep(0.8)
    key('TWO', shift=True, at=p); yield sleep(1.0)
    st = state(); check('Shift+2 enters Pose Mode', st['mode'] == 'POSE', st=st)
    click(*p); yield sleep(0.8)
    act = arm.data.bones.active
    check('a click selects the part bone', act is not None and act.name == b.name, active=act.name if act else None, wanted=b.name)
    key('E', ctrl=True, at=p); yield sleep(0.5); type_text('40', at=p); yield sleep(0.3); key('RET', at=p); yield sleep(1.0)
    mv = object_moves(); OUT['moves'] = mv; log('MOVES', mv)
    carried = {o.name for o in ms if any(g.name in {x.name for x in [b] + list(b.children_recursive)} for g in o.vertex_groups)}
    check('the posed part and the parts below it move, the others stay', all((mv[o] or 0) > 1e-3 for o in mv if o in carried) and all((mv[o] or 0) < 1e-6 for o in mv if o not in carried),
          moves=mv, carried=sorted(carried))
    shot('p06_posed')
    OUT['survived'] = True


def test_recog():
    """Recognition by data in a window: run by the menu, rename a bone in Pose Mode with F2 (the name popup; the Outliner's double-click calls the same rename),
    rename the armature object with F2, run again on the mesh (must refuse), Quick Bendy Bone on a chain, then Remove by the menu; leftover data checked (script read)."""
    sp = setup()
    yield sleep(1.0)
    ms = meshes(); s0 = state(); d0 = data_counts(); m0 = world_mats(); log('S0', s0, d0)
    c = centre_of(ms[0]); p = to_screen(c)
    step('click the mesh, Object > Parent > Quick Rig from Mesh'); click(*p); yield sleep(0.8)
    yield from click_entry('QR_ENTRY'); yield sleep(3.0)
    s1 = state(); shot('r02_after_run'); log('S1', s1)
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    cands = [x for x in arm.data.bones if x.parent is not None and not x.use_connect and x.name.startswith(('leg', 'arm'))] or [x for x in arm.data.bones if x.parent is not None]
    b = max(cands, key=lambda x: x.length)
    q = to_screen(arm.matrix_world @ ((b.head_local + b.tail_local) / 2))
    step('Pose Mode, click the bone, F2, type a new name, Enter'); click(*q); yield sleep(0.8); key('TWO', shift=True, at=q); yield sleep(1.0); click(*q); yield sleep(0.8)
    old = arm.data.bones.active.name if arm.data.bones.active else None
    key('F2', at=q); yield sleep(0.8); shot('r03_f2_popup')
    win().event_simulate(type='A', value='PRESS', x=int(q[0]), y=int(WH() - q[1]), ctrl=True); win().event_simulate(type='A', value='RELEASE', x=int(q[0]), y=int(WH() - q[1]))
    type_text('mythigh', at=q); yield sleep(0.3); key('RET', at=q); yield sleep(0.8)
    names = [x.name for x in arm.data.bones]
    check('F2 renamed the bone', 'mythigh' in names and old not in names, old=old, names=names[:30])
    check('the vertex group was renamed with it', any(g.name == 'mythigh' for g in ms[0].vertex_groups), groups=[g.name for g in ms[0].vertex_groups][:30])
    step('Object Mode (1), F2 on the armature object, type a new name'); key('ONE', at=q); yield sleep(1.0)
    key('F2', at=q); yield sleep(0.8)
    win().event_simulate(type='A', value='PRESS', x=int(q[0]), y=int(WH() - q[1]), ctrl=True); win().event_simulate(type='A', value='RELEASE', x=int(q[0]), y=int(WH() - q[1]))
    type_text('myrig', at=q); yield sleep(0.3); key('RET', at=q); yield sleep(0.8)
    check('F2 renamed the armature object', 'myrig' in bpy.data.objects, objects=[o.name for o in bpy.data.objects])
    shot('r04_renamed')
    step('click the mesh, Object > Parent > Quick Rig from Mesh again: must refuse'); p = to_screen(c); click(*p); yield sleep(0.8)
    st = state(); log('before second run', st)
    yield from click_entry('QR_ENTRY'); yield sleep(2.5)
    st2 = state(); shot('r05_second_run')
    check('the second run is refused after the renames (no new armature, nothing changed)', len(st2['arms']) == 1 and st2['nbones'] == s1['nbones'] and st2['groups'] == st['groups'], st2=st2)
    step('Quick Bendy Bone on a chain: click a bone, key 2 (Edit Mode), click and Shift+click the chain, Armature menu > Quick Bendy Bone')
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    b = arm.data.bones['mythigh'] if 'mythigh' in arm.data.bones else b
    chain, cur = [b], b
    while True:
        nxt = [k for k in cur.children if k.use_connect]
        if not nxt:
            break
        cur = nxt[0]; chain.append(cur)
    q = to_screen(arm.matrix_world @ ((b.head_local + b.tail_local) / 2))
    click(*q); yield sleep(0.8); key('TWO', at=q); yield sleep(1.0)
    st = state(); check('key 2 enters Edit Mode on the armature', st['mode'] == 'EDIT', st=st)
    first = True
    for x in chain:
        qq = to_screen(arm.matrix_world @ ((x.head_local + x.tail_local) / 2)); click(*qq, shift=not first); first = False; yield sleep(0.5)
    sel = [e.name for e in arm.data.edit_bones if e.select]; log('chain', [x.name for x in chain], 'selected', sel)
    yield from click_entry('ARM_MENU'); yield sleep(2.5)
    st = state(); shot('r06_after_bendy'); log('after bendy', st, data_counts())
    check('Quick Bendy Bone made a bendy bone', st.get('bbones', 0) >= 1, st=st)
    step('Object Mode (1), click the mesh, Object > Parent > Remove Quick Rig')
    key('ONE', at=view_centre()); yield sleep(1.0)
    p = to_screen(c); click(*p); yield sleep(0.8)
    yield from click_entry('QR_REMOVE' if (bpy.context.object and bpy.context.object.type == 'MESH') else 'QR_REMOVE_ARM'); yield sleep(2.0)
    st = state(); d1 = data_counts(); shot('r07_after_remove'); log('after remove', st, d1)
    check('Remove after renames and Quick Bendy Bone: no armature, no modifier, no groups', not st['arms'] and all('ARMATURE' not in m for m in st['mods']) and st['groups'] == s0['groups'], st=st)
    check('no leftover data (objects, meshes, armatures, curves, collections, actions as at the start)', d1 == d0, start=d0, end=d1)
    check('the mesh is back where it was (world matrix) and has no parent', world_mats() == m0 and all(o.parent is None for o in ms), parents=[(o.name, o.parent.name if o.parent else None) for o in ms])
    OUT['survived'] = True


def test_explore15():
    """explore: the launcher's own window (launch_user.py ran before this script, 1500 x 900): Object menu > Parent, Add > Armature, the Last button, the sidebar."""
    yield sleep(2.0)
    shot('x0_start')
    click(407, 67); yield sleep(1.0); mouse(432, 455); yield sleep(1.2); shot('x1_parent'); mouse(560, 455); yield sleep(0.8); shot('x2_parent_sub')
    key('ESC'); yield sleep(0.3); key('ESC'); yield sleep(0.3)
    click(364, 67); yield sleep(1.0); shot('x3_add_menu'); key('ESC'); yield sleep(0.3)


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
    gen = {'explore': test_explore, 'explore2': test_explore2, 'pieces': test_pieces, 'recog': test_recog, 'explore15': test_explore15}.get(SCEN, test_tryme)()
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
