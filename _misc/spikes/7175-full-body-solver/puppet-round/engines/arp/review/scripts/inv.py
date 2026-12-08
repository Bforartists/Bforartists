"""Inventory: every selectable control and every pose-changing custom property, what each does to the puppet joints and the mesh,
whether the map writes it, and whether the kit's state key (F2) sees the change. Own posing, rest pose, FK and IK states."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
from rv import np, bpy, log, math
import rigtools as rt

C = rv.Ctx(); R = C.R; ob = C.ob
written = set(rt.written_controls(R))
switch_props = set(R.switches)


def vis(b):
    cols = list(b.collections)
    return (not cols) or any(c.is_visible for c in cols)


rows = []
bones = []
for b in ob.data.bones:
    pb = ob.pose.bones[b.name]
    bones.append(dict(name=b.name, deform=b.use_deform, hide=b.hide, hide_select=b.hide_select, visible_collection=vis(b), collections=[c.name for c in b.collections],
                      shape=pb.custom_shape.name if pb.custom_shape else None, parent=b.parent.name if b.parent else None, rotation_mode=pb.rotation_mode,
                      lock_loc=list(pb.lock_location), lock_rot=list(pb.lock_rotation), lock_scale=list(pb.lock_scale), local_location=b.use_local_location,
                      constraints=[(c.type, c.name, getattr(c, "subtarget", "")) for c in pb.constraints]))
sel = [x for x in bones if not x["hide"] and not x["hide_select"] and x["visible_collection"] and x["shape"]]
log("bones %d, selectable controls with a shape in a visible collection %d" % (len(bones), len(sel)))


def measure(fn, mode):
    C.reset(mode); J0 = R.joint_world()[0].copy() / R.K; M0 = C.mesh_pts(); D0 = C.def_pts()
    ctr = [it[0] for it in R.plan("keep")]; k0 = R.state_key(ctr)
    fn(); C.update()
    J1 = R.joint_world()[0] / R.K; M1 = C.mesh_pts(); D1 = C.def_pts(); k1 = R.state_key(ctr)
    seen = not (k0.shape == k1.shape and np.abs(k0 - k1).max() < 1e-9)
    return dict(joints_mm=float(np.linalg.norm(J1 - J0, axis=1).max() * 1e3), mesh_mm=float(np.linalg.norm(M1 - M0, axis=1).max() * 1e3), def_mm=float(np.linalg.norm(D1 - D0, axis=1).max() * 1e3), state_key_sees=seen)


ctl_rows = []
for x in sel:
    n = x["name"]; pb = ob.pose.bones[n]; res = {}
    for mode in ("fk", "ik"):
        r = {}
        fl = [i for i in range(3) if not pb.lock_location[i]]
        if fl: r["move"] = measure(lambda: C.move_world(n, R.up * 0.05 * C.HR), mode)
        fr = [0, 1, 2] if pb.rotation_mode == 'AXIS_ANGLE' else [i for i in range(3) if not pb.lock_rotation[i]]
        for a in fr: r["turn" + "XYZ"[a]] = measure(lambda a=a: C.rot(n, a, 20.0), mode)
        fs = [i for i in range(3) if not pb.lock_scale[i]]
        if fs: r["scale"] = measure(lambda: setattr(ob.pose.bones[n], "scale", tuple(1.2 if i in fs else 1.0 for i in range(3))), mode)
        res[mode] = r
    best = max([v["mesh_mm"] for m in res.values() for v in m.values()] or [0.0])
    bestj = max([v["joints_mm"] for m in res.values() for v in m.values()] or [0.0])
    ctl_rows.append(dict(name=n, written=n in written, deform=x["deform"], collections=x["collections"], rotation_mode=x["rotation_mode"], mesh_mm_max=best, joints_mm_max=bestj, per_mode=res))
    log("CTL %-28s written %-5s deform %-5s %-10s mesh %8.1f joints %8.1f" % (n, n in written, x["deform"], x["rotation_mode"], best, bestj))

C.reset("fk")
prop_rows = []
for p in ob.pose.bones:
    for k in list(p.keys()):
        v = p[k]
        if k.startswith("_") or isinstance(v, bool) or not isinstance(v, (int, float)): continue
        try: ui = p.id_properties_ui(k).as_dict(); lo, hi = ui.get("min", ui.get("soft_min")), ui.get("max", ui.get("soft_max"))
        except Exception: lo = hi = None
        if lo is None or hi is None or hi <= lo: lo, hi = (0.0, 1.0)
        res = {}
        for mode in ("fk", "ik"):
            snap = C.snap_props(); C.reset(mode); v0 = float(p[k]); tgt = hi if abs(v0 - hi) > abs(v0 - lo) else lo
            # with a depsgraph tag (as an edit in the UI does)
            res[mode] = measure(lambda: C.prop(p.name, k, tgt), mode); res[mode]["from"] = v0; res[mode]["to"] = tgt
            # without a tag: the way rig_tests.memory() sets it (plain assignment, then view_layer.update())
            C.restore_props(snap); C.reset(mode); J0 = R.joint_world()[0].copy(); M0 = C.mesh_pts()
            p[k] = type(p[k])(tgt); bpy.context.view_layer.update(); res[mode]["untagged_mesh_mm"] = float(np.linalg.norm(C.mesh_pts() - M0, axis=1).max() * 1e3)
            C.restore_props(snap)
        best = max(res[m]["mesh_mm"] for m in res)
        prop_rows.append(dict(bone=p.name, prop=k, min=lo, max=hi, is_map_switch=(p.name, k) in switch_props, on_written_control=p.name in written, mesh_mm_max=best, per_mode=res))
        log("PROP %-24s %-22s [%g, %g] switch %-5s on-written %-5s mesh fk %8.1f ik %8.1f | key sees fk %s ik %s | untagged mesh fk %.1f ik %.1f" % (
            p.name, k, lo, hi, (p.name, k) in switch_props, p.name in written, res["fk"]["mesh_mm"], res["ik"]["mesh_mm"], res["fk"]["state_key_sees"], res["ik"]["state_key_sees"], res["fk"]["untagged_mesh_mm"], res["ik"]["untagged_mesh_mm"]))

C.reset("fk")
rv.dump("inventory.json", dict(bones=bones, selectable=[x["name"] for x in sel], controls=ctl_rows, props=prop_rows, written=sorted(written)))
log("DONE")
