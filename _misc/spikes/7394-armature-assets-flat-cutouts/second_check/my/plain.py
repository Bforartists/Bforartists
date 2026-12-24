import bpy, os, sys, glob, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); D = sys.argv[-1]
for f in sorted(glob.glob(os.path.join(H, D, "*.blend"))):
    bpy.ops.wm.open_mainfile(filepath=f); dg = bpy.context.evaluated_depsgraph_get(); w = np.load(f[:-6] + ".npz"); worst = 0
    for n in w.files:
        e = bpy.data.objects[n].evaluated_get(dg); m = e.to_mesh(); P = np.array([tuple(e.matrix_world @ v.co) for v in m.vertices]); worst = max(worst, float(np.linalg.norm(P - w[n], axis=1).max()) if len(P) == len(w[n]) else 1e9)
    print("RES plain", bpy.app.version_string, os.path.basename(f), round(worst * 1000, 6), "mm", len(w.files))
