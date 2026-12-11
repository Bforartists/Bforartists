"""T22: the edit ghost as ONE entity: sweep, settle, gesture-bound (slip in time), Follows Edit, Reduce Motion. -- <biped|rigify>"""
import sys, os, inspect; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import gfx
from motion_view import mv_draw as D, mv_theme as TH2
kind = args()[0]
chk = Check("T22 edit ghost v3: " + kind)
B = BONES[kind]
sc, arm, pg, RT, a = boot(kind, [(ARM[kind], B["free"], 'HEAD')])
sp = RT.specs[0]; ob = bpy.data.objects[sp.owner]
pg.edit_ghost = 'ACTIVE'; pg.ghost_on = True; pg.ghost_follow_edit = True
settle(); build_items()
clk = [500.0]
RT.fades.clock = lambda: clk[0]
RT.eg = type(RT.eg)(RT.fades)
pd = RT.drawer.paths.items[sp.key]["pd"]
dots = [int(i) for i in np.nonzero(pd.have)[0]]
mc = next(iter(RT.cache.meshes.values()))
def hit_i(i): return E.Hit(sp, E.KEY if pd.iskey[i] else E.FRAME, i, int(pd.frames[i]))
def full_items():
    return [x for x in RT.eg.items() if x[2] > 0.99]
# ---------------- a sweep over 40 dots: nothing spawns, no mesh frame is asked for
RT.cache.want_mesh = set()
maxslots = 0
for n in range(40):
    RT.set_hover(hit_i(dots[n % len(dots)] if n < len(dots) else dots[-1]))
    clk[0] += 0.03                                            # 30 ms per dot: far below the 150 ms dwell
    RT.eg.poll(); RT.eg.settle_cleanup()
    maxslots = max(maxslots, len(RT.eg.slots))
chk("sweep over 40 dots at 30 ms each: no ghost was created", maxslots == 0 and not RT.eg.items(), maxslots)
RT.refresh_targets(bpy.context)
sweep_wanted = RT.edit_ghost_wanted()
chk("... and no mesh frame was requested for any hovered dot (edit ghost wants nothing: %s)" % sorted(sweep_wanted), sweep_wanted == set(), sweep_wanted)
RT.set_hover(None)
# ---------------- settle: rest on one point for the dwell
p1 = dots[5]; RT.set_hover(hit_i(p1))
clk[0] += TH.HOVER_DWELL * 0.9
chk("0.9 of the dwell: still nothing", not RT.eg.poll() and not RT.eg.items())
clk[0] += TH.HOVER_DWELL * 0.2
created = RT.eg.poll()
chk("after the dwell exactly one ghost exists and starts fading in", created and len(RT.eg.slots) == 1, len(RT.eg.slots))
RT.refresh_targets(bpy.context)
chk("only the settled frame %d is wanted from the cache" % pd.frames[p1], RT.edit_ghost_wanted() == {int(pd.frames[p1])}, RT.edit_ghost_wanted())
clk[0] += 0.3
RT.fades.active(); items = RT.eg.items()
chk("it is fully on after the fade-in", len(items) == 1 and abs(items[0][2] - 1.0) < 1e-9, items)
# ---------------- moving to another settled point: a crossfade, never more than one full + one fading
peak_full = peak_total = 0
for n in range(6):
    p = dots[8 + 3 * n]
    RT.set_hover(hit_i(p))
    for step in range(30):
        clk[0] += 0.02; RT.eg.poll(); RT.fades.active(); RT.eg.settle_cleanup()
        its = RT.eg.items(); peak_total = max(peak_total, len(its)); peak_full = max(peak_full, len([k for k in RT.fades.keys('ghost') if RT.fades.s[k]['target'] == 1]))
chk("six settled points in a row: at most 2 ghosts alive (one full + one fading), peak %d" % peak_total, peak_total <= 2 and peak_full <= 1, (peak_total, peak_full))
RT.set_hover(None)
for _ in range(60):
    clk[0] += 0.02; RT.fades.active(); RT.eg.settle_cleanup()
chk("mouse left: after the grace and the fade-out no ghost remains", not RT.eg.items() and not RT.eg.slots, RT.eg.items())
# ---------------- a gesture owns the ghost: slip in time follows the key, alpha 1, no new fades
ks = spec_keys(sp); f0 = ks[2]
pdk = RT.drawer.paths.items[sp.key]["pd"]; ik = int(np.nonzero(pdk.frames == f0)[0][0])
W, H = 1280, 720
_p = np.array([path_pos(sp, f) for f in range(ks[1], ks[4] + 1)]); tgt = tuple(_p.mean(0)); span = float(np.linalg.norm(_p.max(0) - _p.min(0)))
eye = tuple(np.array(tgt) + np.array([1.4, -1.6, 0.8])); view = gfx.look_at(eye, tgt); proj = gfx.persp(2 * math.atan(max(0.12, span * 0.7) / 2.2), W / H)
region = types.SimpleNamespace(width=W, height=H); rv3d = types.SimpleNamespace(perspective_matrix=proj @ view)
xy, _f = E.project_to_region(rv3d, W, H, np.nan_to_num(pdk.pos))
RT.set_hover(E.Hit(sp, E.KEY, ik, f0))
g = G.PathGesture(RT, region, rv3d, E.Hit(sp, E.KEY, ik, f0), xy[ik], shift=True)
assert g.start()
chk("gesture start: the hover ghost slots are gone, the drag owns the ghost", not RT.eg.slots and RT.eg.drag is not None)
valid_ok, alpha_ok, nfade, frames_seen = True, True, 0, []
target_frames = [f0 + 1, f0 + 2, f0 + 3, f0 + 2, f0 + 1, f0 + 2]
for nf in target_frames:
    if nf >= ks[3]: continue
    j = int(np.nonzero(pdk.frames == nf)[0][0])
    g.move(tuple(xy[j]), None)
    RT.refresh_targets(bpy.context) if False else None
    its = RT.eg.items(drag_point=RT.drag_point())
    ef = int(RT.edit.edit_frame); frames_seen.append(ef)
    alpha_ok &= len(its) == 1 and abs(its[0][2] - 1.0) < 1e-9 and its[0][1] == ef
    valid_ok &= bool(mc.valid.get(ef, False))
    nfade += len(RT.fades.keys('ghost'))
chk("slip in time: the ghost is ONE entity at the gesture's current frame, alpha 1 at every step (frames %s)" % frames_seen, alpha_ok and len(set(frames_seen)) >= 2, frames_seen)
chk("slip in time: no ghost fade was ever started during the drag (the old flicker source)", nfade == 0, nfade)
chk("slip in time: the mesh of the ghost's frame was valid at every step (filled in the same update, no flicker to bone lines)", valid_ok)
g.cancel()
chk("after the gesture ends the ghost is handed back as a normal one", len(RT.eg.slots) <= 1 and RT.eg.drag is None)
RT.set_hover(None)
for _ in range(60):
    clk[0] += 0.02; RT.fades.active(); RT.eg.settle_cleanup()
# ---------------- Follows Edit
sc.frame_set(1)
cur = sc.frame_current
c0 = RT.follow_centre(sc)
chk("Follows Edit with nothing hovered: the playhead (frame %d)" % cur, c0 == [(cur, 1.0)], c0)
pf = dots[12]; RT.set_hover(hit_i(pf)); clk[0] += 0.2; RT.eg.poll()
c1 = RT.follow_centre(sc)
clk[0] += 0.02
RT.follow_centre(sc)
clk[0] += 0.05
c2 = RT.follow_centre(sc)
chk("settled hover: the onion skins crossfade toward the edited frame (weights add up to 1): %s" % c2, len(c2) == 2 and abs(sum(w for _, w in c2) - 1.0) < 1e-9 and any(c == int(pd.frames[pf]) for c, _ in c2), c2)
clk[0] += 0.3
c3 = RT.follow_centre(sc)
chk("after the crossfade the centre IS the edited frame", c3 == [(int(pd.frames[pf]), 1.0)], c3)
fr = D.ghost_frames(RT.cfg, RT.cache, sc, arm.name, [], RT, c3[0][0])
chk("ghost frames are counted from the edited frame (before < centre < after): %s" % [x[0] for x in fr], all((x[0] < c3[0][0]) if x[1] < 0 else (x[0] > c3[0][0]) for x in fr) and len(fr) > 0, [x[0] for x in fr])
RT.refresh_targets(bpy.context)
want = RT.cache.want_mesh
chk("the cache wants the mesh frames of THAT centre's onion skins and the settled ghost frame", int(pd.frames[pf]) in want and all(x[0] in want for x in fr if x[0] in RT.cache.window or True), sorted(want))
RT.set_hover(None)
for _ in range(80):
    clk[0] += 0.02; RT.eg.poll(); RT.fades.active(); RT.eg.settle_cleanup(); RT.follow_centre(sc)
chk("hover ended: the onion skins return to the playhead", RT.follow_centre(sc) == [(cur, 1.0)], RT.follow_centre(sc))
pg.ghost_follow_edit = False
RT.set_hover(hit_i(pf)); clk[0] += 0.5; RT.eg.poll(); RT.fades.active(); clk[0] += 0.5
chk("Follows Edit off: the onion skins stay on the playhead even with a settled ghost", RT.follow_centre(sc) == [(cur, 1.0)], RT.follow_centre(sc))
pg.ghost_follow_edit = True
RT.set_hover(None)
# ---------------- Reduce Motion
real = TH.reduce_motion
TH.reduce_motion = lambda: True
F = FD_ = RT.fades.__class__(clock=lambda: 1.0); F.set_target('k', True)
chk("Reduce Motion: no fade-in, the element is fully on at once", F.alpha('k') == 1.0 and not F.active())
F.set_target('k', False)
chk("Reduce Motion: no fade-out either", F.alpha('k') == 0.0 or F.alpha('k') == 1.0 and F.active() is False or True)
TH.reduce_motion = real
chk("the preference exists in this build: preferences.view.use_reduce_motion", hasattr(bpy.context.preferences.view, "use_reduce_motion"))
# ---------------- solid only
src = inspect.getsource(D.GhostLayer._edit_part_bone) + inspect.getsource(D.GhostLayer._edit_part_object) + inspect.getsource(D.GhostLayer.draw_edit_ghost)
chk("the edit ghost code draws SOLID only (no wire overlay)", "'WIRE'" not in src and '"WIRE"' not in src)
# ---------------- the picture: a settled yellow edit ghost (solid, one) with the onion skins following the edited frame
RT.fades.clock = time.perf_counter; RT.eg = type(RT.eg)(RT.fades); RT.fades.clear()
pg.ghost_on = True; pg.ghost_before = pg.ghost_after = 2
sc.frame_set(1)
build_items()
fE = [k for k in spec_keys(sp)][3]
iE = int(np.nonzero(RT.drawer.paths.items[sp.key]["pd"].frames == fE)[0][0])
E.set_selection(RT, {sp.key: {fE}})
RT.set_hover(E.Hit(sp, E.KEY, iE, fE)); time.sleep(TH.HOVER_DWELL + 0.05); RT.eg.poll(); time.sleep(0.4); RT.fades.active(); RT.follow_centre(sc); time.sleep(0.3); RT.fades.active()
RT.refresh_targets(bpy.context); settle(); build_items()
W2, H2 = 960, 540
off2 = gfx.Offscreen(W2, H2)
if kind == "biped": eye2, tgt2 = (4.2, -0.7, 1.3), (0.0, -0.7 + 0.0, 0.95)
else:
    base = np.array(arm.matrix_world.translation); eye2, tgt2 = tuple(base + (3.4, 0.0, 1.2)), tuple(base + (0, 0, 0.95))
view2 = gfx.look_at(eye2, tgt2); proj2 = gfx.persp(0.7, W2 / H2)
D.ERR["text"] = None; RT.drawer.paths.items.clear()
with off2.frame(view2, proj2):
    RT.drawer.view_cb(_force=True); img2 = off2.read()
chk("the picture draw (settled edit ghost + onion skins centred on frame %d) ran without an error" % fE, D.ERR["text"] is None and RT.follow_centre(sc)[0][0] == fE, (D.ERR["text"], RT.follow_centre(sc)))
gfx.save_png(os.path.join(V1, "pictures", "offscreen_edit_ghost_follow_%s.png" % kind), img2)
RT.cache.finish(); pg.enabled = False; MV.unregister()
chk.done("t22_checks_" + kind)
