"""Native ghost cache benchmark on one real character. Never saves the character.
Run: bforartists.exe -b --factory-startup --python n1_bench.py -- <sky|cartoon|bodymech|rain>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n_common import *
key = args()[0]
out = dict(key=key)
info, rig, targets, keyed = load_standin(key) if key in ("S", "M", "L") else load_real(key)
if not keyed: keyed = ['hand_ik.L', 'foot_ik.L', 'torso', 'hips', 'hand_ik.R', 'foot_ik.R']
out.update(info); out["rig"] = rig.name; out["bones"] = len(rig.data.bones)
out["targets"] = [o.name for o in targets]
sc = bpy.context.scene; vl = bpy.context.view_layer
frames = [CUR + o for o in GHOST_OFFSETS]
R = rig.name
# ---- handlers (session disturbance) ----
hits = dict(pre=0, post=0, dg_pre=0, dg_post=0)
def h1(s, d=None): hits["pre"] += 1
def h2(s, d=None): hits["post"] += 1
def h3(s, d=None): hits["dg_pre"] += 1
def h4(s, d=None): hits["dg_post"] += 1
bpy.app.handlers.frame_change_pre.append(h1); bpy.app.handlers.frame_change_post.append(h2)
bpy.app.handlers.depsgraph_update_pre.append(h3); bpy.app.handlers.depsgraph_update_post.append(h4)
# make sure the main graph is up to date first
a = pc(); bpy.context.evaluated_depsgraph_get(); out["main_catchup_baseline_ms"] = (pc() - a) * 1e3
# ---- cold build, several times (free between) ----
builds = []
for i in range(6):
    op("FREE", object=R)
    r = op("BUILD", object=R); builds.append(r["build_ms"])
    if i == 0: out["build_first_detail"] = r
out["build_ms_first"] = builds[0]; out["build_ms_median_rest"] = med(builds[1:]); out["build_ms_all"] = builds
out["build_mem_mib"] = r["mem_mib"]
# ---- first fill, then later fills ----
for k in hits: hits[k] = 0
a0 = pc()
r1 = op("FILL", object=R, mode="MESH")
out["first_fill"] = r1
r2 = op("FILL", object=R, mode="MESH", reps=12)
out["later_fills_total_ms"] = r2["total_ms"]; out["later_fills_median_ms"] = med(r2["total_ms"]); out["later_fill_eval_median_ms"] = med(r2["evaluate_ms"]); out["later_fill_extract_median_ms"] = med(r2["extract_ms"])
out["later_fill_detail"] = {k: v for k, v in r2.items() if not k.startswith("total") and not k.startswith("eval") and not k.startswith("extract")}
# scrubbing: frame moves by one each fill
sc_ms = []
for i in range(8):
    rr = op("FILL", object=R, mode="MESH", frame=CUR + 1 + i); sc_ms.append(rr["total_ms"][0])
out["scrub_fill_ms"] = sc_ms; out["scrub_fill_median_ms"] = med(sc_ms)
rb = op("FILL", object=R, mode="BONES", reps=12)
out["bones_only_median_ms"] = med(rb["total_ms"])
out["handlers_during_fills"] = dict(hits)
a = pc(); bpy.context.evaluated_depsgraph_get(); out["main_catchup_after_fills_ms"] = (pc() - a) * 1e3
out["main_info_after_fill"] = {k: v for k, v in r2.items() if k.startswith("main_") or k == "scene_frame_unchanged"}
out["scene_frame_after"] = sc.frame_current
# exactness vs the real playhead evaluation
out["exact_vs_playhead_max_diff"] = dump_and_compare(R, targets, frames, "a") if False else None
op("FILL", object=R, mode="MESH")
cmp1 = dump_and_compare(R, targets, frames, "a")
out["exact_vs_playhead_max_diff"] = cmp1
# ---- fill after a pose edit (unkeyed channel on a keyed bone: location) ----
try:
    bn, moved, attr, idx, delta = pick_effective_edit(rig, targets, keyed)
except Exception as e:  # Rain: the main graph reads its meshes back empty
    bn, moved, attr, idx, delta = keyed[0], 0.0, "location", 1, 0.3; out['pose_edit_pick_error'] = str(e)[:100]
out['pose_edit_bone'] = [bn, moved, attr, idx, delta]
pb = rig.pose.bones[bn]; getattr(pb, attr)[idx] += delta
vl.update()
for k in hits: hits[k] = 0
rs = op("STATUS", object=R)
out["status_after_pose_edit"] = {k: rs.get(k) for k in ("private_fully_evaluated", "private_relations_need_update", "validate")}
rpe = op("FILL", object=R, mode="MESH")
out["fill_after_pose_edit_ms"] = rpe["total_ms"][0]; out["fill_after_pose_edit_rebuilt"] = rpe["rebuilt"]
out["pose_edit_seen_by_cache_max_diff"] = dump_and_compare(R, targets, frames, "b")
getattr(pb, attr)[idx] -= delta; vl.update()
# ---- FRESH: build + fill + free every time (motion path way) ----
rf = op("FRESH", object=R, mode="MESH", reps=6)
out["fresh"] = rf
out["fresh_total_median_ms"] = med(rf["total_ms"][1:]); out["fresh_total_first_ms"] = rf["total_ms"][0]
out["fresh_build_median_ms"] = med(rf["build_ms"][1:]); out["fresh_fill_median_ms"] = med([a + b for a, b in zip(rf["evaluate_ms"][1:], rf["extract_ms"][1:])])
out["fresh_mem_mib"] = med(rf["mem_mib"])
# in-place rebuild cost
rr = [op("REBUILD", object=R, in_place=True)["build_ms"] for i in range(5)]
out["rebuild_in_place_ms"] = rr; out["rebuild_in_place_median_ms"] = med(rr)
rr = [op("REBUILD", object=R, in_place=False)["build_ms"] for i in range(5)]
out["rebuild_from_scratch_ms"] = rr
# ---- subdivision cap on the private copy ----
op("FILL", object=R, mode="MESH")  # make sure state is current, no cap
rc0 = op("FILL", object=R, mode="MESH", reps=8)
out["nocap_median_ms"] = med(rc0["total_ms"]); out["nocap_verts_per_frame"] = rc0["verts_per_frame"]
rc1 = op("FILL", object=R, mode="MESH", subdiv_cap=0, reps=8)
out["cap0_first_ms"] = rc1["total_ms"][0]; out["cap0_median_ms"] = med(rc1["total_ms"][1:]); out["cap0_verts_per_frame"] = rc1["verts_per_frame"]
out["cap0_private_scene"] = {k: rc1.get(k) for k in ("private_scene_simplify", "private_scene_simplify_subsurf")}
out["user_scene_simplify_untouched"] = (sc.render.use_simplify, sc.render.simplify_subdivision)
# truth with simplify on the user's scene (what the Python spike did), compare vertex positions
dc = dump_and_compare(R, targets, frames, "c")  # note: truth here is WITHOUT simplify -> expected to differ in shape
out["cap0_vs_uncapped_truth"] = dc
sc.render.use_simplify = True; sc.render.simplify_subdivision = 0
ts = truth_frames(targets, frames)
base = os.path.join(TMP, "dump_%d_c" % os.getpid()); got = read_dump(base, frames)
out["cap0_vs_simplified_truth_max_diff"] = {f: (float(np.abs(got[f] - ts[f]).max()) if got[f] is not None and got[f].shape == ts[f].shape and len(ts[f]) else "shape") for f in frames}
sc.render.use_simplify = False
# back to no cap, and toggle test
rc2 = op("FILL", object=R, mode="MESH", reps=4)
out["cap_removed_median_ms"] = med(rc2["total_ms"]); out["cap_removed_verts"] = rc2["verts_per_frame"]
# scene edit resets the private scene copy? tag the user scene, then fill with cap again
op("FILL", object=R, mode="MESH", subdiv_cap=0)
sc.render.fps = sc.render.fps + 1; sc.render.fps = sc.render.fps - 1
sc.use_gravity = not sc.use_gravity; sc.use_gravity = not sc.use_gravity
rs = op("STATUS", object=R); out["private_scene_after_user_scene_edit"] = {k: rs.get(k) for k in ("private_scene_simplify", "private_scene_simplify_subsurf")}
rc3 = op("FILL", object=R, mode="MESH", subdiv_cap=0)
out["cap_reapplied_after_scene_edit"] = {k: rc3.get(k) for k in ("private_scene_simplify", "private_scene_simplify_subsurf", "verts_per_frame")}
out["fill_after_scene_edit_with_cap_ms"] = rc3["total_ms"][0]
# memory of the kept cache
out["cache_state"] = {k: rc3.get(k) for k in ("cached_frame_bytes", "triangle_bytes", "frames_cached", "targets")}
save("bench_%s.json" % key, out)
print("BENCH_DONE", key)
