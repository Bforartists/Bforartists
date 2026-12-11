"""T30: Spin Trails (display only): axis tips equal direct evaluation, circles of the right radius, scale widens the box, Around Edit sections, Off builds
nothing, theme colours, cost, pictures. -- <biped|rigify|cube>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import gfx
from motion_view import mv_draw as D
kind = args()[0]
chk = Check("T30 spin trails: " + kind)
res = {}
cap = []
real_b = D.batch_for_shader
def spy(sh, t, d): cap.append(d); return real_b(sh, t, d)
D.batch_for_shader = spy
def draw_once(W=960, H=540, eye=(2.5, -4.0, 2.0), tgt=(0, 0, 0.5)):
    off = gfx.Offscreen(W, H); view = gfx.look_at(eye, tgt); proj = gfx.persp(0.9, W / H)
    RT.drawer.paths.items.clear(); D.ERR["text"] = None
    t0 = time.perf_counter()
    with off.frame(view, proj):
        RT.drawer.view_cb(_force=True); img = off.read()
    return img, (time.perf_counter() - t0) * 1e3
if kind == "cube":
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for a_ in list(bpy.data.actions): bpy.data.actions.remove(a_)
    bpy.ops.mesh.primitive_cube_add(); cube = bpy.context.object; cube.name = "Cube"
    sc = bpy.context.scene; sc.frame_start, sc.frame_end = 1, 30
    cube.rotation_euler = (0, 0, 0); cube.keyframe_insert("rotation_euler", frame=1)
    cube.rotation_euler = (0, 0, 2 * math.pi); cube.keyframe_insert("rotation_euler", frame=30)
    cube.scale = (1, 1, 1); cube.keyframe_insert("scale", frame=1); cube.scale = (3, 3, 3); cube.keyframe_insert("scale", frame=30)
    for fc in C.iter_fcurves(cube):
        for k in fc.keyframe_points: k.interpolation = 'LINEAR'
    cube.location = (0, 0, 0); cube.keyframe_insert("location", frame=1); cube.keyframe_insert("location", frame=30)
    sc.frame_set(1)
    sc, pg = boot_free(cube)
    pg.spin_mode = 'AXES'; pg.spin_range = 'WHOLE'; pg.spin_size = 0.5; pg.spin_step = 1
    settle(); build_items()
    sp = RT.specs[0]; ob = cube
    fr = np.arange(1, 31)
    P_, A, B = P.spin_geometry(RT.cache, sp, ob, fr, RT.cfg)
    L = 0.5 * P.spin_reference(RT.cache, sp, ob)
    # the object scales, so its axes (normalised) keep the length L: the circle radius is L for X and Y, the Z tip is a point
    rx = np.linalg.norm((A[0] - P_)[:, :2], axis=1); ry = np.linalg.norm((A[1] - P_)[:, :2], axis=1)
    chk("object rotating about Z: the X and Y axis tips trace a circle of radius L=%.3f (min %.4f max %.4f)" % (L, rx.min(), rx.max()), abs(rx - L).max() < 1e-4 and abs(ry - L).max() < 1e-4, (rx.min(), rx.max()))
    zs = A[2]
    chk("... and the twist (Z) axis tip is a point (spread %.2g m)" % float(np.ptp(zs, axis=0).max()), np.ptp(zs, axis=0).max() < 1e-4, float(np.ptp(zs, axis=0).max()))
    d_ = np.array([direct_obj(sc, cube, f) for f in (1, 8, 15, 22, 30)]); sc.frame_set(1)
    e = max(float(np.abs((d_[i][:3, 3] + d_[i][:3, 0] / np.linalg.norm(d_[i][:3, 0]) * L) - A[0][f - 1]).max()) for i, f in enumerate((1, 8, 15, 22, 30)))
    chk("axis tips equal direct evaluation M[:3,3] + M[:3,axis]*L at frames 1, 8, 15, 22, 30 (%.2g m)" % e, e < 1e-4, e)
    # BOX: scale widens it
    pg.spin_mode = 'BOX'
    P2, A2, B2 = P.spin_geometry(RT.cache, sp, ob, fr, RT.cfg)
    ext = lambda i: float(np.ptp(B2[:, i, :], axis=0).max())
    chk("object scaling 1 -> 3: the box grows with it (extent %.3f at frame 1 -> %.3f at frame 30, ratio %.3f)" % (ext(0), ext(29), ext(29) / ext(0)), abs(ext(29) / ext(0) - 3.0) < 0.05 or ext(29) > 2.0 * ext(0), ext(29) / ext(0))
    # theme colours
    th = bpy.context.preferences.themes[0].user_interface
    old = tuple(th.axis_x); th.axis_x = (0.11, 0.22, 0.33)
    pg.spin_mode = 'AXES'; cap.clear(); draw_once()
    cols = [np.asarray(d["color"]) for d in cap if "color" in d]
    th.axis_x = old
    chk("the trails use the theme's axis colours (axis_x set to 0.11 / 0.22 / 0.33 shows up in the batch)", any((np.abs(c[:, :3] - np.array([0.11, 0.22, 0.33])) < 0.01).all(axis=1).any() for c in cols), [c.shape for c in cols][:3])
    # Off: nothing built
    pg.spin_mode = 'OFF'; D.STATS["spin_batches"] = 0; D.STATS["spin_build_ms"] = 0.0; D.STATS["spin_draw_ms"] = 0.0
    draw_once()
    chk("Off: zero batches, zero build ms, zero draw ms, no spin data on the path", D.STATS.get("spin_batches", 0) == 0 and D.STATS.get("spin_build_ms", 0.0) == 0.0 and D.STATS.get("spin_draw_ms", 0.0) == 0.0 and all("spin" not in it for it in RT.drawer.paths.items.values()), dict(batches=D.STATS.get("spin_batches"), ms=D.STATS.get("spin_build_ms")))
    # pictures
    for mode, fn in (('AXES', "offscreen_spin_axes_cube.png"), ('BOX', "offscreen_spin_box_cube.png")):
        pg.spin_mode = mode; pg.spin_opacity = 0.6 if mode == 'AXES' else 0.5; pg.spin_fade = False
        sc.frame_set(12); settle()
        img, ms = draw_once(eye=(7, -9, 6), tgt=(0, 0, 0.5))
        chk("picture %s drawn without an error (%.1f ms)" % (mode, ms), D.ERR["text"] is None, D.ERR["text"])
        gfx.save_png(os.path.join(V1, "pictures", fn), img)
    RT.cache.finish(); pg.enabled = False; MV.unregister()
elif kind == "biped":
    sc, arm, pg, RT, a = boot("biped", [(ARM["biped"], "mixamorig:Hips", 'HEAD'), (ARM["biped"], "mixamorig:LeftHand", 'TIP'), (ARM["biped"], "mixamorig:RightHand", 'TIP'),
                                         (ARM["biped"], "mixamorig:LeftFoot", 'HEAD'), (ARM["biped"], "mixamorig:RightFoot", 'HEAD'), ("Ball", None, None)])
    pg.spin_mode = 'AXES'; pg.spin_range = 'WHOLE'; pg.spin_size = 0.5; pg.spin_step = 1; pg.spin_fade = True
    settle(); build_items()
    sp = next(s for s in RT.specs if s.bone == "mixamorig:Hips"); ob = arm
    fr = np.array([5, 11, 19, 27, 40])
    P_, A, B = P.spin_geometry(RT.cache, sp, ob, fr, RT.cfg)
    L = 0.5 * float(a.length[a.bidx[sp.bone]])
    e = 0.0
    for i, f in enumerate(fr):
        M_ = direct_arm(sc, arm, int(f))[a.bidx[sp.bone]]
        for ax in range(3): e = max(e, float(np.abs(M_[:3, 3] + M_[:3, ax] * L - A[ax][i]).max()))
    sc.frame_set(sc.frame_start)
    chk("bone path (hips head): axis tips equal direct evaluation M[:3,3] + M[:3,axis]*L at 5 frames (%.2g m)" % e, e < 1e-4, e)
    # Around Edit sections
    keys = spec_keys(sp); k = keys[3]
    d_edit = None
    pg.spin_range = 'EDIT'
    f0_, f1_, st_ = P.path_range_for(RT.cache, RT.cfg, sc, sp, ob)
    pdx = P.build_path(RT.cache, sp, f0_, f1_, st_, RT.cfg, sc)
    d1 = P.build_spin(RT.cache, sp, pdx, RT.cfg, ob, k + 3, keys)        # a frame between two keys: the section keys[3]..keys[4]
    d2 = P.build_spin(RT.cache, sp, pdx, RT.cfg, ob, k, keys)            # a key: both sections around it
    chk("Around Edit, focus between two keys: only the section %d..%d" % (k, keys[4]), d1 is not None and d1["frames"].min() == k and d1["frames"].max() == keys[4], (d1["frames"].min(), d1["frames"].max()) if d1 else None)
    chk("Around Edit, focus on a key: the sections on both sides (%d..%d)" % (keys[2], keys[4]), d2 is not None and d2["frames"].min() == keys[2] and d2["frames"].max() == keys[4], (d2["frames"].min(), d2["frames"].max()) if d2 else None)
    pg.spin_range = 'WHOLE'
    dw = P.build_spin(RT.cache, sp, pdx, RT.cfg, ob, k, keys)
    chk("Whole Path: every frame of the path (%d of %d)" % (len(dw["frames"]), int(pdx.have.sum())), len(dw["frames"]) == int(pdx.have.sum()))
    pg.spin_step = 4
    dw4 = P.build_spin(RT.cache, sp, pdx, RT.cfg, ob, k, keys); pg.spin_step = 1
    chk("Step 4 samples every 4th frame", len(dw4["frames"]) == len(range(0, int(pdx.have.sum()), 4)), len(dw4["frames"]))
    # live: the trails are rebuilt when the path is (an edit) and follow the hover focus
    # cost with 6 paths, Whole Path
    cost = {}
    for mode in ('AXES', 'BOX'):
        pg.spin_mode = mode; pg.spin_range = 'WHOLE'
        draw_once(); ts = []; bms = []
        for i in range(6):
            RT.drawer.paths.items.clear(); D.STATS["spin_build_ms"] = 0.0
            img, ms = draw_once()
            ts.append(D.STATS.get("spin_draw_ms", 0.0)); bms.append(D.STATS.get("spin_build_ms", 0.0))
        # a plain redraw (nothing rebuilt)
        off = gfx.Offscreen(960, 540); view = gfx.look_at((4, -4, 2), (0, 0, 1)); proj = gfx.persp(0.9, 960 / 540)
        rd = []
        with off.frame(view, proj):
            RT.drawer.view_cb(_force=True)
            for i in range(10):
                t0 = time.perf_counter(); RT.drawer.view_cb(_force=True); rd.append((time.perf_counter() - t0) * 1e3)
        cost[mode] = dict(build_ms_6_paths=float(np.mean(bms)), marks_ms_last_path=float(np.mean(ts)), redraw_total_ms=float(np.mean(rd)))
    res["cost"] = cost
    chk("cost with %d paths, Whole Path: Axes build %.2f ms, Box build %.2f ms for all paths (rebuilt only with the path); the per-redraw spin marks of one path %.2f / %.2f ms" % (len(RT.specs), cost['AXES']['build_ms_6_paths'], cost['BOX']['build_ms_6_paths'], cost['AXES']['marks_ms_last_path'], cost['BOX']['marks_ms_last_path']),
        cost['AXES']['build_ms_6_paths'] < 8 and cost['AXES']['marks_ms_last_path'] < 1.0 and cost['BOX']['marks_ms_last_path'] < 1.0, cost)
    save("t30_biped", res)
    RT.cache.finish(); pg.enabled = False; MV.unregister()
else:
    sc, arm, pg, RT, a = boot("rigify", [(ARM["rigify"], "hand_ik.L", 'HEAD'), (ARM["rigify"], "hand_ik.R", 'HEAD'), (ARM["rigify"], "torso", 'HEAD'), (ARM["rigify"], "foot_ik.L", 'HEAD'),
                                          (ARM["rigify"], "foot_ik.R", 'HEAD'), (ARM["rigify"], "hand_ik.L", 'TIP')])
    pg.spin_mode = 'BOX'; pg.spin_range = 'WHOLE'; pg.spin_step = 1
    settle(); build_items()
    sp = next(s for s in RT.specs if s.bone == "hand_ik.L" and s.point == 'HEAD')
    P_, A, B = P.spin_geometry(RT.cache, sp, arm, np.array([3, 13, 25]), RT.cfg)
    pg.spin_mode = 'AXES'
    P_, A, B = P.spin_geometry(RT.cache, sp, arm, np.array([3, 13, 25]), RT.cfg)
    L = 0.5 * float(a.length[a.bidx[sp.bone]]); e = 0.0
    for i, f in enumerate((3, 13, 25)):
        M_ = direct_arm(sc, arm, f)[a.bidx[sp.bone]]
        for ax in range(3): e = max(e, float(np.abs(M_[:3, 3] + M_[:3, ax] * L - A[ax][i]).max()))
    sc.frame_set(sc.frame_start)
    chk("Rigify hand control: axis tips equal direct evaluation (%.2g m)" % e, e < 1e-4, e)
    cost = {}
    for mode in ('AXES', 'BOX'):
        pg.spin_mode = mode; draw_once(eye=(3, -3, 1.5), tgt=(0, 0, 1)); bms = []
        for i in range(6):
            RT.drawer.paths.items.clear(); D.STATS["spin_build_ms"] = 0.0; draw_once(eye=(3, -3, 1.5), tgt=(0, 0, 1)); bms.append(D.STATS.get("spin_build_ms", 0.0))
        cost[mode] = dict(build_ms_all_paths=float(np.mean(bms)), marks_ms=float(D.STATS.get("spin_draw_ms", 0.0)))
    chk("Rigify cost with %d paths, Whole Path: Axes build %.2f ms, Box %.2f ms; spin marks of one path %.2f ms" % (len(RT.specs), cost['AXES']['build_ms_all_paths'], cost['BOX']['build_ms_all_paths'], cost['BOX']['marks_ms']), cost['AXES']['build_ms_all_paths'] < 8, cost)
    res["cost"] = cost; save("t30_rigify", res)
    RT.cache.finish(); pg.enabled = False; MV.unregister()
D.batch_for_shader = real_b
chk.done("t30_checks_" + kind)
