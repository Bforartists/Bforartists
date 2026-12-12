"""V65 tests: opacity (pixels), master checkbox (pixels + redraw requests), live theme colours (pixels), fade redraw counts, settings moved, unregister. -- <out>"""
import sys, os, json, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, gpu, rv65 as rv, draw65
from mathutils import Matrix
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]
G = rv.init("steps", OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]; res = {}; ok = {}
def chk(name, cond, val=None): ok[name] = bool(cond); res[name] = val if val is not None else bool(cond); print("T65", name, "PASS" if cond else "FAIL", val if val is not None else "", flush=True)
gpu.init(); W, H = 1000, 700; off = gpu.types.GPUOffScreen(W, H)
def ortho(w, h): return Matrix(((2 / w, 0, 0, -1), (0, 2 / h, 0, -1), (0, 0, -1, 0), (0, 0, 0, 1)))
BG = (0.4, 0.4, 0.4, 1.0)
def render(fn):
    with off.bind():
        fb = gpu.state.active_framebuffer_get(); fb.clear(color=BG); gpu.matrix.load_matrix(Matrix.Identity(4)); gpu.matrix.load_projection_matrix(ortho(W, H)); gpu.state.blend_set('ALPHA'); fn(); buf = fb.read_color(0, 0, W, H, 4, 0, 'UBYTE')
    return np.array(buf.to_list(), dtype=np.uint8).reshape(H, W, 4)[:, :, :3].astype(int)
rv.autokey(False); rv.enter(); PW.tool_sync(); PW.tool_sync()
NM = lambda s: "mixamorig:" + s
for jn, what in (("LeftFoot", "PIN_LOC"), ("RightHand", "PIN_ROT"), ("LeftArm", "LOCK_JOINT"), ("Hips", "PIN_LOC")): C.toggle(NM(jn), what)
C.contacts.cache_list = lambda: [dict(jn=NM("RightHand"), kind="rot", a=1, b=100, e=100)]
area, clock, ctx, VU = draw65.install_real(PW, G, W, H, 1.0); P = bpy.context.window_manager.puppet_w5
def draw(hover=None, steps=30):
    C.hover = NM(hover) if hover else None; C.hover_sec = None; C.jfade.alpha = {}; C.jfade.t_last = None; C.fade.alpha = {}; C.fade.t_last = None
    def f():
        fb = gpu.state.active_framebuffer_get(); clock.t += 5.0; PW._draw_overlay()
        for _ in range(steps): clock.t += 0.016; fb.clear(color=BG); PW._draw_overlay()
    return render(f)
bg = np.full((H, W, 3), 102)
# 1 opacity: every pixel's deviation from the background scales with the opacity
P.gizmo_opacity = 1.0; i1 = draw("LeftForeArm"); P.gizmo_opacity = 0.5; i5 = draw("LeftForeArm"); P.gizmo_opacity = 0.2; i2 = draw("LeftForeArm"); P.gizmo_opacity = 0.0; i0 = draw("LeftForeArm"); P.gizmo_opacity = 1.0
d1 = i1 - bg; touched = np.abs(d1).sum(axis=2) > 0; n = int(touched.sum())
for op, im in ((0.5, i5), (0.2, i2)):
    d = im - bg; lin = np.abs(d - op * d1).max(axis=2); frac_ok = float((lin[touched] <= 14).mean()); ex_ = (np.abs(d).sum(axis=2) > 0) & ~touched; mx_ = int(np.abs(d)[ex_].max() if ex_.any() else 0); res['opacity_%.1f_outside_max_level' % op] = mx_; extra = int(mx_ > 5)   # edge pixels that round to 0 at opacity 1 may show up to 4 levels (1 px AA rounding)
    chk("opacity_%.1f_linear_within_14_levels_fraction" % op, frac_ok >= 0.97, round(frac_ok, 4)); chk("opacity_%.1f_no_pixel_outside_the_opacity_1_marks_beyond_5_levels" % op, extra == 0, int(ex_.sum()))
chk("opacity_0_image_equals_background", int(np.abs(i0 - bg).sum()) == 0, int(np.abs(i0 - bg).sum())); res["touched_pixels_at_1"] = n
# 2 master checkbox
P.show_overlay = False; im = draw("LeftForeArm"); chk("master_off_image_equals_background", int(np.abs(im - bg).sum()) == 0)
area.n_tag = 0; C.fade_timer = False
if bpy.app.timers.is_registered(PW._fade_tick): bpy.app.timers.unregister(PW._fade_tick)
G["PW"]._fade_timer_start()
chk("master_off_no_timer_from_draw", not bpy.app.timers.is_registered(PW._fade_tick))
# hover operator path with master off: no redraw request, no timer (the operator body is reproduced by the same gates)
C.jfade.update(0, clock.t); C.fade_timer = True; r = PW._fade_tick(); chk("master_off_tick_stops_and_returns_None", r is None and C.fade_timer is False); chk("master_off_zero_tag_redraw", area.n_tag == 0, area.n_tag)
import inspect; src = inspect.getsource(PW.PUPPET_OT_hover.invoke); chk("hover_op_requests_gated_by_gizmos_visible", src.count("gizmos_visible(Pw)") == 2)
P.show_overlay = True
# 3 theme colours live
def hover_px(): im = draw("LeftForeArm"); x, y = VU.location_3d_to_region_2d(None, None, C.joint_positions()[S.idx[NM("LeftForeArm")]]); return im[int(y), int(x)].tolist(), im[int(y) + 3, int(x) + 8 * 2].tolist()
th = bpy.context.preferences.themes[0].view_3d; sel0 = tuple(th.object_selected[:3]); act0 = tuple(th.object_active[:3])
a_px = hover_px(); th.object_selected = (0.1, 0.9, 0.2); b_px = hover_px(); th.object_selected = sel0
chk("theme_selected_default_is_read", abs(a_px[0][0] - 255 * sel0[0]) < 12 and abs(a_px[0][1] - 255 * sel0[1]) < 12, a_px[0]); chk("theme_selected_changed_pixels_follow", abs(b_px[0][1] - 255 * 0.9) < 12 and b_px[0][0] < 60, b_px[0]); chk("theme_function_returns_live_pair", PW.theme_hover_drag(ctx)[0] == tuple(float(c) for c in th.object_selected[:3]))
# drag colour (active)
th.object_active = (0.2, 0.3, 1.0); chk("theme_active_pair_follows", PW.theme_hover_drag(ctx)[1] == tuple(float(c) for c in th.object_active[:3])); th.object_active = act0
j = S.idx[NM("Head")]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); d.move(p0 + np.array([0.18, 0.0, 0.06])); th.object_active = (0.0, 1.0, 0.0)
imd = draw(); C.end_drag(); th.object_active = act0; gmask = (imd[:, :, 1] > 200) & (imd[:, :, 0] < 60) & (imd[:, :, 2] < 60); chk("drag_line_uses_theme_active_pixels", int(gmask.sum()) > 40, int(gmask.sum()))
# 4 fade redraw counts (simulated clock; the timer function itself)
P.fade_in_ms = 150; P.fade_out_ms = 220; area.n_tag = 0
def run_fade(target, max_ticks=100):
    C.hover = target; C.fade_timer = True; n = 0; r = 0.016
    while r is not None and n < max_ticks: clock.t += 0.016; r = PW._fade_tick(); n += 1
    return n
C.jfade.alpha = {}; C.jfade.t_last = None; C.fade.alpha = {}; C.fade.t_last = None; clock.t += 10
n_in = run_fade(NM("LeftForeArm")); n_out = run_fade(None)
chk("fade_in_ticks_about_150ms_over_16ms", 8 <= n_in <= 12, n_in); chk("fade_out_ticks_about_220ms_over_16ms", 12 <= n_out <= 17, n_out); chk("fade_stops_returns_None_and_alpha_empty", not C.jfade.alpha and not C.fade.alpha and not C.fade_timer)
nt = run_fade(None); chk("idle_tick_returns_None_at_once", nt == 1, nt)
if bpy.app.timers.is_registered(PW._fade_tick): bpy.app.timers.unregister(PW._fade_tick)
C.fade_timer = False; area.n_tag = 0
for _ in range(50): clock.t += 0.016; PW._draw_overlay()
chk("idle_50_draws_zero_redraw_requests_from_draw", area.n_tag == 0, area.n_tag); chk("idle_draws_register_no_timer", not bpy.app.timers.is_registered(PW._fade_tick))
C.hover = NM("LeftForeArm"); clock.t += 5; PW._draw_overlay(); chk("hover_draw_after_idle_starts_at_alpha_0", C.jfade.alpha.get(S.idx[NM("LeftForeArm")], -1) < 0.05, C.jfade.alpha); chk("hover_draw_starts_timer", bpy.app.timers.is_registered(PW._fade_tick))
if bpy.app.timers.is_registered(PW._fade_tick): bpy.app.timers.unregister(PW._fade_tick)
C.fade_timer = False; C.hover = None
# one pair of settings shared: changing fade_in changes the joint fade length
P.fade_in_ms = 450; C.jfade.alpha = {}; C.jfade.t_last = None; clock.t += 10; n450 = run_fade(NM("LeftForeArm")); chk("one_pair_of_settings_drives_the_joint_fade", 26 <= n450 <= 32, n450); P.fade_in_ms = 150; C.hover = None; C.jfade.alpha = {}; C.fade.alpha = {}
res["ticks"] = dict(fade_in=n_in, fade_out=n_out, idle=nt, in450=n450)
# 5 settings moved without losing values
P.highlight_sections = False; P.tint_strength = 0.3; P.fade_in_ms = 77; P.fade_out_ms = 99; P.show_skeleton = False; P.gizmo_opacity = 0.7; P.show_contact_labels = False
chk("moved_settings_keep_their_values", (P.highlight_sections, round(P.tint_strength, 3), P.fade_in_ms, P.fade_out_ms, P.show_skeleton, round(P.gizmo_opacity, 3), P.show_contact_labels) == (False, 0.3, 77, 99, False, 0.7, False))
del C.contacts.cache_list   # the real contacts for the panel draw
class Rec:
    def __init__(self, log, tag="L"): self.log = log; self.tag = tag; self.use_property_split = False; self.active = True; self.enabled = True
    def column(self, **k): return Rec(self.log, "col")
    def row(self, **k): return Rec(self.log, "row")
    def box(self): return Rec(self.log, "box")
    def split(self, **k): return Rec(self.log, "split")
    def separator(self, **k): self.log.append(("sep",))
    def label(self, text="", **k): self.log.append(("label", text))
    def prop(self, d, nm, **k): self.log.append(("prop", nm, k.get("text"), k.get("slider", False)))
    def operator(self, *a, **k): self.log.append(("op", a[0])); return types.SimpleNamespace()
    def progress(self, **k): pass
    def indented_column(self, **k): return Rec(self.log), Rec(self.log)
def draw_panel(cls, ctx_):
    lg = []
    class Me: pass
    me = Me(); me.layout = Rec(lg); me._contacts_box = lambda *a: PW.VIEW3D_PT_puppet_w5._contacts_box(me, *a); me._hold_box = lambda *a: None; cls.draw(me, ctx_); return lg
cx = types.SimpleNamespace(mode='POSE', window_manager=bpy.context.window_manager, space_data=types.SimpleNamespace(overlay=types.SimpleNamespace(show_overlays=True)), scene=bpy.context.scene)
P.show_overlay = True; lg_on = draw_panel(PW.VIEW3D_PT_puppet_overlay, cx); props_on = [e[1] for e in lg_on if e[0] == "prop"]
chk("overlay_panel_children_when_master_on", props_on == ["show_overlay", "gizmo_opacity", "show_skeleton", "highlight_sections", "tint_strength", "fade_in_ms", "fade_out_ms", "show_contact_labels"], props_on)
P.show_overlay = False; props_off = [e[1] for e in draw_panel(PW.VIEW3D_PT_puppet_overlay, cx) if e[0] == "prop"]; chk("overlay_panel_children_collapse_when_master_off", props_off == ["show_overlay"], props_off); P.show_overlay = True
sb = [e for e in draw_panel(PW.VIEW3D_PT_puppet_w5, cx)]; sbp = [e[1] for e in sb if e[0] == "prop"]
for nm in ("highlight_sections", "tint_strength", "fade_in_ms", "fade_out_ms", "show_overlay", "show_skeleton", "gizmo_opacity", "show_contact_labels"): chk("sidebar_no_longer_draws_" + nm, nm not in sbp)
for nm in ("surface_drag", "rotate_section", "vertex_budget", "right_click", "hold_tol_mm", "hide_bones", "carry_mode"): chk("sidebar_keeps_" + nm, nm in sbp)
chk("sidebar_pointer_line", ("label", "Display settings: Overlays > Puppet") in sb)
chk("overlay_panel_registered_with_parent", PW.VIEW3D_PT_puppet_overlay.bl_parent_id == "VIEW3D_PT_overlay_bones" and hasattr(bpy.types, "VIEW3D_PT_puppet_overlay")); chk("overlay_panel_title_plain_no_icon", PW.VIEW3D_PT_puppet_overlay.bl_label == "Puppet" and not hasattr(PW.VIEW3D_PT_puppet_overlay, "bl_icon"))
chk("overlay_panel_poll_pose_only", PW.VIEW3D_PT_puppet_overlay.poll(cx) and not PW.VIEW3D_PT_puppet_overlay.poll(types.SimpleNamespace(mode='OBJECT')))
# 6 unregister
PW.register  # keep
C.fade_timer = False; C.hover = NM("LeftForeArm"); PW._fade_timer_start_later(); PW.unregister()
chk("unregister_no_overlay_panel", not hasattr(bpy.types, "VIEW3D_PT_puppet_overlay") and not hasattr(bpy.types, "VIEW3D_PT_puppet_w5")); chk("unregister_no_fade_timer", not bpy.app.timers.is_registered(PW._fade_tick)); chk("unregister_no_watch_timer", not bpy.app.timers.is_registered(PW._watch))
chk("unregister_no_draw_handles", len(PW._handle) == 0); chk("unregister_no_wm_property", not hasattr(bpy.types.WindowManager, "puppet_w5")); chk("unregister_jfade_cleared", not C.jfade.alpha and not C.fade.alpha)
chk("unregister_no_app_handlers", all(f not in lst for f, lst in PW._HANDLERS))
res["all_pass"] = all(ok.values()); res["failed"] = [k for k, v in ok.items() if not v]
json.dump(res, open(os.path.join(OUT, "t65.json"), "w"), indent=1); print("T65 ALL", res["all_pass"], res["failed"])
