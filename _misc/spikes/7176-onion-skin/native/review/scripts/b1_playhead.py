"""Playhead fill timing, no ghost operator (runs on any build). bforartists/blender -b --factory-startup --python b1_playhead.py -- <S|M|L> <out.json>
Reads the stand-in files of the spike (read only). Methods per 5 ghosts: frame_set only, + len(data.vertices) (implementer),
+ to_mesh/foreach_get (spike), and subdivision modifier info."""
import sys, os, json, time
SPIKE = r"C:\3D_Stuff\bfa_spikes\7176-onion-skin"
sys.path.insert(0, SPIKE)
import bpy
import numpy as np
import common as sc_common
size, outp = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.open_mainfile(filepath=os.path.join(SPIKE, sc_common.SIZES[size]), load_ui=False, use_scripts=False)
rig = bpy.data.objects["rig"]; ch = bpy.data.objects["character"]
rig.animation_data_create(); sc_common.make_walk(rig)
sc = bpy.context.scene
CUR = 20; frames = [CUR + o for o in (-10, -5, 5, 10, 15)]
pc = time.perf_counter
sc.frame_set(CUR)
def run(read):
    t0 = pc(); tf = 0.0
    for f in frames:
        a = pc(); sc.frame_set(f); tf += pc() - a
        d = bpy.context.evaluated_depsgraph_get(); e = ch.evaluated_get(d)
        if read == "len":
            len(e.data.vertices)
        elif read == "to_mesh":
            m = e.to_mesh(); n = len(m.vertices); co = np.empty(n * 3, np.float32); m.vertices.foreach_get("co", co); e.to_mesh_clear()
    sc.frame_set(CUR)
    return (pc() - t0) * 1e3 / 5, tf * 1e3 / 5
res = dict(size=size, version=bpy.app.version_string, build_type=getattr(bpy.app, "build_type", b"").decode() if isinstance(getattr(bpy.app, "build_type", ""), bytes) else str(getattr(bpy.app, "build_type", "")),
           mods=[(m.type, getattr(m, "levels", None), getattr(m, "show_viewport", None)) for m in ch.modifiers],
           verts_orig=len(ch.data.vertices), threads=bpy.app.handlers and os.cpu_count())
for k in ("none", "len", "to_mesh"):
    run(k)
    xs = [run(k) for _ in range(6)]
    res[k + "_per_ghost_ms_min"] = min(x[0] for x in xs)
    res[k + "_per_ghost_ms_median"] = float(np.median([x[0] for x in xs]))
    res[k + "_frame_set_part_ms_median"] = float(np.median([x[1] for x in xs]))
d = bpy.context.evaluated_depsgraph_get(); m = ch.evaluated_get(d).to_mesh(); res["verts_eval"] = len(m.vertices); ch.evaluated_get(d).to_mesh_clear()
# Same without the Subdivision modifier (what is left: armature skinning of the base mesh).
for m in ch.modifiers:
    if m.type == 'SUBSURF':
        m.show_viewport = False
xs = [run("to_mesh") for _ in range(6)]
res["no_subsurf_to_mesh_per_ghost_ms_median"] = float(np.median([x[0] for x in xs]))
json.dump(res, open(outp, "w"), indent=1)
print("B1", json.dumps(res))
