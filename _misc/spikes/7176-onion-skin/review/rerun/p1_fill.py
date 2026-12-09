"""F1 / F2 fill timing. Run: bforartists.exe -b --factory-startup --python p1_fill.py -- <size S|M|L> <method>
methods: F1 (frame_set on real scene), F2a (hidden scene, same objects linked), F2b (hidden scene, copied objects),
         F2arm (hidden scene, armature only), F2bcage (copies, subsurf disabled on the copy)"""
import sys, os, time, gc
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
size, method = args()[:2]
rig, ch = load_size(size)
sc = bpy.context.scene
sc.frame_set(CUR_FRAME)
frames = [CUR_FRAME + o for o in GHOST_OFFSETS]
pc = time.perf_counter
hits = {"frame_change_pre": [], "frame_change_post": [], "depsgraph_update_post": 0, "depsgraph_update_pre": 0}
def h_pre(s, dg=None): hits["frame_change_pre"].append(s.name)
def h_post(s, dg=None): hits["frame_change_post"].append(s.name)
def h_dpost(s, dg=None): hits["depsgraph_update_post"] += 1
def h_dpre(s, dg=None): hits["depsgraph_update_pre"] += 1
bpy.app.handlers.frame_change_pre.append(h_pre); bpy.app.handlers.frame_change_post.append(h_post)
bpy.app.handlers.depsgraph_update_post.append(h_dpost); bpy.app.handlers.depsgraph_update_pre.append(h_dpre)

truth = []
for f in frames:
    sc.frame_set(f); truth.append(read_world_mesh(ch.evaluated_get(bpy.context.evaluated_depsgraph_get()))[0].copy())
sc.frame_set(CUR_FRAME)
last_ghosts = []
# unkeyed edit on a keyed channel at the current frame (what a user mid-pose has)
pb = rig.pose.bones["hand_ik.L"]
pb.location[1] += 0.3
unkeyed_before = pb.location[1]
fp_before = fingerprint()
ws0, pk0 = mem()
tris_ms = None
results = []   # one dict per run
for run in range(6):
    r = {}
    if method == "F1":
        t0 = pc(); tf = tr = 0.0
        for f in frames:
            a = pc(); sc.frame_set(f); b = pc()
            co, _ = read_world_mesh(ch.evaluated_get(bpy.context.evaluated_depsgraph_get())); last_ghosts.append(co) if run == 5 else None
            c = pc(); tf += b - a; tr += c - b
        a = pc(); sc.frame_set(CUR_FRAME); r["restore_ms"] = (pc() - a) * 1e3
        r["total_ms"] = (pc() - t0) * 1e3; r["frame_set_ms"] = tf * 1e3; r["read_ms"] = tr * 1e3
    else:
        t0 = pc()
        sc2 = bpy.data.scenes.new("_ghost_tmp")
        made = []
        if method == "F2a":
            sc2.collection.objects.link(rig); sc2.collection.objects.link(ch); r_ = rig; c_ = ch
        elif method == "F2arm":
            sc2.collection.objects.link(rig); r_ = rig; c_ = None
        else:
            r_ = rig.copy(); c_ = ch.copy(); made = [r_, c_]
            # repoint modifier and driver targets from the original rig to the copy
            for m in c_.modifiers:
                if m.type == 'ARMATURE': m.object = r_
            nrep = 0
            if r_.animation_data:
                for d in r_.animation_data.drivers:
                    for v in d.driver.variables:
                        for t in v.targets:
                            if t.id == rig: t.id = r_; nrep += 1
            r["driver_targets_repointed"] = nrep
            if method == "F2bcage":
                for m in c_.modifiers:
                    if m.type == 'SUBSURF': m.show_viewport = False
            sc2.collection.objects.link(r_); sc2.collection.objects.link(c_)
        vl2 = sc2.view_layers[0]
        t1 = pc()
        r["create_link_ms"] = (t1 - t0) * 1e3
        ft = []; rt = []
        for f in frames:
            a = pc(); sc2.frame_set(f); b = pc()
            if c_ is not None:
                co, _ = read_world_mesh(c_.evaluated_get(vl2.depsgraph)); last_ghosts.append(co) if run == 5 else None
            else:
                _ = r_.evaluated_get(vl2.depsgraph).pose.bones[0].matrix
            c = pc(); ft.append((b - a) * 1e3); rt.append((c - b) * 1e3)
        r["frame_set_ms_each"] = ft; r["read_ms_each"] = rt
        t2 = pc()
        bpy.data.scenes.remove(sc2)
        for o in made: bpy.data.objects.remove(o)
        t3 = pc()
        r["remove_ms"] = (t3 - t2) * 1e3; r["total_ms"] = (t3 - t0) * 1e3
        r["ids_in_graph"] = None
    results.append(r)
    gc.collect()
ws1, pk1 = mem()
# tris once
a = pc(); co, idx = read_world_mesh(ch.evaluated_get(bpy.context.evaluated_depsgraph_get()), True); tris_ms = (pc() - a) * 1e3
fp_after = fingerprint()
diff = fp_diff(fp_before, fp_after)
# one-ghost fresh scene fill (for 'one key changed' case)
single = None
if method.startswith("F2") and method != "F2arm":
    ts = []
    for _ in range(5):
        a = pc(); s3 = bpy.data.scenes.new("_g1"); s3.collection.objects.link(rig); s3.collection.objects.link(ch)
        s3.frame_set(frames[0]); read_world_mesh(ch.evaluated_get(s3.view_layers[0].depsgraph))
        bpy.data.scenes.remove(s3); ts.append((pc() - a) * 1e3)
    single = dict(first=ts[0], median_rest=med(ts[1:])) if method == "F2a" else None
if method != "F2arm":
    cage_diff = [float(np.abs(g - t).max()) if g.shape == t.shape else None for g, t in zip(last_ghosts, truth)]
else: cage_diff = None
out = dict(max_abs_diff_vs_real_frame_set=cage_diff, size=size, method=method, verts=len(co), tris=len(idx), runs=len(results),
           first_run=results[0], median_total_ms=med([r["total_ms"] for r in results[1:]]),
           per_ghost_ms_median=med([r["total_ms"] for r in results[1:]]) / 5,
           first_run_per_ghost_ms=results[0]["total_ms"] / 5,
           all_runs_total_ms=[r["total_ms"] for r in results],
           ws_before_mb=ws0, ws_after_mb=ws1, peak_before_mb=pk0, peak_after_mb=pk1,
           peak_extra_mb=pk1 - ws0, tris_read_ms=tris_ms,
           hits_counts=dict(frame_change_pre=len(hits["frame_change_pre"]), frame_change_post=len(hits["frame_change_post"]),
                            by_scene=sorted(set(hits["frame_change_post"])), depsgraph_update_post=hits["depsgraph_update_post"], depsgraph_update_pre=hits["depsgraph_update_pre"]),
           unkeyed_before=unkeyed_before, unkeyed_after=rig.pose.bones["hand_ik.L"].location[1],
           fingerprint_diff=[(k, str(a)[:200], str(b)[:200]) for k, a, b in diff], single_fresh_ghost_ms=single)
if method.startswith("F2"):
    for k in ("create_link_ms", "remove_ms"):
        out["median_" + k] = med([r[k] for r in results[1:]])
    out["median_first_frame_set_ms"] = med([r["frame_set_ms_each"][0] for r in results[1:]])
    out["median_next_frame_set_ms"] = med([np.mean(r["frame_set_ms_each"][1:]) for r in results[1:]])
    out["median_read_ms_each"] = med([np.mean(r["read_ms_each"]) for r in results[1:]])
    out["first_run_first_frame_set_ms"] = results[0]["frame_set_ms_each"][0]
else:
    out["median_frame_set_ms_each"] = med([r["frame_set_ms"] for r in results[1:]]) / 5
    out["median_read_ms_each"] = med([r["read_ms"] for r in results[1:]]) / 5
save_result("p1_%s_%s" % (method, size), out)
print(json.dumps({k: v for k, v in out.items() if k != "first_run"}, indent=1, default=str))
