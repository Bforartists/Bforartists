"""Review: fill cost and exactness on a real character. Never saves.
Run: bforartists.exe -b --factory-startup --python r_fill.py -- <sky|cartoon|bodymech|rain>"""
import sys, os, gc
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r_common import *
pc = time.perf_counter
key = args()[0]
out = dict(key=key)
out.update(open_char(key))
sc = bpy.context.scene; vl = bpy.context.view_layer
rig = find_rig(); meshes, others = deps_of(rig)
dg = bpy.context.evaluated_depsgraph_get()
targets = [o for o in meshes if o.name in vl.objects and o.visible_get()]
out["rig"] = rig.name; out["bones"] = len(rig.data.bones)
out["dependent_meshes"] = len(meshes); out["dependent_other"] = [(o.name, o.type) for o in others]
out["ghost_targets"] = len(targets)
out["hidden_dependents"] = [o.name for o in meshes if o not in targets]
out["scene_objects"] = len(sc.objects)
out["base_verts"] = sum(len(o.data.vertices) for o in targets)
out["eval_verts"] = sum(len(o.evaluated_get(dg).data.vertices) for o in targets)
out["shape_keys"] = sum(len(o.data.shape_keys.key_blocks) for o in targets if o.data.shape_keys)
out["modifier_types"] = sorted({m.type for o in targets for m in o.modifiers})
# test motion on a fresh action
rig.animation_data_create()
act = bpy.data.actions.new("review_test"); rig.animation_data.action = act
keyed = key_motion(rig); out["keyed_bones"] = len(keyed)
sc.frame_set(CUR)
frames = [CUR + o for o in GHOST_OFFSETS]

def read_all(d):
    return {o.name: world_verts(o.evaluated_get(d)) for o in targets}

truth = {}
for f in frames:
    sc.frame_set(f); truth[f] = read_all(bpy.context.evaluated_depsgraph_get())
sc.frame_set(CUR)
cur_pose = read_all(bpy.context.evaluated_depsgraph_get())
out["ghost_moves_m"] = {f: float(max(np.abs(truth[f][n] - cur_pose[n]).max() for n in cur_pose)) for f in frames}
# unkeyed edit on a keyed channel
fc_bones = keyed
ub = rig.pose.bones[fc_bones[0]]; ub.rotation_euler[0] += 0.3; unkeyed_before = ub.rotation_euler[0]
bpy.context.view_layer.update()

hits = {"pre": [], "post": [], "dg_post": 0}
def h_pre(s, d=None): hits["pre"].append(s.name)
def h_post(s, d=None): hits["post"].append(s.name)
def h_dg(s, d=None): hits["dg_post"] += 1
bpy.app.handlers.frame_change_pre.append(h_pre); bpy.app.handlers.frame_change_post.append(h_post)
bpy.app.handlers.depsgraph_update_post.append(h_dg)

def fingerprint():
    d = bpy.context.evaluated_depsgraph_get()
    fp = dict(frame=sc.frame_current, scenes=sorted(s.name for s in bpy.data.scenes),
              objects=sorted(o.name for o in bpy.data.objects), meshes=len(bpy.data.meshes), actions=sorted(a.name for a in bpy.data.actions),
              pose=round(sum(sum(p.rotation_euler) + sum(p.location) for p in rig.pose.bones), 6),
              eval=round(float(sum(world_verts(o.evaluated_get(d)).sum(dtype=np.float64) for o in targets)), 3))
    return fp
fp0 = fingerprint()

def maxdiff(g):
    return float(max(np.abs(g[f][n] - truth[f][n]).max() if g[f][n].shape == truth[f][n].shape else -1 for f in frames for n in truth[f]))

def run_hidden(link, simplify=False, measure_catchup=True):
    r = {}
    t0 = pc()
    s2 = bpy.data.scenes.new("_ghost_tmp")
    if simplify:
        s2.render.use_simplify = True; s2.render.simplify_subdivision = 0
    for o in link: s2.collection.objects.link(o)
    v2 = s2.view_layers[0]
    g = {}; fs = []
    for f in frames:
        a = pc(); s2.frame_set(f); fs.append((pc() - a) * 1e3)
        g[f] = read_all(v2.depsgraph)
    r["objects_in_hidden_graph"] = sum(1 for i in v2.depsgraph.ids if isinstance(i, bpy.types.Object))
    r["visible_in_hidden"] = sum(1 for o in link if o.visible_get(view_layer=v2))
    bpy.data.scenes.remove(s2)
    r["total_ms"] = (pc() - t0) * 1e3; r["frame_set_ms"] = fs
    if measure_catchup:
        a = pc(); bpy.context.evaluated_depsgraph_get(); r["main_graph_catchup_ms"] = (pc() - a) * 1e3
    return r, g

def run_naive():
    t0 = pc(); g = {}
    for f in frames:
        sc.frame_set(f); g[f] = read_all(bpy.context.evaluated_depsgraph_get())
    sc.frame_set(CUR)
    return dict(total_ms=(pc() - t0) * 1e3), g

link_all = [rig] + meshes + others
link_targets = [rig] + targets
methods = {
    "F2a_all_dependents": lambda: run_hidden(link_all),
    "F2t_rig_plus_visible": lambda: run_hidden(link_targets),
    "F2s_simplify0": lambda: run_hidden(link_targets, simplify=True),
}
res = {}
for name, fn in methods.items():
    runs = []; g = None
    for i in range(6):
        r, g = fn(); runs.append(r); gc.collect()
    rr = dict(per_ghost_ms=med([r["total_ms"] for r in runs[1:]]) / 5, first_run_per_ghost_ms=runs[0]["total_ms"] / 5,
              first_frame_set_ms=med([r["frame_set_ms"][0] for r in runs[1:]]), next_frame_set_ms=med([np.mean(r["frame_set_ms"][1:]) for r in runs[1:]]),
              main_graph_catchup_ms=med([r["main_graph_catchup_ms"] for r in runs[1:]]),
              objects_in_hidden_graph=runs[-1]["objects_in_hidden_graph"], visible_in_hidden=runs[-1]["visible_in_hidden"],
              eval_verts=sum(len(v) for v in g[frames[0]].values()))
    rr["max_vertex_diff_m"] = maxdiff(g) if not name.startswith("F2s") else None
    res[name] = rr; print(name, json.dumps(rr)); sys.stdout.flush()
# baseline: catch-up cost when nothing happened
a = pc(); bpy.context.evaluated_depsgraph_get(); res["main_graph_catchup_baseline_ms"] = (pc() - a) * 1e3
# naive (last: it destroys the unkeyed edit)
fp1 = fingerprint()
runs = []
for i in range(6):
    r, g = run_naive(); runs.append(r)
res["F1_naive"] = dict(per_ghost_ms=med([r["total_ms"] for r in runs[1:]]) / 5, max_vertex_diff_m=maxdiff(g))
out["unkeyed_kept_by_hidden_scene"] = abs(fp1["pose"] - fp0["pose"]) < 1e-6
out["unkeyed_kept_by_naive"] = abs(rig.pose.bones[fc_bones[0]].rotation_euler[0] - unkeyed_before) < 1e-6
out["fingerprint_diff_hidden_methods"] = {k: (fp0[k], fp1[k]) for k in fp0 if fp0[k] != fp1[k]}
out["handler_scenes"] = sorted(set(hits["post"])); out["frame_change_post_calls"] = len(hits["post"])
out["methods"] = res

# ---------------- break tests ----------------
bt = {}
probe = targets[0]
# (1) driver reading the scene frame through a Scene target, and through the driver 'frame' variable
fcs = probe.driver_add("delta_location", 2); d = fcs.driver; d.type = 'SCRIPTED'
v = d.variables.new(); v.name = "sf"; v.type = 'SINGLE_PROP'; v.targets[0].id_type = 'SCENE'; v.targets[0].id = sc; v.targets[0].data_path = "frame_current"
d.expression = "sf*0.01"
fcs2 = probe.driver_add("delta_location", 0); fcs2.driver.type = 'SCRIPTED'; fcs2.driver.expression = "frame*0.01"
bpy.context.view_layer.update()
truth_b = {}
for f in frames:
    sc.frame_set(f); truth_b[f] = world_verts(probe.evaluated_get(bpy.context.evaluated_depsgraph_get()))
sc.frame_set(CUR)
s2 = bpy.data.scenes.new("_ghost_tmp")
for o in link_targets: s2.collection.objects.link(o)
diffs = []
for f in frames:
    s2.frame_set(f); diffs.append(float(np.abs(world_verts(probe.evaluated_get(s2.view_layers[0].depsgraph)) - truth_b[f]).max()))
bt["driver_scene_frame_current_and_frame_var_max_diff_m"] = diffs
bt["driver_expected_error_if_scene_var_reads_user_scene_m"] = [abs(f - CUR) * 0.01 for f in frames]
bpy.data.scenes.remove(s2)
probe.driver_remove("delta_location", 2)
s2 = bpy.data.scenes.new("_ghost_tmp")
for o in link_targets: s2.collection.objects.link(o)
diffs = []
for f in frames:
    sc.frame_set(f); tb = world_verts(probe.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    s2.frame_set(f); diffs.append(float(np.abs(world_verts(probe.evaluated_get(s2.view_layers[0].depsgraph)) - tb).max()))
sc.frame_set(CUR)
bt["driver_frame_var_only_max_diff_m"] = diffs
bpy.data.scenes.remove(s2)
probe.driver_remove("delta_location", 0)
# (2) visibility: an object hidden in the user's view layer is visible (and evaluated, ghosted) in the hidden scene
hid = targets[-1]; hid.hide_set(True)
s2 = bpy.data.scenes.new("_ghost_tmp")
for o in link_targets: s2.collection.objects.link(o)
s2.frame_set(frames[0])
bt["hidden_in_view_layer_but_visible_in_hidden_scene"] = hid.visible_get(view_layer=s2.view_layers[0])
bpy.data.scenes.remove(s2); hid.hide_set(False)
# (3) object hidden through a collection (exclude / hide in viewport) linked directly into the hidden scene
col = bpy.data.collections.new("_review_hidden_col"); sc.collection.children.link(col)
extra = bpy.data.objects.new("_review_extra", targets[0].data); col.objects.link(extra)
col.hide_viewport = True
s2 = bpy.data.scenes.new("_ghost_tmp"); s2.collection.objects.link(extra)
bt["collection_hidden_object_visible_in_hidden_scene"] = extra.visible_get(view_layer=s2.view_layers[0])
bpy.data.scenes.remove(s2)
out["break_tests"] = bt
print("RESULT", json.dumps(out, indent=1, default=str))
json.dump(out, open(os.path.join(HERE, "r_fill_%s.json" % key), "w"), indent=1, default=str)
