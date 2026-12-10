"""Review export (runs inside Bforartists, headless). Builds my own map of the plain biped from the bones (same generic rule as the
plain-chain test: every deform bone a ball joint, a tip at every leaf), in two forms: 'lim' (the tester's guessed limits, reproduced as
data, and hinges at elbows and knees) and 'nolim' (every joint a ball, no limits). Constructs the FROZEN kit's Rig on it, captures the
skeleton spec the kit builds, and writes spec + rest mesh + skin weights so the solver studies can run in plain Python.
Writes only under review/out."""
import sys, os, json
sys.dont_write_bytecode = True
KIT = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1/code")
RW = (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/review/")
sys.path.insert(0, KIT); sys.path.insert(0, KIT + "/solver"); sys.path.insert(0, RW + "scripts")
import numpy as np
import bpy
import skel_gen
CAP = {}
_orig = skel_gen.SkelGen.__init__
def _cap(self, spec):
    CAP["spec"] = spec; _orig(self, spec)
skel_gen.SkelGen.__init__ = _cap          # capture only, behaviour unchanged (in memory, kit file untouched)
import puppet as pp
from rv_map import build_map, MyRig


def tolist(o):
    if isinstance(o, np.ndarray): return o.tolist()
    if isinstance(o, dict): return {k: tolist(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [tolist(v) for v in o]
    if isinstance(o, (np.floating,)): return float(o)
    return o


arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
mesh = [o for o in bpy.data.objects if o.type == 'MESH']
print("armature", arm.name, "meshes", [m.name for m in mesh], "bones", len(arm.data.bones))
for form in ("lim", "nolim"):
    m = build_map(arm, [o.name for o in mesh], limits=(form == "lim"))
    p = RW + "out/maps/A_%s.json" % form
    json.dump(m, open(p, "w"), indent=1)
    R = MyRig(p, RW + "tmp")
    spec = CAP["spec"]
    out = dict(spec=tolist(spec), scale_kit=float(R.scale), height=float(R.height), K=float(R.K), names=R.S.names)
    json.dump(out, open(RW + "out/spec_%s.json" % form, "w"))
    print(form, "N", R.S.N, "scale(kit formula)", R.scale, "height", R.height, "K", R.K)

# rest mesh (evaluated, world), triangles, skin weights per puppet joint (same rule as the kit's SkinProbe)
S = R.S
ob = mesh[0]
dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg)
n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
Mo = np.array(ob.matrix_world); co = a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3]
me = ob.data; me.calc_loop_triangles(); tris = np.array([t.vertices[:] for t in me.loop_triangles], int)
gname = {g.index: g.name for g in ob.vertex_groups}
Wj = np.zeros((len(me.vertices), S.N))
for v in me.vertices:
    for g in v.groups:
        nm = gname[g.group]
        if nm in S.idx: Wj[v.index, S.idx[nm]] += g.weight
s = Wj.sum(1); ok = s > 1e-9; Wj[ok] /= s[ok, None]
print("mesh verts", n, "tris", len(tris), "unweighted", int((~ok).sum()), "mods", [md.type for md in ob.modifiers])
for md in ob.modifiers:
    if md.type == 'ARMATURE': print("armature mod preserve volume", md.use_deform_preserve_volume)
np.savez_compressed(RW + "out/mesh_A.npz", V=co, F=tris, W=Wj, ok=ok)
print("done")
