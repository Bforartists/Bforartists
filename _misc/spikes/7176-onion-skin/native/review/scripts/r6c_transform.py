"""Kept graph vs transform edits of objects in the private graph. Uses the r6 synthetic character.
Run: bforartists -b --factory-startup --python r6c_transform.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "r6_exact.py")).read()
src = src.split("sc.frame_set(CUR)\nout = dict(steps=[])")[0]
exec(compile(src, "r6_setup", "exec"))
sc.frame_set(CUR)
out = dict(steps=[], clear_recalc=os.environ.get("BFA_GHOST_CLEAR_RECALC"))
def S(name, **kw):
    kw["step"] = name; out["steps"].append(kw); print("STEP", json.dumps(kw, default=str)); sys.stdout.flush()
def check(tag):
    r = op("FILL", object="rig", mode="MESH")
    got = dump("rig", tag=tag); tr = truth([body])
    st = op("STATUS", object="rig", debug_object="wrap_target")
    return dict(diff=maxdiff(compare(got, tr)), eval_scale=st.get("dbg_obj_eval_scale_prop"),
                eval_mat_scale=st.get("dbg_obj_eval_matrix_scale"), eval_recalc=st.get("dbg_obj_eval_recalc"),
                orig_scale=list(sph.scale))
op("BUILD", object="rig")
S("baseline", **check("t0"))
sph.scale = (1.2, 1.2, 1.2); vl.update()
S("wrap_target_scale_edit_animated_target", **check("t1"))
# Same with the target's animation removed.
sph.animation_data_clear(); vl.update()
S("after_removing_target_animation", **check("t2"))
sph.scale = (1.4, 1.4, 1.4); vl.update()
S("wrap_target_scale_edit_static_target", **check("t3"))
sph.location.x += 0.2; vl.update()
S("wrap_target_location_edit_static_target", **check("t4"))
rig.location.x += 0.3; vl.update()
S("rig_object_location_edit", **check("t5"))
body.scale = (1.1, 1.1, 1.1); vl.update()
S("body_object_scale_edit", **check("t6"))
save("r6c_transform%s.json" % ("_clear" if out["clear_recalc"] else ""), out)
print("CASE_DONE")
