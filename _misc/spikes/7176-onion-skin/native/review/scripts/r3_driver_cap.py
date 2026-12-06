"""Scene-frame driver cause + subdivision cap after a copy-on-eval flush.
Run: bforartists -b --factory-startup --python r3_driver_cap.py -- <char> <case>   (env BFA_GHOST_DEBUG_FRAMES=1)
case: driver | cap_flush | cap_scene (env BFA_GHOST_CAP_SCENE=1 too)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *

key, case = args()[0], args()[1]
rig, targets, keyed = load_real(key)
R = rig.name
sc = bpy.context.scene
vl = bpy.context.view_layer
out = dict(key=key, case=case, steps=[])


def S(name, **kw):
    kw["step"] = name
    out["steps"].append(kw)
    print("STEP", json.dumps(kw, default=str)); sys.stdout.flush()


def fdbg(r):
    return {k: r.get(k) for k in ("total_ms", "rebuilt", "verts_per_frame", "dbg_scene_cfra", "dbg_scene_simplify",
                                  "dbg_verts", "dbg_eval_ms", "dbg_driver_scene", "dbg_driver_scene_cfra", "_error")}


if case == "driver":
    t = targets[0]
    fc = t.driver_add("delta_location", 2); d = fc.driver; d.type = 'SCRIPTED'
    v = d.variables.new(); v.name = "sf"; v.type = 'SINGLE_PROP'
    v.targets[0].id_type = 'SCENE'; v.targets[0].id = sc; v.targets[0].data_path = "frame_current"
    d.expression = "sf*0.01"
    vl.update()
    op("BUILD", object=R)
    r = op("FILL", object=R, mode="MESH")
    got = dump(R, tag="drv"); tr = truth(targets)
    S("fill1_after_build", **fdbg(r), exact=compare(got, tr))
    r = op("FILL", object=R, mode="MESH")
    got = dump(R, tag="drv2"); tr = truth(targets)
    S("fill2_same_frames", **fdbg(r), exact=compare(got, tr))
    # Ghost frames in another order and a second time, after the user moved the playhead.
    sc.frame_set(CUR + 7)
    r = op("FILL", object=R, mode="MESH", frame=CUR)
    S("fill3_user_frame_moved_to_%d" % (CUR + 7), **fdbg(r))
    sc.frame_set(CUR)
    # A context-property driver (active scene) instead of an ID target.
    fc2 = t.driver_add("delta_location", 0); d2 = fc2.driver; d2.type = 'SCRIPTED'
    v2 = d2.variables.new(); v2.name = "cf"; v2.type = 'CONTEXT_PROP'
    v2.targets[0].context_property = 'ACTIVE_SCENE'; v2.targets[0].data_path = "frame_current"
    d2.expression = "cf*0.01"
    vl.update()
    r = op("FILL", object=R, mode="MESH")
    got = dump(R, tag="drv3"); tr = truth(targets)
    S("fill4_context_prop_driver_added", **fdbg(r), exact=compare(got, tr))

elif case in ("cap_flush", "cap_scene"):
    op("BUILD", object=R)
    r = op("FILL", object=R, mode="MESH")
    S("uncapped", **fdbg(r))
    r = op("FILL", object=R, mode="MESH", subdiv_cap=0)
    S("capped_1", **fdbg(r))
    r = op("FILL", object=R, mode="MESH", subdiv_cap=0)
    S("capped_2", **fdbg(r))
    # Edit the original target object: this re-copies its evaluated copy (copy-on-eval flush).
    tgt = [t for t in targets if any(m.type == 'SUBSURF' for m in t.modifiers)]
    S("targets_with_subsurf", n=len(tgt))
    if tgt:
        tgt[0].location.x += 0.0  # no-op value, but RNA update tags the object
        tgt[0].update_tag(refresh={'OBJECT'})
        r = op("FILL", object=R, mode="MESH", subdiv_cap=0)
        S("capped_after_object_tag", **fdbg(r))
        r = op("FILL", object=R, mode="MESH", subdiv_cap=0)
        S("capped_next_fill", **fdbg(r))
        # A real edit of an unrelated modifier setting on the same object.
        arm_m = [m for m in tgt[0].modifiers if m.type == 'ARMATURE']
        if arm_m:
            arm_m[0].show_in_editmode = not arm_m[0].show_in_editmode
            r = op("FILL", object=R, mode="MESH", subdiv_cap=0)
            S("capped_after_modifier_ui_flag_edit", **fdbg(r))
    # The user's scene tagged (e.g. any scene property): does the private scene copy get re-made?
    sc.render.fps = sc.render.fps
    sc.update_tag()
    r = op("FILL", object=R, mode="MESH", subdiv_cap=0)
    S("capped_after_scene_tag", **fdbg(r))

save("r3_%s_%s.json" % (key, case), out)
print("CASE_DONE")
