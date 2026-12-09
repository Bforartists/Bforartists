"""Add-on registered (run with run_on.sh): what the switch is, whether a script can read and set it, the IK controls in that state, and whether the
FK controls of the tester's map work after the switch is set to FK through the property group. No add-on operator is called."""
import sys; sys.path.insert(0, "<work>/engines/rigcreator/review/scripts")
from rv import *

out = dict(addon=ADDON)
log("ADDON registered:", ADDON)
g = grp()
keys = [p.identifier for p in g.bl_rna.properties if p.identifier not in ("rna_type", "name")]
out["group_props"] = {k: (getattr(g, k) if not hasattr(getattr(g, k), "__len__") or isinstance(getattr(g, k), str) else list(getattr(g, k))) for k in keys}
log("group props:", len(keys))
for k in keys:
    if any(s in k for s in ("ik_fk", "stretch", "rot", "follow", "pole")): log("  ", k, getattr(g, k))
drv = ob.animation_data.drivers
out["drivers"] = dict(n=len(drv), invalid=sum(1 for d in drv if not d.is_valid))
log("drivers", out["drivers"])
# which driven values read the switch
sw_users = {}
for d in drv:
    for v in d.driver.variables:
        for t in v.targets:
            if t.data_path and "ik_fk" in t.data_path: sw_users.setdefault(t.data_path, []).append(d.data_path)
out["switch_driver_paths"] = {k: v[:6] + (["... %d total" % len(v)] if len(v) > 6 else []) for k, v in sw_users.items()}
for k, v in sw_users.items(): log("SWITCH", k, len(v), v[:3])

# IK constraints of the limbs, as evaluated now (IK state from the stored property values)
zero(); ik = []
for pb in PB:
    for c in pb.constraints:
        if c.type == "IK" and any(s in pb.name for s in ("arm", "leg")) and "thumb" not in pb.name and "finger" not in pb.name:
            ik.append(dict(owner=pb.name, target=c.subtarget, pole=c.pole_subtarget, chain=c.chain_count, stretch=c.use_stretch, influence=round(c.influence, 3), pole_angle=round(math.degrees(c.pole_angle), 1), iters=c.iterations))
out["ik_constraints"] = ik
for r in ik: log("IK", r)


def eff_of(c, kind, amount):
    snap = rt.snap_all(R); P0, D0 = R.joint_world()
    if kind == "rot": rt.set_rot(R, c, rt.free_rot_axes(R, c)[0], amount)
    else: rt.move_world(R, c, FWD * amount)
    R.vl.update(); P1, D1 = R.joint_world(); rt.restore_all(R, snap)
    d = np.linalg.norm(P1 - P0, axis=1) * 1e3; return round(float(d.max()), 2), S.names[int(d.argmax())]


written = rt.written_controls(R)
for state, vals in (("stored (IK)", None), ("set to FK through the group", 0.0), ("set back to IK", 1.0)):
    if vals is not None: set_group(**{k: vals for k in GROUP_KEYS})
    zero(); rows = {}
    for c in written:
        if c == R.map["translate"]["control"]: continue
        rows[c] = eff_of(c, "rot", 20.0)
    dead = [c for c, v in rows.items() if v[0] < 1.0]
    out["fk_controls_" + state] = dict(group=group_vals(), dead=dead, effect=rows)
    log("STATE %-30s group %s: FK controls of the map that move no joint (20 deg turn): %d of %d %s" % (state, group_vals(), len(dead), len(rows), dead))

# visible IK-looking controls and what moving them does in the IK state
set_group(**{k: 1.0 for k in GROUP_KEYS}); zero()
cand = [b.name for b in ob.data.bones if not b.use_deform and not b.hide and PB[b.name].custom_shape and any(s in b.name.lower() for s in ("ik_", "pole")) and "finger" not in b.name and "thumb" not in b.name]
out["ik_candidates"] = {}
for c in cand:
    e = eff_of(c, "mov", 0.05 * H / R.K) if rt.free_loc_axes(R, c) else None
    out["ik_candidates"][c] = dict(move_effect=e, rot_mode=PB[c].rotation_mode, parent=ob.data.bones[c].parent.name if ob.data.bones[c].parent else None,
                                   cons=[(k.type, getattr(k, "subtarget", "")) for k in PB[c].constraints], colls=[cl.name for cl in ob.data.bones[c].collections])
    log("IKCAND", c, out["ik_candidates"][c])
dump("addon_probe.json", out)
