"""Lifetime / correctness cases for the kept-alive graph. One case per process (some cases may crash).
Run: bforartists.exe -b --factory-startup --python n2_lifetime.py -- <char> <case>
Env: BFA_GHOST_NO_HOOKS=1 / BFA_GHOST_NO_VALIDATE=1 switch off a safety measure to show what it prevents."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n_common import *
key, case = args()[0], args()[1]
out = dict(key=key, case=case, hooks_off=os.environ.get("BFA_GHOST_NO_HOOKS") == "1", validate_off=os.environ.get("BFA_GHOST_NO_VALIDATE") == "1")
info, rig, targets, keyed = load_real(key)
sc = bpy.context.scene; vl = bpy.context.view_layer
frames = [CUR + o for o in GHOST_OFFSETS]; R = rig.name
steps = []
def step(name, **kw):
    kw["step"] = name; steps.append(kw); print("STEP", json.dumps(kw, default=str)); sys.stdout.flush()
def done():
    out["steps"] = steps
    save("life_%s_%s%s%s.json" % (key, case, "_nohooks" if out["hooks_off"] else "", "_noval" if out["validate_off"] else ""), out)
    print("CASE_DONE", case); sys.stdout.flush()
def alive(o):
    try:
        o.name; return True
    except ReferenceError:
        return False
def fill_cmp(tag, scene=None, **kw):
    r = op("FILL", object=R, mode="MESH", **kw)
    d = dump_and_compare(R, [t for t in targets if alive(t)], frames, tag, scene)
    return r, d
def snapshot(tag):
    op("FILL", object=R, mode="MESH")
    base = os.path.join(TMP, "snap_%d_%s" % (os.getpid(), tag)); op("DUMP", object=R, filepath=base)
    return read_dump(base, frames)
def maxdiff(a, b):
    return max(float(np.abs(a[f] - b[f]).max()) if a[f].shape == b[f].shape else 1e9 for f in frames)

op("BUILD", object=R)
before = snapshot("before")
r0, d0 = fill_cmp("0")
step("baseline", exact_max_diff=max(v for v in d0.values() if isinstance(v, float)))

if case == "key_edit":
    pb = rig.pose.bones[keyed[0]]; pb.rotation_euler[0] += 0.3; pb.keyframe_insert("rotation_euler", index=0, frame=30)
    st = op("STATUS", object=R)
    step("after_key_edit_status", private_fully_evaluated=st["private_fully_evaluated"], validate=st["validate"], relations_need_update=st["private_relations_need_update"])
    r, d = fill_cmp("1"); after = snapshot("after")
    step("fill_after_key_edit", rebuilt=r["rebuilt"], exact_max_diff=d, changed_vs_before=maxdiff(before, after))
elif case == "pose_edit":
    bn, moved = pick_effective_bone(rig, targets, keyed); step("picked_bone", bone=bn, moves_mesh_by=moved)
    pb = rig.pose.bones[bn]; pb.location[1] += 0.3
    st = op("STATUS", object=R)
    step("status", private_fully_evaluated=st["private_fully_evaluated"])
    r, d = fill_cmp("1"); after = snapshot("after")
    step("fill_after_pose_edit", rebuilt=r["rebuilt"], exact_max_diff=d, changed_vs_before=maxdiff(before, after))
elif case == "time_tag":
    # does a playhead move alone make the cache look stale?
    op("FILL", object=R, mode="MESH")
    st0 = op("STATUS", object=R)
    sc.frame_set(CUR + 3)
    st1 = op("STATUS", object=R)
    step("fully_evaluated_before_after_playhead_move", before=st0["private_fully_evaluated"], after=st1["private_fully_evaluated"])
elif case == "modifier_edit":
    t = [o for o in targets if any(m.type == 'ARMATURE' for m in o.modifiers)][0]
    m = [m for m in t.modifiers if m.type == 'ARMATURE'][0]
    m.use_vertex_groups = not m.use_vertex_groups
    st = op("STATUS", object=R); step("status", private_fully_evaluated=st["private_fully_evaluated"], relations_need_update=st["private_relations_need_update"])
    r, d = fill_cmp("1"); after = snapshot("after")
    step("fill_after_modifier_setting", rebuilt=r["rebuilt"], exact_max_diff=d, changed_vs_before=maxdiff(before, after))
elif case == "constraint_add":
    pb = rig.pose.bones[keyed[0]]; c = pb.constraints.new('LIMIT_ROTATION'); c.use_limit_x = True; c.max_x = 0.0; c.min_x = 0.0
    st = op("STATUS", object=R); step("status", private_relations_need_update=st["private_relations_need_update"], main_relations_need_update=st.get("main_graph_relations_need_update"), validate=st["validate"])
    r, d = fill_cmp("1"); after = snapshot("after")
    step("fill_after_constraint_added", rebuilt=r["rebuilt"], rebuild_ms=r["rebuild_ms"], exact_max_diff=d, changed_vs_before=maxdiff(before, after), graphs_built=r["graphs_built"], rebuilds_in_place=r["rebuilds_in_place"])
elif case == "constraint_add_target":
    # a constraint whose target is another object: changes relations in a way that needs the target in the graph
    tgt = bpy.data.objects.new("_ghost_tgt", None); sc.collection.objects.link(tgt)
    tgt.location = (0.3, 0, 0); vl.update()
    pb = rig.pose.bones[keyed[0]]; c = pb.constraints.new('COPY_LOCATION'); c.target = tgt
    st = op("STATUS", object=R); step("status", private_relations_need_update=st["private_relations_need_update"])
    r, d = fill_cmp("1"); after = snapshot("after")
    step("fill_after", rebuilt=r["rebuilt"], exact_max_diff=d, changed_vs_before=maxdiff(before, after))
    tgt.location = (0.6, 0, 0)
    r, d = fill_cmp("2"); after2 = snapshot("after2")
    step("fill_after_target_moved", rebuilt=r["rebuilt"], exact_max_diff=d, changed_vs_before=maxdiff(after, after2))
elif case == "constraint_noguard":
    pb = rig.pose.bones[keyed[0]]; c = pb.constraints.new('LIMIT_ROTATION'); c.use_limit_x = True; c.max_x = 0.0; c.min_x = 0.0
    st = op("STATUS", object=R); step("status", private_relations_need_update=st["private_relations_need_update"])
    sys.stdout.flush()
    r = op("FILL", object=R, mode="MESH", no_rebuild_guard=True)
    step("fill_without_rebuild", rebuilt=r["rebuilt"], total_ms=r["total_ms"])
    d = dump_and_compare(R, targets, frames, "1")
    step("compare_to_truth", exact_max_diff=d)
elif case == "modifier_add":
    t = targets[0]
    m = t.modifiers.new("ghost_subsurf", 'SUBSURF'); m.levels = 1
    st = op("STATUS", object=R); step("status", private_relations_need_update=st["private_relations_need_update"], private_fully_evaluated=st["private_fully_evaluated"])
    r, d = fill_cmp("1"); after = snapshot("after")
    step("fill_after_modifier_added", rebuilt=r["rebuilt"], exact_max_diff=d, verts_per_frame=r["verts_per_frame"])
elif case == "new_dependent":
    t0 = targets[0]
    ob = bpy.data.objects.new("_ghost_new_dep", bpy.data.meshes.new_from_object(t0)); sc.collection.objects.link(ob)
    ob.vertex_groups.new(name="x")
    m = ob.modifiers.new("arm", 'ARMATURE'); m.object = rig
    st = op("STATUS", object=R); step("status_after_new_dependent", targets=st["targets"], relations_need_update=st["private_relations_need_update"])
    r = op("FILL", object=R, mode="MESH"); step("fill", rebuilt=r["rebuilt"], targets=r["targets"], collect_ms=r.get("last_collect_ms"))
elif case == "unrelated_object":
    e = bpy.data.objects.new("_unrelated", None); sc.collection.objects.link(e)
    st = op("STATUS", object=R); step("status_after_adding_unrelated_empty", relations_need_update=st["private_relations_need_update"], validate=st["validate"], main_relations_need_update=st.get("main_graph_relations_need_update"))
    r = op("FILL", object=R, mode="MESH"); step("fill", rebuilt=r["rebuilt"], rebuild_ms=r["rebuild_ms"])
    e.location.x = 1.0
    st = op("STATUS", object=R); step("status_after_moving_unrelated_empty", relations_need_update=st["private_relations_need_update"], fully_evaluated=st["private_fully_evaluated"])
    sc.frame_set(CUR + 1)
    st = op("STATUS", object=R); step("status_after_playhead_move", relations_need_update=st["private_relations_need_update"], fully_evaluated=st["private_fully_evaluated"])
elif case == "hide_target":
    vl.update()
    t = targets[0]; t.hide_set(True)
    st = op("STATUS", object=R); step("status_after_hide", validate=st["validate"], relations_need_update=st["private_relations_need_update"], fully_evaluated=st["private_fully_evaluated"])
    r = op("FILL", object=R, mode="MESH"); step("fill_with_hidden_target", rebuilt=r["rebuilt"], hidden_skipped=r["hidden_skipped"], verts=r["verts_per_frame"])
    t.hide_set(False)
    r = op("FILL", object=R, mode="MESH"); step("fill_after_unhide", rebuilt=r["rebuilt"], verts=r["verts_per_frame"])
    t.hide_viewport = True
    st = op("STATUS", object=R); step("status_after_hide_viewport", validate=st["validate"], relations_need_update=st["private_relations_need_update"])
    r = op("FILL", object=R, mode="MESH"); step("fill_hide_viewport", rebuilt=r["rebuilt"], hidden_skipped=r["hidden_skipped"], verts=r["verts_per_frame"])
elif case == "modifier_add_object_ref":
    t = targets[0]
    cage = bpy.data.objects.new("_ghost_cage", None); sc.collection.objects.link(cage)
    m = t.modifiers.new("ghost_displace", 'DISPLACE'); m.strength = 0.0
    st = op("STATUS", object=R); step("status", private_relations_need_update=st["private_relations_need_update"])
    r, d = fill_cmp("1")
    step("fill", rebuilt=r["rebuilt"], exact_max_diff=d)
elif case == "delete_mesh":
    victim = targets[-1]; nm = victim.name; remaining = [t for t in targets if t != victim]
    bpy.data.objects.remove(victim)
    st = op("STATUS", object=R); step("status_after_delete", validate=st["validate"], private_relations_need_update=st["private_relations_need_update"], targets=st["targets"])
    r = op("FILL", object=R, mode="MESH")
    d = dump_and_compare(R, remaining, frames, "1")
    step("fill_after_delete", rebuilt=r["rebuilt"], targets=r["targets"], exact_max_diff=d)
elif case == "delete_armature":
    bpy.data.objects.remove(rig)
    st = op("STATUS", object="*")  # no object: lists caches
    step("status_no_armature", **{k: st[k] for k in st if k in ("caches", "validate_all")})
    r = op("FILL", object=R)
    step("fill_object_gone", ret=r.get("_ret"), error=r.get("_error"))
    st = op("STATUS", object="*"); step("status_after", caches=st.get("caches"))
elif case == "delete_scene":
    other = bpy.data.scenes.new("other")
    wm = bpy.context.window_manager
    step("windows", n=len(wm.windows))
    if len(wm.windows):
        wm.windows[0].scene = other
    step("scene_now", scene=bpy.context.scene.name)
    st = op("STATUS", object=R); step("status_after_scene_switch", validate=st.get("validate"), caches=st.get("caches_after"), ret=st.get("_ret"))
    try:
        r, d = fill_cmp("1", scene=sc); step("fill_while_other_scene_active", rebuilt=r.get("rebuilt"), exact_max_diff=d)
    except Exception as e:
        step("fill_while_other_scene_active_error", err=str(e)[:200])
    bpy.data.scenes.remove(sc)
    st = op("STATUS", object=R); step("status_after_scene_removed", validate=st.get("validate"), dead=st.get("dead"), ret=st.get("_ret"))
    st = op("STATUS", object="*"); step("status_listing", caches=st.get("caches"))
elif case == "undo":
    bpy.ops.ed.undo_push(message="before")
    pb = rig.pose.bones[keyed[0]]; pb.location[1] += 0.05
    bpy.ops.ed.undo_push(message="edit")
    st = op("STATUS", object=R); step("status_before_undo", caches=1, validate=st["validate"])
    sys.stdout.flush()
    try:
        r = bpy.ops.ed.undo(); step("undo_ret", ret=list(r))
    except Exception as e:
        step("undo_error", err=str(e)[:200])
    st = op("STATUS", object="*"); step("status_after_undo", caches=st.get("caches"))
    rig2 = bpy.data.objects.get(R)
    if rig2 is not None:
        step("rebuild_after_undo", **{k: op("BUILD", object=R).get(k) for k in ("build_ms", "graphs_built")})
        t2 = [bpy.data.objects[t.name] for t in targets]
        r = op("FILL", object=R, mode="MESH")
        d = dump_and_compare(R, t2, frames, "1")
        step("fill_after_undo", exact_max_diff=d)
        try:
            bpy.ops.ed.redo(); st = op("STATUS", object="*"); step("status_after_redo", caches=st.get("caches"))
        except Exception as e:
            step("redo_error", err=str(e)[:200])
elif case == "undo_pose_with_cache":
    # a real pose edit via an undoable operator, then undo, with the cache alive each time
    bpy.ops.ed.undo_push(message="a")
    for i in range(5):
        pb = rig.pose.bones[keyed[0]]; pb.location[1] += 0.01
        bpy.ops.ed.undo_push(message="e%d" % i)
        op("FILL", object=R, mode="MESH")
    for i in range(3):
        bpy.ops.ed.undo(); st = op("STATUS", object="*"); step("undo_%d" % i, caches=st.get("caches"))
        rig2 = bpy.data.objects[R]
        op("BUILD", object=R); op("FILL", object=bpy.data.objects[R].name, mode="MESH")
    step("done")
elif case == "load_file":
    path = os.path.join(SPIKE, "char_S.blend")
    bpy.ops.wm.open_mainfile(filepath=path)
    st = op("STATUS", object="*"); step("status_after_load", caches=st.get("caches"))
    st = op("BUILD", object="rig"); step("build_new_file", build_ms=st.get("build_ms"), graphs_built=st.get("graphs_built"))
    r = op("FILL", object="rig", mode="MESH", frame=10); step("fill_new_file", ms=r["total_ms"], verts=r["verts_per_frame"])
elif case == "new_file":
    bpy.ops.wm.read_homefile(use_factory_startup=True)
    st = op("STATUS", object="*"); step("status_after_new", caches=st.get("caches"))
elif case == "scene_frame_driver":
    t = targets[0]
    fc = t.driver_add("delta_location", 2); d = fc.driver; d.type = 'SCRIPTED'
    v = d.variables.new(); v.name = "sf"; v.type = 'SINGLE_PROP'; v.targets[0].id_type = 'SCENE'; v.targets[0].id = sc; v.targets[0].data_path = "frame_current"
    d.expression = "sf*0.01"
    fc2 = t.driver_add("delta_location", 0); fc2.driver.type = 'SCRIPTED'; fc2.driver.expression = "frame*0.01"
    vl.update()
    r = op("BUILD", object=R)  # rebuild (relations changed)
    r, dd = fill_cmp("1")
    step("scene_frame_driver_and_frame_var_vs_playhead", exact_max_diff=dd, rebuilt=r["rebuilt"])
elif case == "exit_alive":
    step("exiting_with_cache_alive")
elif case == "churn":
    st = op("STATUS", object=R); m0 = st["mem_in_use_mib"]
    pb = rig.pose.bones[keyed[0]]; ms = []
    for i in range(300):
        pb.location[1] = 0.001 * (i % 7); a = pc()
        r = op("FILL", object=R, mode="BOTH"); ms.append(r["total_ms"][0])
    st = op("STATUS", object=R)
    step("churn_300_fills_with_edits", mem_before_mib=m0, mem_after_mib=st["mem_in_use_mib"], fill_ms_first10=ms[:10], fill_ms_last10=ms[-10:], graphs_built=st["graphs_built"], rebuilds=st["rebuilds_in_place"])
    for i in range(100):
        op("REBUILD", object=R, in_place=True)
    st = op("STATUS", object=R); step("100_in_place_rebuilds", mem_after_mib=st["mem_in_use_mib"])
    for i in range(50):
        op("FREE", object=R); op("BUILD", object=R); op("FILL", object=R, mode="MESH")
    st = op("STATUS", object=R); step("50_free_build_fill", mem_after_mib=st["mem_in_use_mib"])
done()
