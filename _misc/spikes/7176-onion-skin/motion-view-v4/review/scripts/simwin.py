"""A headless stand-in for a real Bforartists window, closer than the builder's tests: real time, the timer at the interval the add-on asks
for, every redraw runs the add-on's real draw callback (offscreen, which rebuilds the path items like a viewport redraw does), then the
gizmo group poll and the gizmo's draw() (with is_highlight as the C++ gizmo map keeps it), the highlight is decided only on mouse moves
(wm_gizmomap_highlight_find: group poll, then test_select), a press goes to the highlighted gizmo (gizmo_tweak_invoke: group poll, then
invoke; CANCELLED passes through to the tool), a release calls exit(cancel=False) and then a mouse move at the release point
(wm_gizmomap_modal_set: WM_event_add_mousemove). Leaving the region (into a header popover, the sidebar, the Properties editor) clears the
highlight (ED_screen_set_active_region). Import: set MV_CODE to the code folder to test, then `from simwin import *`.
"""
import os, sys, time, types, json, math
CODE = os.environ["MV_CODE"]
sys.path.insert(0, CODE)
import numpy as np
import bpy
import motion_view as MV
from motion_view import mv_cache as C, mv_paths as P, mv_draw as D, mv_runtime as R, mv_edit as E, mv_gizmo as GZ, mv_gesture as G
RT = R.RT
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "tests"))
import gfx

W, H = 1500, 900


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


class Rows:
    def __init__(self, title):
        self.title, self.rows = title, []

    def __call__(self, name, ok, value=None):
        self.rows.append(dict(name=name, ok=bool(ok), value=value))
        print(("OK   " if ok else "BAD  ") + name, "" if value is None else value, flush=True)

    def done(self, fname):
        out = os.path.join(os.path.dirname(HERE), "out")
        os.makedirs(out, exist_ok=True)
        json.dump(dict(title=self.title, rows=self.rows), open(os.path.join(out, fname + ".json"), "w"), indent=1, default=str)
        print("== %s: %d rows, %d bad" % (self.title, len(self.rows), sum(not r["ok"] for r in self.rows)), flush=True)


class Reg:
    def __init__(self, p):
        self.p, self.width, self.height, self.type = p, W, H, 'WINDOW'

    def as_pointer(self):
        return self.p


class Ev:
    pass


def mkev(xy, shift=False, ctrl=False, alt=False, type_='MOUSEMOVE', value='NOTHING'):
    e = Ev()
    e.mouse_region_x, e.mouse_region_y = float(xy[0]), float(xy[1])
    e.shift, e.ctrl, e.alt, e.type, e.value = shift, ctrl, alt, type_, value
    return e


class Window:
    """one 3D view region with our gizmo; time is real"""

    def __init__(self, view, proj):
        self.view, self.proj = view, proj
        self.pm = proj @ view
        self.reg = Reg(4242)
        self.rv3d = types.SimpleNamespace(perspective_matrix=self.pm)
        self.sd = types.SimpleNamespace(type='VIEW_3D', overlay=types.SimpleNamespace(show_overlays=True), show_gizmo=True)
        self.ctx = types.SimpleNamespace(region=self.reg, region_data=self.rv3d, area=None, space_data=self.sd, scene=bpy.context.scene,
                                         workspace=types.SimpleNamespace(status_text_set=self._status), window=None,
                                         window_manager=types.SimpleNamespace(modal_handler_add=lambda op: True))
        self.gz = types.SimpleNamespace(is_highlight=False)
        self.inside = True
        self.mouse = (0.0, 0.0)
        self.modal = False
        self.status = None
        self.off = gfx.Offscreen(W, H)
        self.next_tick = time.perf_counter()
        self.drawn_req = -1
        self.log = []          # (t, what, detail)
        self.passthrough = 0

    def _status(self, t):
        self.status = t

    # ---- C++ side stand-ins
    def poll(self):
        return bool(GZ.MV_GGT_path.poll(self.ctx))

    def redraw(self):
        """a region redraw: POST_VIEW callback (paths rebuilt here like in a viewport), then the gizmo map: group poll, gizmo draw"""
        with self.off.frame(self.view, self.proj):
            RT.drawer.view_cb(_force=True)
        ok = self.poll()
        if ok:
            GZ.MV_GT_path.draw(self.gz, self.ctx)
        self.drawn_req = RT.redraw_requests

    def highlight_find(self):
        ok = self.poll()
        r = GZ.MV_GT_path.test_select(self.gz, self.ctx, self.mouse) if ok else -1
        self.gz.is_highlight = (r == 0)
        return r

    def pump(self, secs):
        """run the timer and redraws for `secs` of real time"""
        t_end = time.perf_counter() + secs
        while True:
            now = time.perf_counter()
            if now >= self.next_tick:
                iv = R.timer_tick()
                self.next_tick = now + (iv if iv is not None else 1.0)
            if RT.redraw_requests != self.drawn_req:
                self.redraw()
            if now >= t_end:
                break
            time.sleep(0.004)

    # ---- user actions
    def move(self, xy, steps=1):
        x0, y0 = self.mouse
        for i in range(steps):
            u = (i + 1) / steps
            self.mouse = (x0 + (xy[0] - x0) * u, y0 + (xy[1] - y0) * u)
            if not self.modal:
                self.highlight_find()
            else:
                GZ.MV_GT_path.modal(self.gz, self.ctx, mkev(self.mouse), set())
            self.pump(0.012)

    def leave(self):
        """the mouse goes to a header popover / the sidebar / another editor: the region's highlight is cleared and it redraws"""
        self.inside = False
        self.gz.is_highlight = False
        self.redraw()

    def enter(self, xy):
        self.inside = True
        self.mouse = tuple(xy)
        self.highlight_find()
        self.pump(0.02)

    def press(self, shift=False, ctrl=False):
        if not self.gz.is_highlight:
            self.passthrough += 1
            self.log.append(("press", "to the tool (no highlight)"))
            return 'TOOL'
        if not self.poll():
            self.passthrough += 1
            self.log.append(("press", "to the tool (group poll false)"))
            return 'TOOL'
        r = GZ.MV_GT_path.invoke(self.gz, self.ctx, mkev(self.mouse, shift, ctrl, False, 'LEFTMOUSE', 'PRESS'))
        if r == {'RUNNING_MODAL'}:
            self.modal = True
            self.log.append(("press", "gizmo modal"))
            return 'GIZMO'
        self.passthrough += 1
        self.log.append(("press", "gizmo refused, to the tool: %s" % self.status))
        return 'REFUSED'

    def release(self):
        if self.modal:
            GZ.MV_GT_path.exit(self.gz, self.ctx, False)
            self.modal = False
            self.highlight_find()                   # WM_event_add_mousemove after the modal ends
        self.pump(0.02)

    def click(self, xy, settle=0.25, shift=False):
        self.move(xy, 3)
        self.pump(settle)
        r = self.press(shift=shift)
        self.pump(0.06)                              # a human click lasts ~60-100 ms: timer ticks run in between
        self.release()
        self.pump(0.3)
        return r


def side_view(center, dist=4.2, side=(1, 0, 0), fov=0.7):
    eye = tuple(np.array(center) + np.array(side, float) * dist)
    return gfx.look_at(eye, tuple(center)), gfx.persp(fov, W / H)


def project(win, pts):
    xy, front = E.project_to_region(win.rv3d, W, H, np.nan_to_num(np.asarray(pts, np.float64)))
    return xy


def launch_like(kind="walk", gizmo=True):
    """what launch_motion_view_user.py does (step 1), on the open scene file"""
    DEF = {"walk": dict(armature="PLAIN ARMATURE A", frame=25, select="mixamorig:Hips"),
           "rigify": dict(armature="RIG BIPED Light", frame=13, select="torso")}[kind]
    MV.register()
    sc = bpy.context.scene
    arm = bpy.data.objects[DEF["armature"]]
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    if arm.mode != 'POSE':
        bpy.ops.object.mode_set(mode='POSE')
    for pb in arm.pose.bones:
        pb.select = pb.name == DEF["select"]
    arm.data.bones.active = arm.data.bones[DEF["select"]]
    sc.frame_set(DEF["frame"])
    pg = bpy.context.window_manager.motion_view
    pg.use_blender_settings = False
    pg.path_type = 'RANGE'
    pg.frame_start, pg.frame_end, pg.frame_step = sc.frame_start, sc.frame_end, 1
    pg.ghost_mode, pg.ghost_before, pg.ghost_after, pg.ghost_style = 'KEYS', 3, 3, 'SOLID'
    pg.color_mode = 'SPEED'
    pg.path_follow_selection = True
    pg.path_bone_point = 'AUTO'
    pg.path_edit = True
    pg.edit_ghost = 'ACTIVE'
    pg.handles_mode = 'GIZMO' if gizmo else 'TOOL'
    RT.setup(R.CfgView(pg, RT), sc)
    RT.pins = []
    pg.ghost_on = True
    pg.paths_on = True
    for _ in range(8):
        RT.tick()
    sp = next((x for x in RT.specs if x.kind == 'BONE'), None)
    ks = [int(round(k)) for k in C.key_frames_of_bone(RT.cache.arms[sp.owner], sp.bone)]
    E.set_selection(RT, {sp.key: {min(ks, key=lambda k: abs(k - sc.frame_current))}})
    return sc, arm, pg, sp


def fill_all(n=400):
    RT.last_update = 0.0
    for _ in range(n):
        RT.tick()
        if not RT.cache.pending():
            break
