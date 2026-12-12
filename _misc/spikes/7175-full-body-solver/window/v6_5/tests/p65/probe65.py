import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, gpu, rv65 as rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]
G = rv.init("steps", OUT); S = G["S"]; PW = G["PW"]
print("NAMES", list(S.names))
print("PIXEL", bpy.context.preferences.system.pixel_size, bpy.context.preferences.system.ui_scale)
v3 = bpy.context.preferences.themes[0].view_3d
for k in ("object_selected", "object_active", "bone_pose", "bone_pose_active"): print("THEME", k, tuple(round(c, 4) for c in getattr(v3, k)[:3]))
print("PANEL", bpy.types.Panel.bl_rna_get_subclass_py("VIEW3D_PT_overlay_bones") is not None, hasattr(bpy.types, "VIEW3D_PT_puppet_overlay"))
gpu.init()
try:
    ok = PW._sdf_draw  # shader build happens at first draw
    off = gpu.types.GPUOffScreen(64, 64)
    with off.bind():
        from mathutils import Matrix
        gpu.matrix.load_projection_matrix(Matrix(((2/64,0,0,-1),(0,2/64,0,-1),(0,0,-1,0),(0,0,0,1)))); gpu.state.blend_set('ALPHA')
        print("SDF", PW._sdf_draw(0, 32, 32, 10, 0, (1, 0, 0, 1)), PW._sdf["ok"])
except Exception as e: print("ERR", repr(e))
