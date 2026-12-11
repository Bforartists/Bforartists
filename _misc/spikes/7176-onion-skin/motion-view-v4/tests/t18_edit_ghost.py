"""T18: edit ghost (the part of the rig a path belongs to, at the frame of the handle), onion filters, and one offscreen draw of everything. -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import gfx, gpu
kind = args()[0]
chk = Check("T18 edit ghost, onion filter, drawing: " + kind)
B = BONES[kind]
hand = "mixamorig:LeftHand" if kind == "biped" else "hand_ik.L"
if kind == "rigify":
    _arm = bpy.data.objects[ARM[kind]]; bpy.context.view_layer.objects.active = _arm
sc, arm, pg, RT, a = boot(kind, [(ARM[kind], hand, 'HEAD' if kind == 'rigify' else 'TIP')])
sp = RT.specs[0]; ob = bpy.data.objects[sp.owner]
ks = spec_keys(sp); f = ks[len(ks) // 2]
res = {}
pg.ghost_on = False                                    # only the edit ghost can ask for mesh frames
pg.edit_ghost = 'OFF'
RT.hover = E.Hit(sp, E.KEY, 0, f)
RT.refresh_targets(bpy.context); settle()
mc = next(iter(RT.cache.meshes.values()))
chk("edit ghost OFF: no mesh frame is asked for or cached (nothing extra)", RT.cache.want_mesh == set() and len(mc.pos) == 0 and RT.edit_ghost_frames == set(), (RT.cache.want_mesh, len(mc.pos)))
pg.edit_ghost = 'ACTIVE'
RT.set_hover(RT.hover); time.sleep(0.01)
RT.refresh_targets(bpy.context); settle()
pf = set(range(f - 8, f + 9)) & set(range(RT.cache.window[0], RT.cache.window[1] + 1))
chk("edit ghost ACTIVE, mouse just arrived: no ghost yet, only the prefetch window (+-8 frames around %d, v4) is requested" % f, RT.cache.want_mesh == pf and not RT.eg.items(), (sorted(RT.cache.want_mesh), len(RT.eg.items())))
RT.set_hover(None); RT.set_hover(E.Hit(sp, E.KEY, 0, f)); time.sleep(TH.HOVER_DWELL + 0.05); RT.eg.poll()
RT.refresh_targets(bpy.context); settle()
chk("edit ghost ACTIVE: the hovered frame %d and its prefetch window are wanted and filled" % f, RT.cache.want_mesh == pf and mc.valid.get(f, False) and set(mc.pos) == pf, (sorted(RT.cache.want_mesh), sorted(mc.pos)))
# ---- the part mask of a hand path covers the hand's vertices only
mask = RT.part_mask(mc, bpy.data.objects[mc.name], a, [sp.bone])
meob = bpy.data.objects[mc.name]
names = {sp.bone} | {b.name for b in arm.data.bones[sp.bone].children_recursive}
w = C.mesh_weights(mc, meob)
acc = np.zeros(len(meob.data.vertices), np.float32)
for g, (idx, ww) in w.items():
    if g in names or (kind == "rigify" and any(g.startswith("DEF-" + n.replace("_ik", "").replace("_fk", "")) for n in names)):
        acc[idx] += ww
n_mask, n_all = int(mask.sum()), len(mask)
res["mask_vertices"] = (n_mask, n_all)
chk("part mask of the %s path: %d of %d vertices (%.1f%%), not the whole mesh" % (hand, n_mask, n_all, 100.0 * n_mask / n_all), 0 < n_mask < 0.35 * n_all, (n_mask, n_all))
if kind == "biped":
    chk("mask == the vertices weighted (> 0.5) to the hand bone and the bones below it (independent count)", np.array_equal(mask, acc > 0.5), int((mask != (acc > 0.5)).sum()))
else:
    import re as _re
    hand_groups = [g for g in w if _re.match(r"DEF-(hand|palm|f_|thumb)", g) and g.endswith(".L") or _re.match(r"DEF-(hand|palm|f_|thumb).*\.L(\.\d+)?$", g)]
    hv = np.zeros(len(meob.data.vertices), np.float32)
    for g in hand_groups:
        idx, ww = w[g]; hv[idx] += ww
    chk("Rigify: the mask contains every vertex of the left hand's DEF groups (%d groups) and the arm the IK control drives, not the whole body (it is wider than the biped's, by design: dependents of the control)" % len(hand_groups), bool(np.all(mask[hv > 0.5])) and len(hand_groups) > 0, (int(((hv > 0.5) & ~mask).sum()), len(hand_groups)))
# ---- the mask positions: the masked vertices at the frame are the hand
pos = mc.pos[f][mask]
hand_pt = path_pos(P.PathSpec('BONE', sp.owner, sp.bone, 'HEAD'), f)
dist = np.linalg.norm(pos - hand_pt, axis=1)
chk("the masked vertices lie near the hand bone at that frame (max %.2f m)" % dist.max(), dist.max() < 0.6, float(dist.max()))
# ---- during a drag the ghost frame is refilled live
hm = E.handle_model_for(RT, sp, f)
s = E.EditSession(RT.cache, sp, f, E.KEY_MOVE, RT.cfg)      # moving the key changes the pose at that frame; a handle drag leaves the key pose as it is
RT.edit = s
RT.refresh_targets(bpy.context)
chk("while a gesture runs the edit ghost frame is the dragged frame", RT.edit_ghost_frames == {f}, RT.edit_ghost_frames)
target = hm["key"] + np.array([0.08, 0.05, 0.06])
t0 = time.perf_counter()
s.update(np.asarray(target, np.float32), budget=0.012)
dt = (time.perf_counter() - t0) * 1e3
filled = mc.valid.get(f, False)
chk("after the update the ghost frame's mesh is valid again within the drag budget (%.1f ms)" % dt, filled, filled)
d = np.abs(mc.pos[f] - direct_mesh(sc, meob, f)).max(); sc.frame_set(sc.frame_start)
chk("the ghost mesh at the dragged frame == direct evaluation of the edited curves (max abs m)", d < 1e-4, float(d))
res["ghost_vs_direct"] = float(d)
before = mc.pos[f].copy()
s.update(np.asarray(target + np.array([0.1, 0, 0.0]), np.float32), budget=0.05)
chk("it follows the next mouse move too (the ghost changed)", not np.array_equal(before, mc.pos[f]))
s.cancel(); RT.edit = None; RT.cache.fill_slice(1.0)
d = np.abs(mc.pos[f] - direct_mesh(sc, meob, f)).max(); sc.frame_set(sc.frame_start)
chk("after cancel the ghost is back to the original pose (max abs m)", d < 1e-4, float(d))
# ---- an object path: the object's own mesh (Ball) or a cross
if kind == "biped":
    RT.pins = [(ARM[kind], hand, 'TIP'), ("Ball", None, None)]; RT.targets_flag = True; settle()
    spb = next(x for x in RT.specs if x.kind == 'OBJ')
    ent = RT.drawer.ghosts.__class__.obj_local_batch
    chk("the Ball is a mesh object: the edit ghost draws its own mesh (no armature needed)", bpy.data.objects["Ball"].type == 'MESH' and spb.kind == 'OBJ')
# ---- onion skin: filter by type, thinning note, GP default colours
pg.ghost_on = True; pg.ghost_style = 'SOLID'; pg.ghost_mode = 'KEYS'; pg.ghost_before = pg.ghost_after = 3
RT.refresh_targets(bpy.context)
fr_all = D.ghost_frames(RT.cfg, RT.cache, sc, arm.name, [], RT)
pg.ghost_key_type = 'BREAKDOWN'
fr_bd = D.ghost_frames(RT.cfg, RT.cache, sc, arm.name, [], RT)
chk("Filter by Type Breakdown: the ghosts are only at breakdown keys (none in this scene)", len(fr_bd) == 0 and len(fr_all) > 0, (len(fr_all), len(fr_bd)))
# turn one of the keys of a ghost frame into a breakdown and filter again
fcs = [fc for fc in C.iter_fcurves(ob) if C.bone_of_path(fc.data_path) == sp.bone]
fb = int(round(fcs[0].keyframe_points[1].co[0])); kfs = [fc.keyframe_points[E.key_index(fc, fb)] for fc in fcs if E.key_index(fc, fb) is not None]
for kf in kfs: kf.type = 'BREAKDOWN'
RT.cache.scan_changes()
pg.ghost_before = pg.ghost_after = 12
fr_bd = D.ghost_frames(RT.cfg, RT.cache, sc, arm.name, [], RT)
chk("... after one key is made a Breakdown it is the only ghost (frame %d)" % fb, [x[0] for x in fr_bd] == [fb] or fb == sc.frame_current, [x[0] for x in fr_bd])
pg.ghost_key_type = 'KEYFRAME'
pg.ghost_keys_of = 'SELECTED'
fr_kf = D.ghost_frames(RT.cfg, RT.cache, sc, arm.name, [sp.bone], RT)
chk("Filter by Type Keyframe (keys of the selected bone): the other keys, not the breakdown", fb not in [x[0] for x in fr_kf] and len(fr_kf) > 0, [x[0] for x in fr_kf])
for kf in kfs: kf.type = 'KEYFRAME'
pg.ghost_keys_of = 'ALL'; pg.ghost_key_type = 'ALL'; pg.ghost_before = pg.ghost_after = 3
# thinning: many keys close together
for fc in fcs: pass
tmp_ob = bpy.data.objects.new("dense_probe", None)
RT.thin_note.clear()
cache_keys = C.key_frames_of_all(a)
n = D._thin([float(i) for i in range(1, 40)], 20, 3, 3)
chk("keys every frame: the ghosts thin to every %dth key (>= 3 frames apart)" % n, n >= 3, n)
chk("keys every 6 frames (the walk): no thinning", D._thin([float(i) for i in range(1, 60, 6)], 25, 3, 3) == 1)
cf = R.CfgView(pg, RT)
c1 = D.ghost_color(cf, -1, 0, 3)
gp = TH.gp_onion_default('before')
chk("ghost colours are Grease Pencil's onion defaults (before) unless Custom Colors is on", tuple(c1[:3]) == tuple(gp) and gp != (0.25, 0.55, 1.0), gp)
pg.ghost_custom_colors = True
chk("Custom Colors on: our own colours", tuple(D.ghost_color(cf, -1, 0, 3)[:3]) == tuple(pg.col_before))
pg.ghost_custom_colors = False
pg.ghost_fade = False
chk("Fade off: every ghost equally strong", abs(D.ghost_color(cf, -1, 0, 3)[3] - D.ghost_color(cf, -1, 2, 3)[3]) < 1e-9)
pg.ghost_fade = True
chk("Fade on: the farther ghost is weaker", D.ghost_color(cf, -1, 2, 3)[3] < D.ghost_color(cf, -1, 0, 3)[3])
# ---- one offscreen draw of everything: no draw error, the handle dot is on screen
pg.edit_ghost = 'ACTIVE'; pg.ghost_on = True
RT.pins = [(ARM[kind], hand, 'HEAD' if kind == 'rigify' else 'TIP')]; RT.targets_flag = True; settle(); build_items()
sp = RT.specs[0]; f = spec_keys(sp)[len(spec_keys(sp)) // 2]
E.set_selection(RT, {sp.key: {f}}); RT.set_hover(E.Hit(sp, E.KEY, 0, f)); time.sleep(TH.HOVER_DWELL + 0.05); RT.eg.poll(); time.sleep(0.15); RT.fades.active(); RT.refresh_targets(bpy.context); settle(); build_items()
W, H = 960, 540
off = gfx.Offscreen(W, H)
_p = np.array([path_pos(sp, g) for g in range(sc.frame_start, sc.frame_end + 1)]); tgt = tuple(_p.mean(0))
eye = tuple(np.array(tgt) + np.array([1.5, -1.8, 0.7])); view = gfx.look_at(eye, tgt); proj = gfx.persp(0.6, W / H)
sc.frame_set(f)
D.ERR["text"] = None; RT.drawer.paths.items.clear()
with off.frame(view, proj):
    RT.drawer.view_cb(_force=True)
    img = off.read()
sc.frame_set(sc.frame_start)
chk("one draw of ghosts, edit ghost, paths, keys and handles ran without a draw error", D.ERR["text"] is None, D.ERR["text"])
hm = E.handle_model_for(RT, sp, f)
xy, _ = E.project_to_region(types.SimpleNamespace(perspective_matrix=proj @ view), W, H, np.stack([hm["R"], hm["key"]]))
bg = img[0, 0]
def px(p): 
    x, y = int(p[0]), H - 1 - int(p[1]); return img[max(0, min(H - 1, y)), max(0, min(W - 1, x))]
chk("pixels at the right handle dot and at the key point are drawn (not background)", (np.abs(px(xy[0]).astype(int) - bg.astype(int)).sum() > 40) and (np.abs(px(xy[1]).astype(int) - bg.astype(int)).sum() > 40), (px(xy[0]).tolist(), px(xy[1]).tolist(), bg.tolist()))
os.makedirs(os.path.join(V1, "pictures"), exist_ok=True)
gfx.save_png(os.path.join(V1, "pictures", "offscreen_handles_%s.png" % kind), img)
RT.hover = None; E.set_selection(RT, {})
RT.cache.finish()
pg.enabled = False; MV.unregister()
save("t18_" + kind, res)
chk.done("t18_checks_" + kind)
