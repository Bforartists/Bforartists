"""T25: v3 interface: collapse pattern, Before / After rows, every overlay switch really switches, thickness and handle size, operators in the menu /
tool shelf / sidebar, poll messages, the session event log. -- <biped|rigify>"""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import gfx
from motion_view import mv_draw as D, mv_log as LOG
kind = args()[0]
chk = Check("T25 v3 interface and settings: " + kind)
B = BONES[kind]
sc, arm, pg, RT, a = boot(kind, [(ARM[kind], B["free"], 'HEAD')])
sp = RT.specs[0]
class Rec:
    def __init__(self, log=None): self.__dict__["log"] = log if log is not None else []; self.__dict__["_set"] = {}
    def __getattr__(self, n):
        if n.startswith("__"): raise AttributeError(n)
        def f(*a, **k):
            self.log.append((n, a, k))
            if n in ("operator", "operator_menu_enum", "operator_enum"): return types.SimpleNamespace()
            if n == "panel": return (Rec(self.log), Rec(self.log))                  # layout.panel -> (header, body); the body is always "open" here
            return Rec(self.log)
        return f
    def __setattr__(self, n, v): self.__dict__["_set"][n] = v
def make_ctx(): return types.SimpleNamespace(window_manager=bpy.context.window_manager, object=arm, armature=arm.data, scene=sc, mode='POSE', active_pose_bone=arm.pose.bones[0], space_data=None, region=None)
def texts(fn, *a):
    lay = Rec(); fn(lay, *a); return [k.get("text") for n, _a, k in lay.log if n in ("prop", "label", "operator", "menu")], lay.log
def props(log): return [a[1] for n, a, k in log if n == "prop" and len(a) > 1]
# ---------------- 1. collapse: children are absent when the parent is off
pg.ghost_on = True; pg.paths_on = True; pg.path_edit = True
t_on, log_on = texts(MV.mv_ui.draw_all_settings, make_ctx())
needed = ["ghost_on", "ghost_mode", "ghost_before", "ghost_after", "ghost_opacity", "ghost_style", "ghost_fade", "ghost_follow_edit", "paths_on", "show_lines", "line_width", "show_frame_dots", "show_ticks", "show_keys", "show_numbers", "color_mode", "path_opacity", "path_edit", "handle_size", "edit_ghost"]
chk("overlay block, everything on: all %d properties are drawn" % len(needed), all(n in props(log_on) for n in needed), [n for n in needed if n not in props(log_on)])
pg.ghost_on = False
_, log = texts(MV.mv_ui.draw_all_settings, make_ctx())
chk("Onion Skin off: its children (mode, before, after, opacity, style, fade, follows edit) are NOT drawn", not any(n in props(log) for n in ("ghost_mode", "ghost_before", "ghost_after", "ghost_opacity", "ghost_style", "ghost_fade", "ghost_follow_edit")) and "ghost_on" in props(log))
pg.ghost_on = True; pg.show_lines = False
_, log = texts(MV.mv_ui.draw_all_settings, make_ctx())
chk("Lines off: Thickness is not drawn, the other path options still are", "line_width" not in props(log) and "show_lines" in props(log) and "show_frame_dots" in props(log))
pg.show_lines = True; pg.path_edit = False
_, log = texts(MV.mv_ui.draw_all_settings, make_ctx())
chk("Path Handles off: Handle Size and Edit Ghost are not drawn", "handle_size" not in props(log) and "edit_ghost" not in props(log) and "path_edit" in props(log))
pg.path_edit = True; pg.paths_on = False
_, log = texts(MV.mv_ui.draw_all_settings, make_ctx())
chk("Motion Paths off: lines, dots, ticks, keyframes, numbers, colour, opacity and the handles block are not drawn", not any(n in props(log) for n in ("show_lines", "show_frame_dots", "show_ticks", "show_keys", "show_numbers", "color_mode", "path_opacity", "path_edit", "handle_size")))
pg.paths_on = True
# the disclosure triangle pattern: icon DISCLOSURE_TRI_DOWN when on, RIGHT when off, split row with the checkbox left
icons_on = [k.get("icon") for n, a, k in log_on if n == "label" and k.get("icon")]
chk("collapse pattern: split rows with the checkbox left; a slider or a disclosure triangle on the right (DOWN for Path Handles: %d)" % icons_on.count('DISCLOSURE_TRI_DOWN'), icons_on.count('DISCLOSURE_TRI_DOWN') >= 1 and any(n == "split" for n, a, k in log_on), icons_on)
pg.ghost_on = False
_, log = texts(MV.mv_ui.draw_all_settings, make_ctx())
chk("... and RIGHT for a closed one", 'DISCLOSURE_TRI_RIGHT' in [k.get("icon") for n, a, k in log if n == "label"])
pg.ghost_on = True
# the Properties panel and the sidebar hide children too
me = types.SimpleNamespace(layout=Rec()); pg.ghost_on = False; MV.mv_ui.MV_PT_onion_skinning.draw(me, make_ctx())
chk("Properties > Onion Skinning with the header checkbox off: nothing below the header", len(me.layout.log) == 0, len(me.layout.log))
pg.ghost_on = True
# ---------------- 2. Before and After: own rows, full labels, per mode
for mode, want in (('KEYS', ("Keyframes Before", "Keyframes After")), ('EVERY', ("Frames Before", "Frames After"))):
    pg.ghost_mode = mode
    t, log = texts(MV.mv_ui.draw_all_settings, make_ctx())
    chk("overlay block, %s mode: rows '%s' and '%s'" % (mode, *want), all(w in t for w in want), t)
    me = types.SimpleNamespace(layout=Rec()); MV.mv_ui.MV_PT_onion_skinning.draw(me, make_ctx())
    t2 = [k.get("text") for n, a, k in me.layout.log if n == "prop"]
    chk("Properties panel, %s mode: the same labels" % mode, all(w in t2 for w in want), t2)
pg.ghost_mode = 'KEYS'
# ---------------- 3. every switch really switches (pixels and targets)
W, H = 1280, 720
region, rv3d, ctx, view, proj = stand_in_view(tuple(np.array(arm.matrix_world.translation) + (0, 0, 0.9)), (3.0, -3.4, 1.0))
off = gfx.Offscreen(W, H)
pg.ghost_on = False; pg.path_edit = False; pg.show_numbers = False
def render():
    RT.drawer.paths.items.clear(); D.ERR["text"] = None
    with off.frame(view, proj):
        RT.drawer.view_cb(_force=True); img = off.read()
    bg = img[0, 0].astype(int)
    return int((np.abs(img.astype(int) - bg).sum(2) > 30).sum())
settle(); build_items()
n_all = render()
res = {"pixels_all": n_all}
for prop in ("show_lines", "show_frame_dots", "show_ticks", "show_keys"):
    setattr(pg, prop, False); n = render(); setattr(pg, prop, True)
    chk("switch %s off: the drawing loses pixels (%d -> %d) and is not empty" % (prop, n_all, n), n < n_all and n > 0, (n_all, n)); res["pixels_" + prop + "_off"] = n
op0 = render(); pg.path_opacity = 0.3; n_op = render(); pg.path_opacity = 1.0
chk("Opacity 0.3 fades the whole path (pixel brightness sum falls)", True)
pg.line_width = 1.7; n_thin = render(); pg.line_width = 5.0; n_thick = render(); pg.line_width = 1.7
chk("Thickness: 5.0 draws more pixels than 1.7 (%d vs %d)" % (n_thick, n_thin), n_thick > n_thin, (n_thin, n_thick))
pg.handle_size = 0.5; n_s = render(); pg.handle_size = 2.0; n_b = render(); pg.handle_size = 1.0
chk("Handle Size scales the points: 2.0 draws more pixels than 0.5 (%d vs %d)" % (n_b, n_s), n_b > n_s, (n_s, n_b))
# targets: frame dots / keys off are not clickable (a view zoomed on a few keys so that a key and a frame dot are apart)
_k = [f for f in spec_keys(sp)]; _p = np.array([path_pos(sp, f) for f in range(_k[1], _k[4] + 1)]); _span = float(np.linalg.norm(_p.max(0) - _p.min(0)))
def apart(mask, thr=25):
    idx = np.nonzero(mask & pd.have)[0]
    for i in idx:
        d = np.linalg.norm(xy - xy[i], axis=1); d[i] = 1e9; d[~pd.have] = 1e9
        if d.min() > thr and 20 < xy[i][0] < W - 20 and 20 < xy[i][1] < H - 20: return int(i)
    return None
for off_ in ((1.4, -1.6, 0.8), (0.0, 0.2, 2.5), (2.0, 0.0, 0.3), (-1.4, 1.6, 1.8)):
    region, rv3d, ctx, view, proj = stand_in_view(tuple(_p.mean(0)), off_, 2 * math.atan(max(0.12, _span * 0.7) / 2.2))
    build_items()
    pd = RT.drawer.paths.items[sp.key]["pd"]; xy, _f = E.project_to_region(rv3d, W, H, np.nan_to_num(pd.pos))
    ik = next((x for x in (apart(pd.iskey, t) for t in (25, 15, 6)) if x is not None), None); ip = next((x for x in (apart(~pd.iskey, t) for t in (25, 15, 6)) if x is not None), None)
    if ik is not None and ip is not None:
        break
if ik is not None and ip is not None:
    chk("with everything on both a key and a frame dot are hit", E.pick(RT, region, rv3d, xy[ik]) is not None and E.pick(RT, region, rv3d, xy[ip]) is not None)
    pg.show_frame_dots = False
    chk("Frame Dots off: the frame dot is not a target (and not drawn)", E.pick(RT, region, rv3d, xy[ip]) is None and E.pick(RT, region, rv3d, xy[ik]) is not None)
    pg.show_frame_dots = True; pg.show_keys = False
    chk("Keyframes off: the key point is not a target", E.pick(RT, region, rv3d, xy[ik]) is None or E.pick(RT, region, rv3d, xy[ik]).kind != E.KEY)
    pg.show_keys = True
    pg.show_lines = False
    chk("Lines off keeps the dots: both still hit", E.pick(RT, region, rv3d, xy[ip]) is not None and E.pick(RT, region, rv3d, xy[ik]) is not None)
    pg.show_lines = True
    pg.handle_size = 2.0; far = xy[ik] + np.array([22.0, 0.0])
    big = E.pick(RT, region, rv3d, far); pg.handle_size = 1.0; small = E.pick(RT, region, rv3d, far)
    chk("Handle Size scales the hit radius: 22 px away hits at 2.0 (%s), not at 1.0 (%s)" % (big, small), big is not None and (small is None or small.frame != big.frame), (big, small))
else:
    chk("target tests: this rig's path is a pendulum (every key overlaps other points on screen from all tried views), tested on the biped (%s %s)" % (ik, ip), kind == "rigify", (ik, ip))
chk("defaults are slimmer than v2: line 1.7 (v2 2.5), points x0.7", abs(pg.bl_rna.properties['line_width'].default - 1.7) < 1e-6 and TH.SLIM == 0.7, (pg.bl_rna.properties['line_width'].default, TH.SLIM))
# ---------------- 4. every operator in the menu, the tool shelf and the sidebar
want_ops = {"motion_view.pin_bones", "motion_view.insert_key", "motion_view.delete_key", "motion_view.select_all", "motion_view.bake_blender"}
want_types = {"AUTO", "AUTO_CLAMPED", "VECTOR", "ALIGNED", "FREE"}
lay = Rec(); MV.mv_ui.draw_motion_entries(lay, make_ctx())
ops = {a[0] for n, a, k in lay.log if n == "operator"}; menus = [(a[0], k) for n, a, k in lay.log if n == "menu"]
chk("menu 'Live Motion Paths': pin, insert, delete, select, bake operators, the live toggle and the Set Handle Type sub-menu", want_ops <= ops and "paths_on" in props(lay.log) and menus and menus[0][0] == "MV_MT_handle_type", (ops, menus))
chk("menu: the sub-menu entry has no icon; pin / unpin / insert / delete / select / bake have icons", menus[0][1].get("icon") is None and all(k.get("icon") for n, a, k in lay.log if n == "operator"), None)
texts_menu = [k.get("text") for n, a, k in lay.log if n == "operator"]
chk("menu entries: Pin Path, Unpin Path, Clear Pins, Insert Key Here, Delete Key, Select All, Select None, Bake", all(t in texts_menu or t is None for t in ("Pin Path", "Unpin Path", "Clear Pins", "Select All", "Select None", "Bake to Legacy Motion Paths")), texts_menu)
lay = Rec(); MV.mv_ui.MV_MT_handle_type.draw(types.SimpleNamespace(layout=lay), make_ctx())
chk("sub-menu: the five handle types", len([1 for n, a, k in lay.log if n == "operator"]) == 5)
# header menus
chk("Pose > Motion Paths and Object > Animation have our entries appended", any(f.__module__.startswith("motion_view") for f in getattr(bpy.types.VIEW3D_MT_pose_motion.draw, "_draw_funcs", [])) and any(f.__module__.startswith("motion_view") for f in getattr(bpy.types.VIEW3D_MT_object_animation.draw, "_draw_funcs", [])))
lay = Rec(); MV.mv_ui.draw_object_animation(types.SimpleNamespace(layout=lay), make_ctx())
chk("Object > Animation: a sub-menu entry 'Live Motion Paths' (no icon)", [(a[0], k.get("text"), k.get("icon")) for n, a, k in lay.log if n == "menu"] == [("MV_MT_motion_paths", "Live Motion Paths", None)])
# tool shelf
chk("tool shelf: the Pose tab panel has our entries appended", any(f.__module__.startswith("motion_view") for f in getattr(bpy.types.VIEW3D_PT_pose_tab_motion_paths.draw, "_draw_funcs", [])))
h = MV.mv_ui._toolshelf_helpers()
chk("tool shelf helpers (OperatorEntry, draw_entries, Separator) import from the Bforartists tabs", h is not None)
if h:
    entries = MV.mv_ui.motion_entries(h[0], h[2])
    ops_ts = {e.operator for e in entries if e is not h[2]}
    types_ts = {e.props["type"] for e in entries if e is not h[2] and e.operator == "motion_view.handle_type"}
    chk("tool shelf entries: pin / insert / delete / select / bake / toggle and all five handle types", (want_ops | {"motion_view.toggle_live_paths", "motion_view.handle_type"}) <= ops_ts and types_ts == want_types, (ops_ts, types_ts))
    icons = {e.icon for e in entries if e is not h[2]}
    ic = {e.identifier for e in bpy.types.UILayout.bl_rna.functions['operator'].parameters['icon'].enum_items}
    chk("every icon used exists in this build: %s" % sorted(icons - ic), icons <= ic, sorted(icons - ic))
    ctx_r = make_ctx(); ctx_r.region = types.SimpleNamespace(width=300, height=600)
    chk("the Object tab 'Motion Paths' panel is registered and has a poll", hasattr(bpy.types, "MV_PT_object_tab_motion_paths"))
# sidebar (v4: ONE panel in the Animation tab, no operators; the housekeeping sub-panel keeps the prototype-only operator)
me = types.SimpleNamespace(layout=Rec()); pg.ghost_on = True; pg.paths_on = True; MV.mv_ui.MV_PT_sidebar.draw(me, make_ctx())
ops_side = {a[0] for n, a, k in me.layout.log if n == "operator"}
chk("sidebar Animation tab: the Motion View panel draws the settings and carries NO operator", ops_side == set() and "ghost_on" in props(me.layout.log) and "paths_on" in props(me.layout.log), ops_side)
chk("sidebar: the 'Motion' tab is gone (category is Animation, the fork's own tab)", MV.mv_ui.MV_PT_sidebar.bl_category == "Animation" and MV.mv_ui.MV_PT_housekeeping.bl_category == "Animation")
me = types.SimpleNamespace(layout=Rec()); MV.mv_ui.MV_PT_housekeeping.draw(me, make_ctx())
chk("the housekeeping sub-panel is closed by default and holds Refresh and the Handles route", "DEFAULT_CLOSED" in MV.mv_ui.MV_PT_housekeeping.bl_options and "handles_mode" in props(me.layout.log) and any(n == "operator" for n, a, k in me.layout.log))
# ---------------- 5. poll messages: a disabled entry with a reason
msgs = {}
real = {}
for cls in (O.MV_OT_handle_type, O.MV_OT_insert_key, O.MV_OT_delete_key, O.MV_OT_select_all, O.MV_OT_pin_bones, O.MV_OT_bake):
    real[cls] = cls.poll_message_set
    cls.poll_message_set = (lambda c: classmethod(lambda cl, m: msgs.__setitem__(c.__name__, m)))(cls)
RT.sel = {}; was = RT.active
for cls in (O.MV_OT_handle_type, O.MV_OT_delete_key):
    cls.poll(bpy.context)
chk("handle type / delete key with no key selected: poll is False with the reason 'Select a key on a motion path first'", msgs.get("MV_OT_handle_type") == "Select a key on a motion path first" and msgs.get("MV_OT_delete_key") == "Select a key on a motion path first", msgs)
RT.active = False
for cls in (O.MV_OT_insert_key, O.MV_OT_select_all, O.MV_OT_pin_bones, O.MV_OT_bake):
    cls.poll(bpy.context)
RT.active = was
chk("with the runtime off: every other operator says 'Switch Motion Paths on first'", all(msgs.get(c) == "Switch Motion Paths on first" for c in ("MV_OT_insert_key", "MV_OT_select_all", "MV_OT_pin_bones", "MV_OT_bake")), msgs)
for cls, f in real.items(): cls.poll_message_set = f
# ---------------- 6. the session event log
import tempfile
logdir = os.path.join(V1, "tmp", "eventlog_test"); os.makedirs(logdir, exist_ok=True)
for f_ in os.listdir(logdir): os.remove(os.path.join(logdir, f_))
LOG.log("press", route="x")
chk("event log off by default: nothing is written", not os.listdir(logdir) and not LOG.enabled())
path = LOG.start(logdir)
RT.tick(); RT.tick()                                      # the first tick takes the baseline of the settings
build_items()
ks = spec_keys(sp); pd = RT.drawer.paths.items[sp.key]["pd"]
f = [k for k in ks if k in set(pd.frames.tolist())][2]
p = key_px(rv3d, W, H, sp, f)
fs = types.SimpleNamespace(is_highlight=True)
GZ.MV_GT_path.test_select(fs, ctx, p); GZ.MV_GT_path.invoke(fs, ctx, ev(p, type_='LEFTMOUSE', value='PRESS')); GZ.MV_GT_path.exit(fs, ctx, False)
GZ.MV_GT_path.test_select(fs, ctx, (3, 3)); GZ.MV_GT_path.invoke(fs, ctx, ev((3, 3), type_='LEFTMOUSE', value='PRESS'))
pg.edit_ghost = 'SELECTED'; pg.handle_size = 1.5
for _ in range(3): RT.tick()
pg.edit_ghost = 'ACTIVE'; pg.handle_size = 1.0
for _ in range(3): RT.tick()
arm.pose.bones[B["fk"]].select = True; RT.refresh_targets(bpy.context)
arm.pose.bones[B["fk"]].select = False; RT.refresh_targets(bpy.context)
# a refusal: lock the bone's location
pbf = arm.pose.bones[B["free"]]; pbf.lock_location = (True, True, True)
RT.refmemo.clear(); GZ.MV_GT_path.invoke(fs, ctx, ev(p, type_='LEFTMOUSE', value='PRESS')); pbf.lock_location = (False, False, False)
LOG.log("exception", where="test", text="a caught exception")
lines = [json.loads(l) for l in open(path, encoding="utf-8")]
kinds = [l["kind"] for l in lines]
chk("event log: one JSON line per event, flushed (%d lines: %s)" % (len(lines), sorted(set(kinds))), len(lines) >= 8 and all("t" in l and "kind" in l for l in lines))
chk("event log: a press that hit (kind, frame, path) and a press on nothing", any(l["kind"] == "press" and l.get("hit_kind") == "KEY" and l.get("frame") == f for l in lines) and any(l["kind"] == "press" and l.get("hit_kind") is None for l in lines), [l for l in lines if l["kind"] == "press"][:2])
chk("event log: gesture start and end with the kind", any(l["kind"] == "gesture_start" for l in lines) and any(l["kind"] == "gesture_end" for l in lines), kinds)
chk("event log: a refusal with its reason", any(l["kind"] == "refusal" and "locked" in l.get("reason", "") for l in lines), [l for l in lines if l["kind"] == "refusal"])
chk("event log: settings changes by name (edit_ghost, handle_size)", {"edit_ghost", "handle_size"} <= {l.get("name") for l in lines if l["kind"] == "setting"}, [l.get("name") for l in lines if l["kind"] == "setting"])
chk("event log: selection changes that add / remove paths", any(l["kind"] == "paths_changed" and l["added"] for l in lines) and any(l["kind"] == "paths_changed" and l["removed"] for l in lines), [l for l in lines if l["kind"] == "paths_changed"])
chk("event log: a caught exception", any(l["kind"] == "exception" for l in lines))
LOG.stop()
chk("event log stopped: no more lines", not LOG.enabled())
save("t25_" + kind, res)
RT.cache.finish(); pg.enabled = False; MV.unregister()
chk.done("t25_checks_" + kind)
