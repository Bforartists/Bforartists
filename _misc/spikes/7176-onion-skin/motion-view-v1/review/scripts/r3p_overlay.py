"""R3p: overlays-off guard of the patched mv_draw (fake 3D-view context), _force still draws. Run with MV_CODE=<patched code>."""
import sys, os, types; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
sys.path.insert(0, os.path.join(V1, "tests"))
import gfx
import scene_dep

rep = Rep("r3p_overlay")
clear_scene()
sc = bpy.context.scene
arm = scene_dep.make_armature("Arm1", [("b", (0, 0, 0), (0, 0, 1), None, False)])
pb = arm.pose.bones["b"]
for f, x in {1: 0.0, 11: 3.0, 21: 5.0}.items():
    pb.location = (x, 0, 0); pb.keyframe_insert("location", frame=f)
skinned_grid("Box", arm, [("b", 0.0, 1.0)])
sc.frame_set(15)
RT = R.RT
RT.setup(cfg(ghost_mode='KEYS', paths_on=True, use_blender_settings=False, path_type='RANGE', frame_start=1, frame_end=40), sc)
RT.active = True
cache = C.PoseCache(sc); RT.cache = cache
a = cache.track_arm(arm); cache.track_meshes(arm); cache.need_bones[arm.name] = {0}; cache.set_window(1, 40)
cache.want_mesh = {1, 21, 15}; fill_all(cache)
RT.specs = [P.PathSpec('BONE', arm.name, "b", 'HEAD')]
off = gfx.Offscreen(640, 360)
real_bpy = D.bpy
out = {}
for show in (True, False):
    fake = types.SimpleNamespace(context=types.SimpleNamespace(space_data=types.SimpleNamespace(overlay=types.SimpleNamespace(show_overlays=show)),
                                                               region_data=object(), scene=sc, region=None), data=bpy.data)
    D.bpy = fake
    r0 = D.STATS["redraws"]
    with off.frame(gfx.look_at((2, -10, 0.5), (2, 0, 0.5)), gfx.persp(0.7, 640 / 360)):
        RT.drawer.view_cb()
    out["overlays %s: view_cb drew" % ("on" if show else "off")] = D.STATS["redraws"] > r0
    D.bpy = real_bpy
r0 = D.STATS["redraws"]
with off.frame(gfx.look_at((2, -10, 0.5), (2, 0, 0.5)), gfx.persp(0.7, 640 / 360)):
    RT.drawer.view_cb(_force=True)
out["no space (headless), _force: drew"] = D.STATS["redraws"] > r0
out["draw error"] = D.ERR["text"]
rep("overlay guard", out)
RT.active = False; cache.drop_all()
rep.save()
