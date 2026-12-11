"""path_range_for: the range grown to the keys, with the cap. A cube keyed at 1 / 20 / 40 plus one stray key; and a long shot. -- none <tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from simwin import *

tag = args()[1]
rows = Rows("p_range [%s]" % tag)
sc = bpy.context.scene
MV.register()
pg = bpy.context.window_manager.motion_view
RT.setup(R.CfgView(pg, RT), sc)
for stray, (fs, fe), label in ((None, (1, 250), "no stray key"), (-5000, (1, 250), "a stray key at -5000"), (100000, (1, 250), "a stray key at 100000"),
                               (None, (1, 3000), "a 3000-frame range (Use Blender's range off)")):
    pg.enabled = False
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for a_ in list(bpy.data.actions):
        bpy.data.actions.remove(a_)
    bpy.ops.mesh.primitive_cube_add()
    cube = bpy.context.object
    for f, x in ((1, 0.0), (20, 3.0), (40, -2.0)) + (((stray, 1.0),) if stray is not None else ()):
        cube.location.x = x
        cube.keyframe_insert("location", frame=f)
    for o in bpy.context.view_layer.objects:
        o.select_set(o == cube)
    bpy.context.view_layer.objects.active = cube
    sc.frame_start, sc.frame_end = fs, fe
    pg.use_blender_settings = fe == 250
    pg.path_type, pg.frame_start, pg.frame_end = 'RANGE', fs, fe
    pg.enabled = True
    RT.targets_flag = True
    for _ in range(5):
        RT.tick()
    sp = RT.specs[0]
    f0, f1, st = P.path_range_for(RT.cache, RT.cfg, sc, sp, cube)
    rows("%s: path range %d..%d (the keys 1 / 20 / 40 inside: %s, the whole range %d..%d inside: %s)" % (label, f0, f1, f0 <= 1 and f1 >= 40, fs, fe, f0 <= fs and f1 >= fe),
         f0 <= 1 and f1 >= 40 and f0 <= fs and f1 >= fe)
rows.done("p_range_%s" % tag)
pg.enabled = False; MV.unregister()
