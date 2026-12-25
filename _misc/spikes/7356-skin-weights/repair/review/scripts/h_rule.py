# Issue #7356 review H: could "how many points of a piece see a bone, with and without the other
# pieces" tell a covered layer from a wing? Heating points per loose piece, numpy restatement.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "methods")); import native_repaired as nr
out = {}
def whole(s):  # all meshes of the character joined into one
    V, P, B = character(s, origin=False)
    rig = [o for o in bpy.data.objects if o.type == "ARMATURE" and o.name.startswith("RIG ")][0]
    Vs, Ps, k = [], [], 0
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers):
            Vs.append(np.array([(o.matrix_world @ v.co)[:] for v in o.data.vertices])); Ps += [[i + k for i in p.vertices] for p in o.data.polygons]; k += len(Vs[-1])
    V = np.vstack(Vs); c = np.array([V[:, 0].mean(), V[:, 1].mean(), V[:, 2].min()])
    return V - c, Ps, [[n, h - c, t - c, p] for n, h, t, p in B]
for s in ("wing_bird", "wing_dragon", "biped_heavy", "head_stylized"):
    V, P, B = whole(s); ob, ao = build(V, P, B); parts = nr._read_mesh(ob)["pieces"]; A = arrays(ob, ao)
    H = heat(*A, own="skip", solve=False)[1]["H"]; rows = []
    for p in parts:
        look = -np.ones(len(V), int); look[p] = range(len(p)); T = A[1][look[A[1][:, 0]] >= 0]
        Ha = heat(A[0][p], look[T], A[2], A[3], own="skip", solve=False)[1]["H"]
        rows.append((len(p), round(float((H[p] > 0).mean()), 3), round(float((Ha > 0).mean()), 3)))
    out[s] = rows; print("@@", s, "(points, share heated together, share heated alone)", rows, flush=True)
save("h_rule.json", out)
