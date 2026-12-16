"""R7: the drop operator's own methods driven headless with stand-ins for the window, areas, regions, view and events (no GPU, the draw
function is never called). Checks the pixel-to-ray path (RegionView with a real view3d_utils call on a stand-in region and region data),
release over the shelf and the sidebar, the throttle, F and the wheel, the release path, cancel, the exception path inside the build.
Run on torso_socket.blend."""
import sys, os, types, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_build import *
from bpy_extras import view3d_utils

out = {}
drop.register()
defn = definition()
ctx = bpy.context
wm = ctx.window_manager
rig = bpy.data.objects["Arm"]; body = bpy.data.objects["BIPED Light"]
MB = body.matrix_world
R = json.load(open(os.path.join(RV, "tmp", "refs_biped_light.json")))
JR = {k: MB @ Vector(v) for k, v in R["R"].items() if v}


def proj_persp(lens=50.0, sensor=36.0, near=0.1, far=1000.0):
    fx = 2 * lens / sensor
    fy = fx * W_PX / H_PX
    return Matrix(((fx, 0, 0, 0), (0, fy, 0, 0), (0, 0, -(far + near) / (far - near), -2 * far * near / (far - near)), (0, 0, -1, 0)))


def proj_ortho(half_w=1.25, near=-500.0, far=500.0):
    half_h = half_w * H_PX / W_PX
    return Matrix(((1 / half_w, 0, 0, 0), (0, 1 / half_h, 0, 0), (0, 0, -2 / (far - near), -(far + near) / (far - near)), (0, 0, 0, 1)))


class RV3D:
    def __init__(self, cam):
        rot = Matrix((cam.right, cam.up, -cam.fwd)).transposed().to_4x4()
        rot.translation = cam.eye
        self.view_matrix = rot.inverted()
        self.is_perspective = cam.mode != "ortho"
        self.view_perspective = 'PERSP' if self.is_perspective else 'ORTHO'
        self.window_matrix = proj_persp() if self.is_perspective else proj_ortho()
        self.perspective_matrix = self.window_matrix @ self.view_matrix


class Region:
    def __init__(self, type, x, y, w, h, data=None):
        self.type, self.x, self.y, self.width, self.height, self.data = type, x, y, w, h, data


class Area:
    def __init__(self, regions):
        self.type, self.regions = 'VIEW_3D', regions
    def tag_redraw(self):
        pass


class Win:
    def __init__(self, areas):
        self.screen = types.SimpleNamespace(areas=areas)
        self.cursor, self.sets, self.restores = None, 0, 0
    def cursor_modal_set(self, c):
        self.cursor = c; self.sets += 1
    def cursor_modal_restore(self):
        self.cursor = None; self.restores += 1


class Ctx:
    def __init__(self, win):
        self.window = win
        self.window_manager = types.SimpleNamespace(windows=[types.SimpleNamespace(screen=win.screen)], bfa_rig_variant=wm.bfa_rig_variant,
                                                    bfa_rig_flip_root=False, bfa_rig_max_radius=0.12,
                                                    event_timer_add=lambda *a, **k: "T", event_timer_remove=lambda t: None)
        self.scene, self.view_layer, self.workspace = bpy.context.scene, bpy.context.view_layer, None
    def evaluated_depsgraph_get(self):
        return bpy.context.evaluated_depsgraph_get()


class Ev:
    def __init__(self, type, value='PRESS', x=0, y=0):
        self.type, self.value, self.mouse_x, self.mouse_y = type, value, x, y


def make_op(c, release_mode=True):
    op = types.SimpleNamespace(defn=defn, sockets=drop.find_sockets(bpy.context.scene, defn["plug"]), release_mode=release_mode, dirty=False,
                               last_cost=0.0, last_end=0.0, last_xy=None, reports=[], searches=0)
    op.state = {"kind": "outside", "sockets": op.sockets}
    for n in ("update", "confirm", "cancel_drop", "set_status", "_modal", "modal", "cancel"):
        setattr(op, n, types.MethodType(getattr(drop.BFA_RIG_OT_drop_part, n), op))
    real_search = types.MethodType(drop.BFA_RIG_OT_drop_part.search, op)

    def counted(c_, e_):
        op.searches += 1
        return real_search(c_, e_)
    op.search = counted
    op.report = lambda lvl, msg: op.reports.append((sorted(lvl), msg))
    op.session = drop.DropSession()
    op.session.begin(c.window, None, None)
    return op


# 1. pixel -> ray through RegionView, against the review camera
target = MB @ Vector((0, 0, 0.9))
OFF = (48, 26)                     # the WINDOW region's offset in the window (toolbar, header)
rows = []
for mode in ("persp", "ortho"):
    cam = PixCam(target, 0, 0, mode, 5.0)
    rv = RV3D(cam)
    reg = Region('WINDOW', OFF[0], OFF[1], W_PX, H_PX, rv)
    for p in (JR["shoulder"], (JR["elbow"] + JR["wrist"]) / 2, MB @ Vector((0.0, 0.0, 1.2))):
        px = cam.px_of(p)
        o1, d1 = cam.ray_px(*px)
        o2, d2 = drop.RegionView(reg, rv).ray_at(px)
        ang = math.degrees(d1.angle(d2))
        line = ((p - o2) - d2 * (p - o2).dot(d2)).length * 1000
        rows.append(dict(mode=mode, angle_deg=round(ang, 5), point_to_module_ray_mm=round(line, 3), origin_depth_m=round((p - o2).dot(d2), 1)))
out["region_view_rays"] = rows

# 2. a window with a 3D View: WINDOW region with overlapping shelf (bottom), sidebar (right), toolbar (left), header (top)
cam = PixCam(target, 0, 0, "ortho", 5.0)
rv = RV3D(cam)
regs = [Region('WINDOW', OFF[0], OFF[1], W_PX, H_PX, rv),
        Region('ASSET_SHELF', OFF[0], OFF[1], W_PX, 110), Region('ASSET_SHELF_HEADER', OFF[0], OFF[1] + 110, 300, 24),
        Region('UI', OFF[0] + W_PX - 280, OFF[1], 280, H_PX), Region('TOOLS', OFF[0], OFF[1], 40, H_PX), Region('HEADER', OFF[0], OFF[1] + H_PX - 26, W_PX, 26)]
win = Win([Area(regs)])
c = Ctx(win)


def wxy(p):
    x, y = cam.px_of(p)
    return int(round(x + OFF[0])), int(round(y + OFF[1]))


sock = [s for s in drop.find_sockets(bpy.context.scene, defn["plug"]) if s["bone"] == "spine_3"][0]
sx, sy = wxy(sock["pos"])
fx, fy = wxy((JR["elbow"] + JR["wrist"]) / 2)
checks = {}
op = make_op(c)
op.update(c, Ev('MOUSEMOVE', 'NOTHING', sx, sy), force=True)
checks["over the socket: state ok, socket hot"] = (op.state["kind"], op.state.get("socket_index"))
op._modal(c, Ev('MOUSEMOVE', 'NOTHING', sx, OFF[1] + 50))
checks["mouse over the shelf: outside"] = op.state["kind"]
op._modal(c, Ev('MOUSEMOVE', 'NOTHING', OFF[0] + W_PX - 100, sy))
checks["mouse over the sidebar: outside"] = op.state["kind"]
nb = len(rig.data.bones)
r = op._modal(c, Ev('LEFTMOUSE', 'RELEASE', sx, OFF[1] + 50))
checks["release over the shelf: result, bones added, cursor restored"] = (sorted(r), len(rig.data.bones) - nb, win.cursor, len(drop._session_handles))
# 3. throttle: a search that cost 50 ms is followed by moves within 50 ms: they wait for the timer
op = make_op(c)
op.update(c, Ev('MOUSEMOVE', 'NOTHING', fx, fy), force=True)
op.last_cost, op.last_end = 50.0, time.perf_counter()
n0 = op.searches
op._modal(c, Ev('MOUSEMOVE', 'NOTHING', fx + 3, fy))
op._modal(c, Ev('MOUSEMOVE', 'NOTHING', fx + 6, fy))
moved_searches, dirty = op.searches - n0, op.dirty
op._modal(c, Ev('TIMER', 'NOTHING', fx + 6, fy))
checks["throttle: two moves within the last search's cost run no search, the timer runs one"] = (moved_searches, dirty, op.searches - n0, op.dirty)
op.last_cost = 5.0
n1 = op.searches
op._modal(c, Ev('MOUSEMOVE', 'NOTHING', fx + 9, fy))
checks["cheap last search: the next move searches at once"] = op.searches - n1
# 4. F and wheel through the modal on the stand-in context (the window manager stand-in holds the properties)
c.window_manager.bfa_rig_flip_root = False
op._modal(c, Ev('F', 'PRESS', fx, fy)); a1 = c.window_manager.bfa_rig_flip_root
r0 = op.state["tube"]["points"][0].copy() if op.state.get("tube", {}).get("ok") else None
op._modal(c, Ev('F', 'PRESS', fx, fy)); a2 = c.window_manager.bfa_rig_flip_root
op._modal(c, Ev('F', 'RELEASE', fx, fy)); a3 = c.window_manager.bfa_rig_flip_root
checks["F press flips, press again flips back, release does nothing"] = (a1, a2, a3)
seen = []
for _ in range(3):
    op._modal(c, Ev('WHEELUPMOUSE', 'PRESS', fx, fy)); seen.append((c.window_manager.bfa_rig_variant, len(op.state["tube"]["joints"]) if op.state.get("tube") else None))
checks["wheel: variant and planned joints"] = seen
# 5. release on the forearm (no socket): builds a new armature on the stand's mesh (the 'miss' case of R3)
c.window_manager.bfa_rig_variant = "arm"
nobj = len(bpy.data.objects)
r = op._modal(c, Ev('LEFTMOUSE', 'RELEASE', fx, fy))
checks["release on the forearm (no socket): result, new objects, body modifiers"] = (sorted(r), len(bpy.data.objects) - nobj, [m.type for m in body.modifiers], op.reports[-1:] if op.reports else None)
drop.remove_last_built()
checks["after remove last: body parent (was Arm)"] = body.parent.name if body.parent else None
# 6. Esc and right button
op = make_op(c)
r = op._modal(c, Ev('ESC', 'PRESS', fx, fy))
checks["Esc: result, cursor, handlers"] = (sorted(r), win.cursor, len(drop._session_handles))
# 7. an error inside the build on release: what stays
op = make_op(c)
op.update(c, Ev('MOUSEMOVE', 'NOTHING', fx, fy), force=True)
op.state["variant"] = "chain2"             # planned joints of the arm, recipe of the chain: the builder raises
nobj = sorted(o.name for o in bpy.data.objects)
r = op.confirm(c)
left = sorted(set(o.name for o in bpy.data.objects) - set(nobj))
checks["error inside the build: result, objects left behind (no undo step is pushed for CANCELLED)"] = (sorted(r), left, op.reports[-1:])
out["checks"] = {k: v for k, v in checks.items()}
drop.unregister()
out["handlers_after_unregister"] = len(drop._session_handles)
write_json("r7_module.json", out)
for k, v in out["checks"].items():
    print("R7 %-95s %s" % (k, v))
print("R7 rays", out["region_view_rays"])
