"""T26: an armature whose OBJECT is animated (object-level location keys on the rig): the cache, the paths and the ghosts follow. -- <biped|rigify>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from motion_view import mv_draw as D
kind = args()[0]
chk = Check("T26 animated armature object: " + kind)
arm0 = bpy.data.objects[ARM[kind]]
sc = bpy.context.scene
for f, d in ((sc.frame_start, 0.0), (sc.frame_start + 12, 1.5), (sc.frame_end, -0.5)):
    arm0.location.x += d if f != sc.frame_start else 0.0
    arm0.keyframe_insert("location", frame=f)
sc.frame_set(sc.frame_start)
B = BONES[kind]
sc, arm, pg, RT, a = boot(kind, [(ARM[kind], B["free"], 'HEAD'), (ARM[kind], B["fk"], 'TIP')])
pg.ghost_on = True; pg.ghost_mode = 'EVERY'; pg.ghost_step = 6; pg.ghost_before = 1; pg.ghost_after = 1
settle()
chk("the armature object has its own location keys", any(fc.data_path == "location" for fc in C.iter_fcurves(arm)))
mx = 0.0
for f in (sc.frame_start + 3, sc.frame_start + 12, sc.frame_end - 2):
    mx = max(mx, float(np.abs(direct_arm(sc, arm, f) - a.mats[f]).max()))
sc.frame_set(sc.frame_start)
chk("bone matrices in the cache == direct evaluation at 3 frames with the object moving (max abs %.2g)" % mx, mx < 1e-5, mx)
for sp in RT.specs:
    f = sc.frame_start + 9
    pd = path_pos(sp, f); dp = direct_point(sc, sp, f); sc.frame_set(sc.frame_start)
    chk("path %s: the position at frame %d equals direct evaluation (%.2g m)" % (sp.label, f, float(np.linalg.norm(pd - dp))), np.linalg.norm(pd - dp) < 1e-4, float(np.linalg.norm(pd - dp)))
# the paths move with the object: the path at two frames differs by about the object's motion
x0, x1 = a.wmat[sc.frame_start][0, 3], a.wmat[sc.frame_start + 12][0, 3]
chk("the cached object matrix follows the object keys (x %.2f -> %.2f)" % (x0, x1), abs(x1 - x0) > 1.0, (x0, x1))
sc.frame_set(sc.frame_start + 6)
fr = D.ghost_frames(RT.cfg, RT.cache, sc, arm.name, [], RT)
RT.refresh_targets(bpy.context); settle()
mc = next(iter(RT.cache.meshes.values()))
err = max(float(np.abs(mc.pos[x[0]] - direct_mesh(sc, bpy.data.objects[mc.name], x[0])).max()) for x in fr if x[0] in mc.pos) if fr else 0.0
sc.frame_set(sc.frame_start)
chk("ghost meshes (frames %s) equal direct evaluation with the object moving (max abs %.2g)" % ([x[0] for x in fr], err), err < 1e-4 and len(fr) >= 1, err)
# an edit on a bone while the object moves: key edit still exact at the key
s = E.EditSession(RT.cache, RT.specs[0], spec_keys(RT.specs[0])[2], E.KEY_MOVE, RT.cfg)
T = s.p0 + np.array([0.04, 0.02, 0.03], np.float32)
s.update(T, budget=1.0)
f = spec_keys(RT.specs[0])[2]
e = float(np.linalg.norm(direct_point(sc, RT.specs[0], f) - T)); sc.frame_set(sc.frame_start); s.cancel()
chk("dragging a key of a bone under a moving armature object lands on the target (%.3f mm)" % (e * 1000), e < 5e-4, e)
RT.cache.finish(); pg.enabled = False; MV.unregister()
chk.done("t26_checks_" + kind)
