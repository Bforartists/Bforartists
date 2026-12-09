"""Interleaved comparison on one character, same process, same moment: native kept-alive graph vs
playhead vs hidden scene vs build-fill-free. Evaluation only (no Python vertex copy).
Run: bforartists.exe -b --factory-startup --python n3_compare.py -- <sky|cartoon|bodymech|rain> [rounds]"""
import sys, os, gc
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
key = args()[0]; rounds = int(args()[1]) if len(args()) > 1 else 8
rig, targets, keyed = load_real(key)
sc = bpy.context.scene; vl = bpy.context.view_layer; R = rig.name
frames = [CUR + o for o in GHOST_OFFSETS]
link = [rig] + targets
def touch(d):
    # Reading the evaluated mesh forces work a delayed Subdivision wrapper still owes in background mode,
    # like the Python spike's vertex read does. Native fills pay it in their extract step.
    for o in targets:
        len(o.evaluated_get(d).data.vertices)
def t_playhead():
    a = pc()
    for f in frames:
        sc.frame_set(f); touch(bpy.context.evaluated_depsgraph_get())
    sc.frame_set(CUR)
    return (pc() - a) * 1e3
def t_hidden(simplify=False):
    a = pc()
    s2 = bpy.data.scenes.new("_ghost_tmp")
    if simplify:
        s2.render.use_simplify = True; s2.render.simplify_subdivision = 0
    for o in link: s2.collection.objects.link(o)
    for f in frames:
        s2.frame_set(f); touch(s2.view_layers[0].depsgraph)
    bpy.data.scenes.remove(s2)
    t = (pc() - a) * 1e3
    return t
res = {k: [] for k in ["native_toggle_uncapped", "native_toggle_capped", "native_alive", "native_alive_cap0", "native_bones", "native_bones_graph", "native_bones_graph_fresh", "native_fresh", "native_fresh_build", "playhead", "hidden", "hidden_simplify0", "hidden_main_catchup", "playhead_main_catchup"]}
op("BUILD", object=R)
op("BUILD", object=R, armature_only=True)
op("FILL", object=R, mode="BOTH", subdiv_cap=-1)
op("FILL", object=R, mode="BONES", armature_only=True)
bpy.context.evaluated_depsgraph_get()
for rd in range(rounds):
    gc.collect()
    # two fills in a row, keep the second: steady state (the first one after a cap toggle re-evaluates modifiers)
    r = op("FILL", object=R, mode="MESH", subdiv_cap=-1, reps=2); res["native_alive"].append(r["total_ms"][1]); res["native_toggle_uncapped"].append(r["total_ms"][0])
    r = op("FILL", object=R, mode="MESH", subdiv_cap=0, reps=2); res["native_alive_cap0"].append(r["total_ms"][1]); res["native_toggle_capped"].append(r["total_ms"][0])
    r = op("FILL", object=R, mode="BONES", subdiv_cap=-1); res["native_bones"].append(r["total_ms"][0])
    r = op("FILL", object=R, mode="BONES", armature_only=True); res["native_bones_graph"].append(r["total_ms"][0])
    r = op("FRESH", object=R, mode="BONES", armature_only=True); res["native_bones_graph_fresh"].append(r["total_ms"][0])
    r = op("FRESH", object=R, mode="MESH"); res["native_fresh"].append(r["total_ms"][0]); res["native_fresh_build"].append(r["build_ms"][0])
    res["playhead"].append(t_playhead())
    a = pc(); bpy.context.evaluated_depsgraph_get(); res["playhead_main_catchup"].append((pc() - a) * 1e3)
    res["hidden"].append(t_hidden())
    a = pc(); bpy.context.evaluated_depsgraph_get(); res["hidden_main_catchup"].append((pc() - a) * 1e3)
    res["hidden_simplify0"].append(t_hidden(True))
    bpy.context.evaluated_depsgraph_get()
out = dict(key=key, rounds=rounds, per_5_ghosts_ms_median={k: med(v[1:]) for k, v in res.items()}, per_5_ghosts_ms_min={k: float(min(v[1:])) for k, v in res.items()}, raw=res)
out["per_ghost_ms_median"] = {k: v / 5 for k, v in out["per_5_ghosts_ms_median"].items() if "catchup" not in k and "build" not in k}
# session disturbance: handlers during one fill by each method
hits = dict(pre=0, post=0, dg_pre=0, dg_post=0)
def h1(s, d=None): hits["pre"] += 1
def h2(s, d=None): hits["post"] += 1
def h3(s, d=None): hits["dg_pre"] += 1
def h4(s, d=None): hits["dg_post"] += 1
bpy.app.handlers.frame_change_pre.append(h1); bpy.app.handlers.frame_change_post.append(h2)
bpy.app.handlers.depsgraph_update_pre.append(h3); bpy.app.handlers.depsgraph_update_post.append(h4)
def count(fn):
    for k in hits: hits[k] = 0
    fn(); bpy.context.evaluated_depsgraph_get()
    return dict(hits)
out["handlers_native"] = count(lambda: op("FILL", object=R, mode="MESH"))
out["handlers_playhead"] = count(t_playhead)
out["handlers_hidden"] = count(t_hidden)
save("b2_compare_%s%s.json" % (key, "_clear" if os.environ.get("BFA_GHOST_CLEAR_RECALC") else ""), out)
print("COMPARE_DONE", key, json.dumps(out["per_ghost_ms_median"]))

