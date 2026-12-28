# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, point 3: ways of adding a second limb, from the launcher's start (Object Mode, body centred, front view). Same script on the earlier and the new add-on."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L, live_e as E
import live_t_common as T
import bpy, numpy as np
from mathutils import Vector
from bfa_rigging import drop, adjust as A, tool, overlay
R = {}
def rpos(p):
    q = L.view_to_window(p); return (int(q[0]), int(q[1]))
def labels(): return [p["label"] for p in A.parts()]
def words(): return dict(mode=bpy.context.mode, tool=tool._tool_idname(bpy.context.workspace), parts=labels(), rig=A.ADJ.get("rig"))
def reset(mirror=False):
    if bpy.context.object is not None and bpy.context.mode != 'OBJECT':
        with L.override(): bpy.ops.object.mode_set(mode='OBJECT')
    A.end_session(quiet=True)
    for o in [o for o in bpy.data.objects if o.type == 'ARMATURE']: bpy.data.objects.remove(o)
    for o in bpy.data.objects:
        if o.type == 'MESH':
            o.parent = None
            for m in [m for m in o.modifiers if m.type == 'ARMATURE']: o.modifiers.remove(m)
            o.vertex_groups.clear()
    tool.STATE["sig"] = None
    with L.override(): bpy.ops.bfa_rig.armature_assets_add()
    bpy.context.edit_object.data.use_mirror_x = mirror
    yield L.sleep(0.9)
def gest(part, at, n=12, dt=0.03, hold=0.0, first=0.05, settle=1.2, dz=2):
    """one hand-like drag: press, n moves of any size, release"""
    p0 = L.tile_pos(part)
    k0 = len(drop.INVOKES)
    L.send('MOUSEMOVE', 'NOTHING', p0[0] - 4, p0[1]); yield L.sleep(0.05)
    L.send('MOUSEMOVE', 'NOTHING', *p0); yield L.sleep(0.12)
    L.send('LEFTMOUSE', 'PRESS', *p0); yield L.sleep(first)
    # threshold phase as a hand makes it: a few small moves
    for i in range(1, 7):
        L.send('MOUSEMOVE', 'NOTHING', p0[0] + i * dz, p0[1] + i * dz * 2); yield L.sleep(0.012)
    q0 = (p0[0] + 6 * dz, p0[1] + 12 * dz)
    for i in range(1, n + 1):
        L.send('MOUSEMOVE', 'NOTHING', *[int(v) for v in L.lerp(q0, at, i / n)]); yield L.sleep(dt)
    if hold: yield L.sleep(hold)
    L.send('LEFTMOUSE', 'RELEASE', *at)
    yield L.sleep(0.05)
    if settle:
        yield L.until(lambda: not drop._session_handles, 15.0); yield L.sleep(settle)
    R["inv"] = len(drop.INVOKES) - k0
def rep(name, want, **kw):
    n = len(A.pending_new()); L.check(name, n == want, got=n, invoked=R.get("inv"), **words(), **kw)
def test():
    yield L.sleep(1.0); yield from E.escape_splash()
    body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices)); body.location.x = 0.0; bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects: o.select_set(False)
    yield from L.frame_on([body], height_px=430, centre_px=(520, 460))
    bpy.context.scene.cursor.location = (0, 0, 0)
    mw = body.matrix_world; V = np.array([tuple(mw @ v.co) for v in body.data.vertices]); lo, hi = V.min(0), V.max(0); H = hi[2] - lo[2]
    def at_x(x):
        s = V[np.abs(V[:, 0] - x) < 0.015 * H]; return Vector((x, float((s[:, 1].min() + s[:, 1].max()) / 2), float((s[:, 2].min() + s[:, 2].max()) / 2)))
    aL, aR, lL, lR = at_x(0.27 * H), at_x(-0.27 * H), Vector((0.06 * H, 0, lo[2] + 0.30 * H)), Vector((-0.06 * H, 0, lo[2] + 0.30 * H))
    P = lambda v: rpos(v)
    yield from reset(); L.screenshot("start")
    yield from gest("arm", P(aL)); yield from gest("leg", P(lL)); rep("A hand-speed: arm then leg", 2)
    yield from gest("arm", P(aR)); yield from gest("leg", P(lR)); rep("A then the other two", 4)
    yield from reset()
    yield from gest("arm", P(aL), n=3, dt=0.01, first=0.01, settle=0); yield from gest("leg", P(lL), n=3, dt=0.01, first=0.01, settle=1.5); rep("B quick, no pause between", 2)
    yield from reset()
    yield from gest("arm", P(aL), n=70, dt=0.008, hold=0.6); yield from gest("leg", P(lL), n=70, dt=0.008, hold=0.6); rep("C slow, many small moves", 2)
    # release over the first asset's handle / capsule
    arm = A.pending_new()[0] if A.pending_new() else None
    yield from reset()
    yield from gest("arm", P(aL)); arm = A.current()
    yield from gest("leg", P(arm["pos"][arm["joint_names"][1]]), hold=0.3); rep("D released over a handle of the first", 2)
    yield from reset(); yield from gest("arm", P(aL)); arm = A.current(); j = arm["joint_names"]
    yield from gest("arm", P(arm["pos"][j[1]].lerp(arm["pos"][j[2]], 0.5)), hold=0.3); rep("D released over the capsule: same limb again", 2)
    yield from reset(); yield from gest("arm", P(aL)); arm = A.current()
    # double click on the asset, then drag the second
    for _ in range(2):
        L.send('LEFTMOUSE', 'PRESS', *P(aL)); yield L.sleep(0.04); L.send('LEFTMOUSE', 'RELEASE', *P(aL)); yield L.sleep(0.04)
    yield L.sleep(0.3); yield from gest("leg", P(lL)); rep("E after a double click", 2)
    for mode in ('TWEAK', 'MOVE'):
        yield from reset(); yield from gest("arm", P(aL)); arm = A.current(); h = P(arm["pos"][arm["joint_names"][1]])
        bpy.context.window_manager.bfa_rig_adj_mode = 'TWEAK'
        L.send('MOUSEMOVE', 'NOTHING', *h); yield L.sleep(0.1); L.send('LEFTMOUSE', 'PRESS', *h); yield L.sleep(0.05)
        for i in range(1, 6): L.send('MOUSEMOVE', 'NOTHING', h[0], h[1] + 5 * i); yield L.sleep(0.02)
        L.send('LEFTMOUSE', 'RELEASE', h[0], h[1] + 25); yield L.sleep(0.3)
        bpy.context.window_manager.bfa_rig_adj_mode = mode
        yield from gest("leg", P(lL)); rep("F after a handle drag, %s" % mode, 2, selected=len(A.ADJ.get("selected", ())))
        bpy.context.window_manager.bfa_rig_adj_mode = 'TWEAK'
    yield from reset(True)
    yield from gest("arm", P(aL)); yield from gest("leg", P(lL)); rep("G mirror, from +X", 4)
    yield from reset(True)
    yield from gest("arm", P(aR)); yield from gest("leg", P(lR)); rep("G mirror, from -X", 4)
    # a click on the tile (no drag), then a click in the view; then a second one
    yield from reset()
    for part, at in (("arm", aL), ("leg", lL)):
        t = L.tile_pos(part); k0 = len(drop.INVOKES)
        yield from E.click(t, settle=0.4); yield from E.click(P(at), settle=1.5); R["inv"] = len(drop.INVOKES) - k0
    rep("H click the tile, click the limb, twice", 2)
    yield from reset()
    t = L.tile_pos("arm"); yield from E.click(t, settle=0.3)          # a press that was too short to be a drag, then the drag
    yield from gest("arm", P(aL)); rep("I click on the tile, then a drag from it: one arm", 1, live=len(drop._session_handles))
    yield from gest("leg", P(lL)); rep("I then a leg", 2, live=len(drop._session_handles))
    L.send('ESC', 'PRESS', 600, 400); yield L.sleep(0.4)
    # left Edit Mode with something waiting, then the Add menu again
    yield from reset(); yield from gest("arm", P(aL)); n1 = A.ADJ.get("rig")
    with L.override(): bpy.ops.object.mode_set(mode='OBJECT')
    yield L.sleep(0.8); L.screenshot("object_mode")
    with L.override(): bpy.ops.bfa_rig.armature_assets_add()
    yield L.sleep(0.8)
    yield from gest("leg", P(lL)); L.screenshot("add_again")
    rep("J Tab out, Add menu again, drag a leg", 2, rigs=[o.name for o in bpy.data.objects if o.type == 'ARMATURE'], hint=(overlay.HINT.get(L.region(L.area3d()[1], 'WINDOW').as_pointer()) or {}).get("title"), reports=bpy.context.window_manager.operators[-1].bl_idname if bpy.context.window_manager.operators else "")
    # built, then another limb
    yield from reset(); yield from gest("arm", P(aL))
    yield from E.key('RET', 760, 300); yield L.sleep(2.5); L.screenshot("built")
    L.log("after build", words(), L.active_shelf())
    yield from T.back()          # BFA #7405: the Tweak tool is active after a Build
    yield from gest("leg", P(lL)); rep("K after Build, back in Edit Mode, a leg", 1)
    yield from E.key('RET', 760, 300); yield L.sleep(2.0)
    if A.ADJ.get("ask_parent"): L.log("asks parents")
    L.log("built 2", words(), [c.name for o in bpy.data.objects if o.type == 'ARMATURE' for c in A.asset_colls(o)])
L.run(test, limit=330)
