"""Undo probe. Headless:  bforartists -b --factory-startup --python r1_undo.py -- <char> <variant> <out_tag>
Windowed: bforartists --factory-startup --window-geometry 40 40 900 600 --python r1_undo.py -- <char> <variant> <out_tag> win
variant: pose (pose edit then undo) | scene (pose edit + scene frame change in the same step) | adddep (add a dependent mesh, undo removes it)
Mode comes from env: default hooks (free on undo), BFA_GHOST_NO_HOOKS=1 + BFA_GHOST_NO_VALIDATE=1 (nothing), BFA_GHOST_RIDE_UNDO=1 (keep graph)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *

a = args()
key, variant, tag = a[0], a[1], a[2]
windowed = len(a) > 3 and a[3] == "win"
mode = "ride" if os.environ.get("BFA_GHOST_RIDE_UNDO") == "1" else (
    "none" if os.environ.get("BFA_GHOST_NO_HOOKS") == "1" else "free")
out = dict(key=key, variant=variant, mode=mode, windowed=windowed, steps=[])
rig, targets, keyed = load_real(key)
R = rig.name
TN = [t.name for t in targets]


def S(name, **kw):
    kw["step"] = name
    out["steps"].append(kw)
    print("STEP", json.dumps(kw, default=str))
    sys.stdout.flush()


def cur_objs():
    return bpy.data.objects[R], [bpy.data.objects[n] for n in TN if n in bpy.data.objects]


def ctx():
    wm = bpy.context.window_manager
    if windowed and wm.windows:
        return bpy.context.temp_override(window=wm.windows[0])
    import contextlib
    return contextlib.nullcontext()


def settle():
    if not windowed:
        t0 = pc()
        bpy.context.view_layer.update()
        return (pc() - t0) * 1e3
    return None


def pick_bone():
    vl = bpy.context.view_layer
    r, ts = cur_objs()
    def snap():
        vl.update(); d = bpy.context.evaluated_depsgraph_get()
        return np.concatenate([world_verts(o.evaluated_get(d)) for o in ts])
    base = snap()
    for n in keyed:
        pb = r.pose.bones[n]
        for attr, idx, dl in (("location", 1, 0.3), ("rotation_euler", 0, 0.6)):
            v = getattr(pb, attr); old = v[idx]; v[idx] = old + dl
            moved = float(np.abs(snap() - base).max()); v[idx] = old
            if moved > 1e-3:
                vl.update(); return n, attr, idx, dl
    vl.update()
    return None, None, 0, 0.0


state = {}


def s0():
    with ctx():
        r, ts = cur_objs()
        bn = pick_bone(); state["bone"] = bn
        b = op("BUILD", object=R)
        f = op("FILL", object=R, mode="MESH")
        d = compare(dump(R, tag="s0"), truth(ts))
        S("built", bone=bn, build_ms=b.get("build_ms"), fill_ms=f.get("total_ms"), exact=maxdiff(d), ptrs=ptrs(r, ts),
          main_ptr_op=b.get("main_ptr"))
        bpy.ops.ed.undo_push(message="rv base")


def s1():
    with ctx():
        r, ts = cur_objs()
        n, attr, idx, dl = state["bone"]
        v = getattr(r.pose.bones[n], attr); v[idx] = v[idx] + dl
        if variant == "scene":
            bpy.context.scene.frame_current = CUR + 1
        if variant == "adddep":
            src = ts[0]
            ob = bpy.data.objects.new("_rv_new_dep", bpy.data.meshes.new_from_object(src))
            bpy.context.scene.collection.objects.link(ob)
            ob.vertex_groups.new(name="x")
            m = ob.modifiers.new("arm", 'ARMATURE'); m.object = r
        bpy.ops.ed.undo_push(message="rv edit")
        S("edited", settle_ms=settle())


def s2():
    with ctx():
        if variant == "scene":
            bpy.context.scene.frame_current = CUR
            bpy.context.scene.frame_set(CUR)
        r, ts = cur_objs()
        f = op("FILL", object=R, mode="MESH")
        st = op("STATUS", object=R)
        d = compare(dump(R, tag="s2"), truth(ts))
        S("filled_after_edit", fill_ms=f.get("total_ms"), rebuilt=f.get("rebuilt"), targets=st.get("targets"),
          exact=maxdiff(d), ptrs=ptrs(r, ts))
        if variant == "scene":
            bpy.context.scene.frame_current = CUR + 1  # keep the edited scene state for the undo step


def s3():
    with ctx():
        t0 = pc()
        try:
            ret = list(bpy.ops.ed.undo())
        except Exception as e:
            ret = ["EXC " + str(e)[:150]]
        undo_ms = (pc() - t0) * 1e3
        st = settle()
        S("undone", ret=ret, undo_op_ms=undo_ms, settle_ms=st)


def s4():
    with ctx():
        if variant == "scene":
            bpy.context.scene.frame_set(CUR)
        r, ts = cur_objs()
        p = ptrs(r, ts)
        lst = op("STATUS", object="*")
        st = op("STATUS", object=R)
        t0 = pc()
        built = None
        if mode == "free":
            built = op("BUILD", object=R)
        f = op("FILL", object=R, mode="MESH")
        felt = (pc() - t0) * 1e3
        d = compare(dump(R, tag="s4"), truth(ts))
        S("after_undo", ptrs=p, caches_listed=lst.get("caches"), validate_all=lst.get("validate_all"),
          status_validate=st.get("validate"), status_dead=st.get("dead"), ride_count=lst.get("ride_count"),
          ride_ms=lst.get("ride_last_ms"), ride_tagged=lst.get("ride_last_tagged"),
          ride_dropped=lst.get("ride_last_targets_dropped"),
          build_ms=built.get("build_ms") if built else None, fill_ms=f.get("total_ms"), fill_rebuilt=f.get("rebuilt"),
          fill_rebuild_ms=f.get("rebuild_ms"), fill_error=f.get("_error"), targets=f.get("targets"),
          user_felt_ms=felt, exact_vs_truth=maxdiff(d), per_frame=d)
        f2 = op("FILL", object=R, mode="MESH")
        S("second_fill_after_undo", fill_ms=f2.get("total_ms"))


def s5():
    with ctx():
        t0 = pc()
        try:
            ret = list(bpy.ops.ed.redo())
        except Exception as e:
            ret = ["EXC " + str(e)[:150]]
        S("redone", ret=ret, redo_op_ms=(pc() - t0) * 1e3, settle_ms=settle())


def s6():
    with ctx():
        if variant == "scene":
            bpy.context.scene.frame_set(CUR)
        r, ts = cur_objs()
        t0 = pc()
        if mode == "free":
            op("BUILD", object=R)
        f = op("FILL", object=R, mode="MESH")
        felt = (pc() - t0) * 1e3
        d = compare(dump(R, tag="s6"), truth(ts))
        S("after_redo", fill_ms=f.get("total_ms"), rebuilt=f.get("rebuilt"), targets=f.get("targets"), user_felt_ms=felt,
          exact_vs_truth=maxdiff(d), fill_error=f.get("_error"))


def s7():
    # Relations change after the undo: with the graph registered under the dead Main nothing reaches it.
    with ctx():
        r, ts = cur_objs()
        e = bpy.data.objects.new("_rv_unrelated", None); bpy.context.scene.collection.objects.link(e)
        st = op("STATUS", object=R)
        S("relations_tag_after_undo", private_relations_need_update=st.get("private_relations_need_update"),
          validate=st.get("validate"), dead=st.get("dead"))
        f = op("FILL", object=R, mode="MESH")
        d = compare(dump(R, tag="s7"), truth(ts))
        S("fill_after_relations_tag", rebuilt=f.get("rebuilt"), error=f.get("_error"), exact_vs_truth=maxdiff(d))


steps = [s0, s1, s2, s3, s4, s5, s6, s7]


def finish():
    save("r1_undo_%s_%s_%s_%s.json" % (key, variant, mode, "win" if windowed else "bg") if not tag else
         "r1_undo_%s.json" % tag, out)
    print("CASE_DONE"); sys.stdout.flush()


if windowed:
    it = iter(steps)

    def tick():
        try:
            fn = next(it)
        except StopIteration:
            finish()
            with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):
                bpy.ops.wm.quit_blender()
            return None
        try:
            fn()
        except Exception as e:
            import traceback
            S("exception", fn=fn.__name__, err=traceback.format_exc()[-600:])
        return 0.6
    bpy.app.timers.register(tick, first_interval=1.5)

    def watchdog():
        S("watchdog_timeout")
        finish()
        bpy.ops.wm.quit_blender()
    bpy.app.timers.register(watchdog, first_interval=150.0)
else:
    for fn in steps:
        try:
            fn()
        except Exception as e:
            import traceback
            S("exception", fn=fn.__name__, err=traceback.format_exc()[-600:])
    finish()
