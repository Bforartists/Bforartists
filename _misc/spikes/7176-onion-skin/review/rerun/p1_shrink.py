"""Is the 14 s first frame of the Shrinkwrap case specific to the hidden scene? Times first evaluation in real vs hidden scene."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
rig, ch = load_size("M")
sc = bpy.context.scene; pc = time.perf_counter
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=7, radius=4, location=(0, 0, -4.0))
env = bpy.context.active_object; env.modifiers.new("s", 'SUBSURF').levels = 1
con = rig.pose.bones["foot_ik.L"].constraints.new('SHRINKWRAP'); con.target = env; con.shrinkwrap_type = 'NEAREST_SURFACE'
out = {}
a = pc(); s2 = bpy.data.scenes.new("h"); s2.collection.objects.link(rig); s2.collection.objects.link(ch); s2.frame_set(10); out["hidden_first_frame_set_ms"] = (pc() - a) * 1e3
a = pc(); s2.frame_set(11); out["hidden_second_frame_set_ms"] = (pc() - a) * 1e3
bpy.data.scenes.remove(s2)
a = pc(); sc.frame_set(10); out["real_first_frame_set_ms"] = (pc() - a) * 1e3
a = pc(); sc.frame_set(11); out["real_second_frame_set_ms"] = (pc() - a) * 1e3
a = pc(); s2 = bpy.data.scenes.new("h"); s2.collection.objects.link(rig); s2.frame_set(10); out["hidden_armature_only_first_ms"] = (pc() - a) * 1e3
print(out); save_result("p1_shrink_M", out)
