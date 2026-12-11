"""T21: hover fades (state machine on a fake clock, zero redraws when idle, hover cleared on leave), Bone Point Automatic, pick cache, UI scale. -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import gfx, gpu
from motion_view import mv_fade as FD
kind = args()[0]
chk = Check("T21 fade, automatic bone point, pick cache: " + kind)
B = BONES[kind]
sc, arm, pg, RT, a = boot(kind, [(ARM[kind], B["free"], 'HEAD')])
sp = RT.specs[0]; ob = bpy.data.objects[sp.owner]
res = {}
# ---------------- the fade state machine on a fake clock
clk = [10.0]
F = FD.Fades(clock=lambda: clk[0])
k = ('handles', 'p', 7)
chk("an unknown key has alpha 0", F.alpha(k) == 0.0 and not F.alive(k) and not F.active())
F.set_target(k, True)
clk[0] += 0.05
a_half = F.alpha(k)
chk("fade-in: halfway through 0.10 s the eased alpha is 0.5 (%.3f)" % a_half, abs(a_half - 0.5) < 1e-6, a_half)
clk[0] += 0.05
chk("fade-in done after 0.10 s: alpha 1, nothing in progress", abs(F.alpha(k) - 1.0) < 1e-9 and not F.active(), F.alpha(k))
F.set_target(k, True)
chk("setting 'on' again does not restart a finished fade", F.alpha(k) == 1.0)
F.set_target(k, False, grace=0.25)
clk[0] += 0.20
chk("grace: 0.20 s after 'off' the alpha is still 1 and the fade counts as in progress", F.alpha(k) == 1.0 and F.active() and F.alive(k))
clk[0] += 0.05 + 0.10
a_mid = F.alpha(k)
chk("fade-out: 0.10 s into the 0.20 s fade the eased alpha is 0.5 (%.3f)" % a_mid, abs(a_mid - 0.5) < 1e-6, a_mid)
clk[0] += 0.10
chk("fade-out done: alpha 0, forgotten, nothing in progress", F.alpha(k) == 0.0 and not F.active() and k not in F.s)
F.set_target(k, True); clk[0] += 0.03
v = F.alpha(k); F.set_target(k, False, grace=0.0)
clk[0] += 0.04
chk("reversing a fade-in half way continues from the current alpha (no jump): %.3f then %.3f" % (v, F.alpha(k)), F.alpha(k) < v and F.alpha(k) > 0.0)
F.set_target(k, True, instant=True)
chk("instant (a dragged element): fully on at once", F.alpha(k) == 1.0)
mono = []
F2 = FD.Fades(clock=lambda: clk[0]); F2.set_target('x', True)
for i in range(11):
    mono.append(F2.alpha('x')); clk[0] += 0.01
chk("the fade-in is monotonic and eased (slow start, no overshoot)", all(b >= a_ for a_, b in zip(mono, mono[1:])) and mono[1] < 0.05 and max(mono) <= 1.0, [round(x, 3) for x in mono])
# ---------------- on the runtime: hover starts fades, idle ticks request no redraw
RT.fades.clear(); RT.fades.clock = lambda: clk[0]
build_items()
f0 = spec_keys(sp)[3]
pd = RT.drawer.paths.items[sp.key]["pd"]; i0 = int(np.nonzero(pd.frames == f0)[0][0])
for _ in range(10): RT.tick()
clk[0] += 1.0; RT.tick(); RT.fades.active()                 # the onion skin subject's fade-in (v3.1) is over
r0, fr0 = RT.redraw_requests, RT.counters.get("fade_redraws", 0)
for _ in range(200): RT.tick()
chk("idle: 200 ticks with nothing fading made 0 redraw requests", RT.redraw_requests == r0 and RT.counters.get("fade_redraws", 0) == fr0, RT.redraw_requests - r0)
RT.set_hover(E.Hit(sp, E.KEY, i0, f0))
chk("hover on a key starts two fades at once: highlight and handles (the edit ghost waits for the dwell, v3)", {x[0] for x in RT.fades.s if x[0] != 'subj'} == {'hl', 'handles'}, list(RT.fades.s))
r1 = RT.redraw_requests; RT.tick(); clk[0] += 0.05; RT.tick()
chk("while a fade runs the tick requests redraws (%d)" % (RT.redraw_requests - r1), RT.redraw_requests - r1 >= 2)
a_ = RT.fades.alpha(('handles', sp.key, f0))
chk("hovered key's handles are partly visible mid-fade (%.2f), not popped" % a_, 0.0 < a_ < 1.0 and E.handle_alpha(RT, sp, f0) == a_, a_)
clk[0] += 0.2; RT.tick()
chk("after the fade-in the handles are fully on", abs(E.handle_alpha(RT, sp, f0) - 1.0) < 1e-9)
RT.set_hover(None)
clk[0] += 0.10
chk("mouse left: the handles are still fully visible during the grace", abs(E.handle_alpha(RT, sp, f0) - 1.0) < 1e-9)
clk[0] += 0.40
for _ in range(3): RT.tick()
chk("... and gone after grace + fade-out; the tick stopped asking for redraws", E.handle_alpha(RT, sp, f0) == 0.0 and not RT.fades.active())
r2 = RT.redraw_requests
for _ in range(100): RT.tick()
chk("back to idle: 100 ticks, 0 redraw requests", RT.redraw_requests == r2, RT.redraw_requests - r2)
# selected keys' handles do not fade with hover
RT.fades.active()
E.set_selection(RT, {sp.key: {f0}})
chk("a selected key's handles are simply there (alpha 1, no fade state)", E.handle_alpha(RT, sp, f0) == 1.0 and not [k for k in RT.fades.s if k[0] not in ('subj', 'onion')])
E.set_selection(RT, {})
# a drag keeps the dragged element fully on
RT.fades.clear()
g = G.PathGesture(RT, types.SimpleNamespace(width=1280, height=720), types.SimpleNamespace(perspective_matrix=np.eye(4)), E.Hit(sp, E.KEY, i0, f0), (0, 0))
g.start()
chk("a gesture starts with the dragged key's handles fully on (instant) and the ghost bound to the gesture", RT.fades.alpha(('handles', sp.key, f0)) == 1.0 and RT.eg.drag == sp.key)
g.cancel(); RT.fades.clear()
# ---------------- hover cleared when the mouse leaves (gizmo draw) and when the gizmo stops being polled
fs = types.SimpleNamespace(is_highlight=True)
RT.set_hover(E.Hit(sp, E.KEY, i0, f0))
GZ.MV_GT_path.draw(fs, None)
chk("gizmo draw while highlighted: hover stays", RT.hover is not None)
fs.is_highlight = False
GZ.MV_GT_path.draw(fs, None)
chk("gizmo draw once the highlight is gone (mouse left the view): hover is cleared and fades out", RT.hover is None and RT.fades.active(), RT.hover)
RT.set_hover(E.Hit(sp, E.KEY, i0, f0))
pg.path_edit = False
chk("group poll false (handles off): False and the stale hover is cleared", GZ.MV_GGT_path.poll(types.SimpleNamespace(space_data=None)) is False and RT.hover is None)
pg.path_edit = True
RT.fades.clear(); RT.fades.clock = time.perf_counter
# ---------------- Bone Point Automatic
chk("the default of Bone Point is Automatic", pg.bl_rna.properties['path_bone_point'].default == 'AUTO' and [i.identifier for i in pg.bl_rna.properties['path_bone_point'].enum_items][0] == 'AUTO')
pg.path_bone_point = 'AUTO'
auto = {}
for b in arm.data.bones:
    if b.name in a.bidx and not b.name.startswith(("MCH", "ORG", "DEF", "WGT")):
        auto[b.name] = P.auto_bone_point(RT.cache, arm.name, b.name)
conn = [n for n in auto if arm.data.bones[n].use_connect]
locb = {C.bone_of_path(fc.data_path) for fc in C.iter_fcurves(arm) if fc.data_path.endswith(".location")}
chk("Automatic: every bone with location keys that is not connected gets HEAD (%s)" % sorted(n for n in locb if n in auto)[:4], all(auto[n] == 'HEAD' for n in locb if n in auto and not arm.data.bones[n].use_connect) and len(locb) > 0)
chk("Automatic: every connected bone and every bone without location keys gets TIP", all(auto[n] == 'TIP' for n in auto if n in conn or n not in locb), {n: auto[n] for n in list(auto)[:6]})
res["auto_counts"] = dict(head=sum(1 for v in auto.values() if v == 'HEAD'), tip=sum(1 for v in auto.values() if v == 'TIP'))
RT.pins = []
for pb in arm.pose.bones: pb.select = False
sel_names = [B["free"], B["fk"]]
for n in sel_names: arm.pose.bones[n].select = True
RT.targets_flag = True; settle()
got = {s.bone: s.point for s in RT.specs if s.kind == 'BONE'}
chk("Automatic on a selection of %s: one path per bone, %s" % (sel_names, got), got.get(B["free"]) == 'HEAD' and got.get(B["fk"]) == auto[B["fk"]] and len([s for s in RT.specs if s.kind == 'BONE']) == 2, got)
pg.path_bone_point = 'BOTH'
RT.targets_flag = True; settle()
chk("Both still gives head and tip for each bone", len([s for s in RT.specs if s.kind == 'BONE']) == 4)
pg.path_bone_point = 'AUTO'
# ---------------- pick cache
for pb in arm.pose.bones: pb.select = False
pins = [(arm.name, bn, None) for bn in (list(arm.data.bones.keys()) if kind == "rigify" else [x.name for x in arm.data.bones])]
RT.pins = [p for p in pins if not p[1].startswith(("MCH", "ORG", "WGT"))]
RT.targets_flag = True; settle(); build_items()
W, H = 1280, 720
region = types.SimpleNamespace(width=W, height=H)
tgt = tuple(np.array(arm.matrix_world.translation) + (0, 0, 0.9)); eye = tuple(np.array(tgt) + (3.0, -3.4, 1.0))
view = gfx.look_at(eye, tgt); proj = gfx.persp(0.7, W / H)
rv3d = types.SimpleNamespace(perspective_matrix=proj @ view)
def full_pick_reference(rt, region, rv3d, m, cur):
    """the v2 per-path loop, kept here as the reference: same result as the one-pass pick (bone-yield rule off by moving the test point away from bones)"""
    best = None; bs = 1e18; s_ = TH.hit_scale(); sc_ = TH.scale()
    key_r = max(E.KEY_RADIUS * s_, TH.key_dot(False)[1] * sc_ * 0.5 + 3.0 * sc_)
    for sp_ in rt.specs:
        if not E.path_editable(rt, sp_): continue
        it = rt.drawer.paths.items.get(sp_.key)
        if it is None: continue
        pd_ = it["pd"]; xy, fr = E.project_to_region(rv3d, W, H, np.nan_to_num(pd_.pos)); d = np.linalg.norm(xy - np.array(m)[None], axis=1); d[~(pd_.have & fr)] = 1e18
        rad = np.where(pd_.iskey, key_r, E.FRAME_RADIUS * s_); ok = np.nonzero(d < rad)[0]
        if len(ok):
            sco = d[ok] - np.where(pd_.iskey[ok], E.KEY_BONUS * s_, 0.0) + 0.05 * np.abs(pd_.frames[ok] - cur); j = int(np.argmin(sco))
            if sco[j] < bs: bs = float(sco[j]); best = (sp_.key, int(pd_.frames[int(ok[j])]), bool(pd_.iskey[int(ok[j])]))
    return best
RT.hover = None; RT.fades.clear()
cur = sc.frame_current
RT.cache.finish()
# keys only (a frame dot near a bone may yield, which the reference does not model): compare on key points
pts = []
for sp_ in RT.specs:
    it = RT.drawer.paths.items.get(sp_.key)
    if it is None: continue
    pd_ = it["pd"]; xy, fr = E.project_to_region(rv3d, W, H, np.nan_to_num(pd_.pos))
    for i in np.nonzero(pd_.iskey & pd_.have & fr)[0][:2]:
        if 0 < xy[i][0] < W and 0 < xy[i][1] < H: pts.append(xy[i] + 0.7)
agree = 0
for p_ in pts:
    h = E.pick(RT, region, rv3d, p_); ref = full_pick_reference(RT, region, rv3d, p_, cur)
    agree += int(h is not None and ref is not None and (h.spec.key, h.frame, h.kind == E.KEY) == ref)
chk("one-pass pick == the per-path loop on %d key points of %d paths" % (len(pts), len(RT.specs)), agree == len(pts) and len(pts) >= 2, (agree, len(pts)))
b0 = RT.pick_stats["builds"]; h0 = RT.pick_stats["hits"]
for i in range(50): E.pick(RT, region, rv3d, (200 + i, 300))
chk("pick cache: 50 mouse moves without a view or data change project nothing (builds %d, hits %d)" % (RT.pick_stats["builds"] - b0, RT.pick_stats["hits"] - h0), RT.pick_stats["builds"] == b0 and RT.pick_stats["hits"] - h0 == 50)
view2 = gfx.look_at(tuple(np.array(eye) + (0.5, 0, 0)), tgt); rv3d2 = types.SimpleNamespace(perspective_matrix=proj @ view2)
E.pick(RT, region, rv3d2, (300, 300))
chk("pick cache: a view change rebuilds it once", RT.pick_stats["builds"] == b0 + 1)
p_ = pts[0]
ref2 = None
xy2, _ = E.project_to_region(rv3d2, W, H, np.nan_to_num(RT.drawer.paths.items[RT.specs[0].key]["pd"].pos))
E.pick(RT, region, rv3d2, (301, 300)); chk("... and the next move uses it again", RT.pick_stats["builds"] == b0 + 1)
w2 = types.SimpleNamespace(width=W + 10, height=H)
E.pick(RT, w2, rv3d2, (300, 300)); chk("pick cache: a region resize rebuilds it", RT.pick_stats["builds"] == b0 + 2)
# data change: the path of the first spec is rebuilt (new PathData) -> the cache follows
sp0 = RT.specs[0]; old = RT.drawer.paths.items[sp0.key]["pd"]
RT.drawer.paths.items[sp0.key] = dict(pd=P.build_path(RT.cache, sp0, *P.path_range(RT.cfg, sc, bpy.data.objects[sp0.owner], sp0.kind == 'BONE'), RT.cfg, sc))
n0 = RT.pick_stats["builds"]; E.pick(RT, w2, rv3d2, (300, 300))
chk("pick cache: a rebuilt path (data change) rebuilds the cache", RT.pick_stats["builds"] == n0 + 1)
# timing: before (the per-path loop) and after (cache hit) on the same paths
t0 = time.perf_counter()
for i in range(100): full_pick_reference(RT, w2, rv3d2, (300 + i % 50, 300), cur)
t_loop = (time.perf_counter() - t0) / 100 * 1e3
t0 = time.perf_counter()
for i in range(100): E.pick(RT, w2, rv3d2, (300 + i % 50, 300))
t_hit = (time.perf_counter() - t0) / 100 * 1e3
RT.pickcache = None
t0 = time.perf_counter()
for i in range(10): RT.pickcache = None; E.pick(RT, w2, rv3d2, (300, 300))
t_build = (time.perf_counter() - t0) / 10 * 1e3
res["pick_ms"] = dict(paths=len(RT.specs), per_path_loop=t_loop, cached_move=t_hit, rebuild=t_build)
chk("pick with %d paths: per-path loop %.2f ms, cached mouse move %.2f ms, rebuild after a view change %.2f ms" % (len(RT.specs), t_loop, t_hit, t_build), t_hit < t_loop or t_loop < 0.5, res["pick_ms"])
# ---------------- UI scale: tick length and text size
off = gfx.Offscreen(320, 180)
view = gfx.look_at((2, -2, 1.5), (0, 0, 1)); proj = gfx.persp(0.7, 320 / 180)
RT.drawer.paths.items.clear()
tl = {}
real = TH.scale
with off.frame(view, proj):
    RT.drawer.paths.items[RT.specs[0].key] = dict(pd=P.build_path(RT.cache, RT.specs[0], *P.path_range(RT.cfg, sc, bpy.data.objects[RT.specs[0].owner], RT.specs[0].kind == 'BONE'), RT.cfg, sc))
    for s_ in (1.0, 2.0):
        TH.scale = (lambda v: (lambda: v))(s_)
        tl[s_] = RT.drawer._tick_len(RT.specs, (0, 0, 320, 180))
TH.scale = real
chk("tick length follows the UI scale (scale 2 = twice scale 1: %.4f vs %.4f)" % (tl[2.0], tl[1.0]), abs(tl[2.0] / tl[1.0] - 2.0) < 1e-6, tl)
save("t21_" + kind, res)
RT.cache.finish(); pg.enabled = False; MV.unregister()
chk.done("t21_checks_" + kind)
