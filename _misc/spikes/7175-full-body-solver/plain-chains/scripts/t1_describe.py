"""Test 1: setup effort. Generates the description from the bones alone, loads it in the kit, lists everything that was guessed."""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/scripts"))
import plain as pl, subjects as sj, numpy as np, json, time, bpy
subj = sys.argv[sys.argv.index("--") + 1]; cfg = sj.CFG[subj]
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
t0 = time.perf_counter(); m, g = pl.auto_map(arm, meshes, subj); t_gen = (time.perf_counter() - t0) * 1e3
R, m2, g2, path = pl.make_rig(subj, tag="_desc")
rest = pl.joints(R); 
bones = [b for b in arm.data.bones if b.use_deform]
leaves = [j[:-4] for j in m["joints"] if j.endswith(".tip")]
unconn = [b.name for b in bones if b.parent is not None and not b.use_connect]
# leaf bones that look like markers rather than limb ends (very short or no weight): measured by vertex weight share
me = bpy.data.objects[meshes[0]]; wsum = {b.name: 0.0 for b in bones}
gname = {gr.index: gr.name for gr in me.vertex_groups}
for v in me.data.vertices:
    for gg in v.groups:
        n = gname[gg.group]
        if n in wsum: wsum[n] += gg.weight
leaf_info = [dict(bone=l, length_mm=float(arm.data.bones[l].length * 1e3), weight_sum=round(wsum[l], 2)) for l in leaves]
out = dict(subject=subj, bones=len(arm.data.bones), deform_bones=len(bones), unconnected_bones=len(unconn), joints=len(m["joints"]), tips=len(leaves), roots=[j for j, e in m["joints"].items() if e["parent"] is None],
           generate_ms=t_gen, kit_loaded=True, rest_joint_vs_bone_mm=float(np.abs(rest - R.S.P0).max() * 1e3), scale_m=R.scale,
           guesses=g, leaf_bones=leaf_info, map_path="results/maps/%s_desc_merged.json" % subj,
           per_rig_hand_input="none for the map. The test scripts name the dragged joint and the pinned parts (choices of the test, listed in scripts/subjects.py)")
pl.dump(pl.W + "results/t1_describe_%s.json" % subj, out)
print(subj, "bones", out["bones"], "joints", out["joints"], "roots", out["roots"], "leaf bones", [(l["bone"], round(l["length_mm"]), l["weight_sum"]) for l in leaf_info], "gen %.1f ms" % t_gen)
