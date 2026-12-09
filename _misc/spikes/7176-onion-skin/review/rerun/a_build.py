"""Build character blends: S (~25k evaluated verts), M (S + subsurf 1, ~100k), L (125k base + subsurf 1, ~500k).
Run: bforartists.exe -b --factory-startup --python a_build.py -- S|M|L"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import meshgen
size = args()[0]
bpy.ops.wm.open_mainfile(filepath=SRC_RIG)
rig = bpy.data.objects["rig"]
nv = {"S": 25000, "M": 25000, "L": 125000}[size]
t = time.perf_counter()
ob, nverts, nfaces, ndef = meshgen.build_mesh(rig, nv, "character")
print("mesh built", nverts, nfaces, ndef, time.perf_counter() - t)
if size in ("M", "L"):
    md = ob.modifiers.new("Subdivision", 'SUBSURF'); md.levels = 1; md.render_levels = 1
bpy.context.scene.frame_set(1)
make_walk(rig)
bpy.context.scene.frame_set(CUR_FRAME)
dg = bpy.context.evaluated_depsgraph_get()
co, idx = read_world_mesh(ob.evaluated_get(dg), True)
print("evaluated verts", len(co), "tris", len(idx), "bones", len(rig.data.bones), "mods", [m.type for m in ob.modifiers])
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, SIZES[size]))
save_result("build_" + size, dict(base_verts=nverts, base_faces=nfaces, def_bones=ndef, bones=len(rig.data.bones), eval_verts=len(co), eval_tris=len(idx), modifiers=[m.type for m in ob.modifiers]))
