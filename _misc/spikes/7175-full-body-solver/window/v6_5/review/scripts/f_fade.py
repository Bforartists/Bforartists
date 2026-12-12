"""RV65 (findings 5, 7, 9): fade timer behaviour with a simulated clock, CPU only. -- <out>   env PUPPET_CODE
 S1 slow frames: the 16 ms timer tick, then a redraw that takes D seconds (both draw handlers advance the fades). How many ticks until both fades settle?
 S2 a file load while the fade timer runs (BLI_timer_on_file_load drops non-persistent timers): can a fade timer start again?
 S3 mode switch / tool left while a fade runs: does the timer stop by itself? what is left?
 S4 master off / opacity 0 while a fade runs; sidebar and status hint (hover operator)"""
import sys, os, json, types
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_5/tests/p65"))
import bpy, rv65 as rv
OUT = sys.argv[sys.argv.index("--") + 1]
G = rv.init("steps", OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]; P = bpy.context.window_manager.puppet_w5
rv.autokey(False); rv.enter(); PW.tool_sync(); PW.tool_sync()
class Clock:
    t = 1000.0
    def perf_counter(self): return self.t
    def __getattr__(self, k): import time; return getattr(time, k)
clk = Clock(); PW.time = clk
NM = lambda s: "mixamorig:" + s; RES = {}
def reset():
    for F in (C.jfade, C.fade): F.alpha = {}; F.t_last = None; F.target = None
    if bpy.app.timers.is_registered(PW._fade_tick): bpy.app.timers.unregister(PW._fade_tick)
    C.fade_timer = False
P.fade_in_ms = 150; P.fade_out_ms = 220; P.highlight_sections = True
# S1
s1 = {}
for D in (0.016, 0.05, 0.08, 0.09, 0.12, 0.2, 0.5):
    reset(); C.hover = None; clk.t += 10; PW._fades_now(C, P, clk.t)
    C.hover = NM("LeftForeArm"); n = 0; r = 0.016
    while r is not None and n < 2000:
        clk.t += 0.016; r = PW._fade_tick(); n += 1
        clk.t += D; PW._fades_now(C, P, clk.t); clk.t += 0.0005; PW._fades_now(C, P, clk.t)   # the redraw: POST_VIEW then POST_PIXEL
    s1["frame_%.3f_s" % D] = dict(ticks_to_settle=n if r is None else "never (stopped the test at 2000 ticks)", seconds=round(n * (0.016 + D), 2), alpha_joint=round(C.jfade.alpha.get(S.idx[NM("LeftForeArm")], 0.0), 3))
RES["S1_fade_in_with_slow_frames"] = s1; print("F65 S1", s1, flush=True)
# S2 file load while the timer runs
reset(); C.hover = None; PW._fades_now(C, P, clk.t); C.hover = NM("LeftForeArm"); PW._fade_timer_start_later()
before = dict(registered=bpy.app.timers.is_registered(PW._fade_tick), flag=C.fade_timer)
fp = bpy.data.filepath; bpy.ops.wm.save_mainfile(); bpy.ops.wm.open_mainfile(filepath=fp)
P = bpy.context.window_manager.puppet_w5
after = dict(registered=bpy.app.timers.is_registered(PW._fade_tick), flag=C.fade_timer, ready=C.ready)
C.hover = NM("RightForeArm"); PW._fade_timer_start_later(); after_start_later = bpy.app.timers.is_registered(PW._fade_tick)
if after_start_later: bpy.app.timers.unregister(PW._fade_tick)
C.jfade.alpha = {0: 0.5}; C.jfade.target = 0; PW._fade_timer_start(); after_start_from_draw = bpy.app.timers.is_registered(PW._fade_tick)
RES["S2_file_load"] = dict(before=before, after_load=after, timer_after_hover_change=after_start_later, timer_after_draw_start=after_start_from_draw); print("F65 S2", RES["S2_file_load"], flush=True)
reset(); rv.G["C"] = C
# S3 mode switch while a fade runs: the timer keeps ticking until settled, then stops; the hover joint stays set
C.hover = None; clk.t += 10; PW._fades_now(C, P, clk.t); C.hover = NM("LeftForeArm"); C.fade_timer = True
bpy.ops.object.mode_set(mode='OBJECT'); n = 0; r = 0.016
while r is not None and n < 500: clk.t += 0.016; r = PW._fade_tick(); n += 1
RES["S3_mode_switch"] = dict(ticks_until_timer_stops=n, hover_left_set=C.hover, joint_alpha_left=round(C.jfade.alpha.get(S.idx[NM("LeftForeArm")], 0.0), 3))
arm = rv.G["arm"]; bpy.context.view_layer.objects.active = bpy.data.objects[rv.G["arm_name"]]; bpy.ops.object.mode_set(mode='POSE'); print("F65 S3", RES["S3_mode_switch"], flush=True)
# S4 master off during a fade, and the hover operator's requests
reset(); C.hover = None; clk.t += 10; PW._fades_now(C, P, clk.t); C.hover = NM("LeftForeArm"); C.fade_timer = True; clk.t += 0.016; PW._fade_tick()
P.show_overlay = False; clk.t += 0.016; r = PW._fade_tick(); RES["S4_master_off_tick"] = dict(returned=r, flag=C.fade_timer); P.show_overlay = True
# the hover operator body with a fake context: what is tagged, what the status bar says
class Reg:
    def __init__(s, t): s.type = t; s.n = 0
    def tag_redraw(s): s.n += 1
class Area:
    def __init__(s): s.type = 'VIEW_3D'; s.regions = [Reg('WINDOW'), Reg('UI'), Reg('HEADER')]; s.n = 0
    def tag_redraw(s): s.n += 1
class WS:
    def __init__(s): s.txt = None
    def status_text_set(s, t): s.txt = t
out4 = {}
for show in (True, False):
    P.show_overlay = show; C.status_set = False; C.hover = None; C.hover_sec = None
    area = Area(); ws = WS(); real = bpy.context
    ctx = types.SimpleNamespace(window_manager=real.window_manager, preferences=real.preferences, area=area, workspace=ws, region=None, region_data=None, scene=real.scene, mode=real.mode, object=real.object)
    C.pick = (lambda *a, **k: S.idx[NM("LeftForeArm")]); ev = types.SimpleNamespace(mouse_region_x=10, mouse_region_y=10)
    PW.PUPPET_OT_hover.invoke(types.SimpleNamespace(), ctx, ev)
    out4["gizmos_shown" if show else "gizmos_hidden"] = dict(area_tag_redraw=area.n, ui_region_tag_redraw=area.regions[1].n, window_region_tag=area.regions[0].n, status=ws.txt[-60:] if ws.txt else None, timer=bpy.app.timers.is_registered(PW._fade_tick), active=C.active)
    reset()
P.show_overlay = True; RES["S4_hover_operator"] = out4; print("F65 S4", out4, flush=True)
json.dump(RES, open(os.path.join(OUT, "f_fade.json"), "w"), indent=1, default=str); print("F65 DONE", flush=True)
