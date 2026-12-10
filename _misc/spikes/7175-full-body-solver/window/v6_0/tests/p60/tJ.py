"""v6.0b P4: variety rig: prepare, joint drag, one contact with the layer made and removed. Usage: -- <out> <map.json> <tag>"""
import sys, os, time; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p60"))
import h60, json, numpy as np, bpy
CODE = h60.CODE; A_ = sys.argv[sys.argv.index("--")+1:]; OUT, MAP, TAG = A_[0], A_[1], A_[2]; os.makedirs(OUT, exist_ok=True)
import puppet as pp, puppet_window as PW, puppet_v57 as V57, puppet_v60 as V60, puppet_v60_layer as LAY
RES = dict(tag=TAG); t0 = time.time(); PW.register(MAP, os.environ.get("TEMP", OUT), mode="keep", solver="PUPPET"); C = PW.CORE; R = C.R; S = R.S; E = C.contacts; PW.puppet_tool_now = lambda: True
h60.G.update(pp=pp, PW=PW, V57=V57, V60=V60, C=C, R=R, S=S, E=E, OUT=OUT); sc = h60.sc(); sc.frame_start = 1; sc.frame_end = 30; h60.autokey(True); RES["prepare_s"] = round(time.time() - t0, 2); RES["joints"] = S.N
V60.set_force("LAYER")
for f in (1, 30): h60.at(f); h60.key_all(f)
h60.at(10); mid = [n for i, n in enumerate(S.names) if not S.is_end[i] and i > 0][len([1 for i in range(S.N) if not S.is_end[i]]) // 2]
try: h60.drag(mid, (0.02, 0.0, 0.02)); RES["joint_drag"] = "ok (%s)" % mid
except Exception as e: RES["joint_drag"] = "FAILED %r" % (e,)
RES["skin_drag"] = "not run: needs a region and a mouse ray (window)"
pre = h60.curve_dump(); ends = [n for i, n in enumerate(S.names) if S.is_end[i]]; tipn = ends[0]
root = R.map.get("translate", {}).get("control") if R.map.get("translate") else None
try:
    h60.at(3); C.toggle(tipn, "PIN_LOC")
    if root: h60.at(12); h60.move_ctrl(root, (0.15, 0, 0)); h60.key_bone(root, 12)
    h60.at(12); C.toggle(tipn, "PIN_LOC"); cl = [c for c in E.read() if c["jn"] == tipn]
    RES["contact"] = [(c["a"], c["b"], c["e"], E.methods.get(c.key())) for c in cl]; c = cl[0]; pl = E.plant_of(c)["loc"]; j = h60.jidx(tipn)
    RES["hold_max_mm"] = round(max(h60.mm(h60.at(f) or R.to_world(R.joint_world()[0][j]), R.to_world(pl)) for f in range(c["a"], c["e"] + 1)), 3); RES["layer_keys"] = LAY.n_keys(C)
    for c in E.read(): V60.delete_contact(C, c)
    post = h60.curve_dump(); RES["after_removal_layer_track_present"] = LAY.layer_parts(C)[0] is not None
    # the animator's own keys: compare with before the contact except the root key we added
    RES["animator_curve_values_differ_after_removal_vs_before_contact"] = h60.curve_diff(pre, post, skip_bones=([root] if root else []))
    RES["blend_type_restored"] = R.ob.animation_data.action_blend_type
except Exception as e:
    import traceback; traceback.print_exc(); RES["contact_error"] = repr(e)
h60.dump("tJ_%s.json" % TAG, RES); print("TJ DONE", json.dumps(RES))
