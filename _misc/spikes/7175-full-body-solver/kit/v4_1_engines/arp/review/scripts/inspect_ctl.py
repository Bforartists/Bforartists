"""Own inspection: rotation modes, locks, parents, constraints and custom properties of the rig's c_* controls (read only)."""
import bpy, sys, json, os
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1_engines/arp/review")
tag = sys.argv[sys.argv.index("--") + 1]
ob = bpy.data.objects["ARP RIG BIPED Light"]
out = dict(action=(ob.animation_data.action.name if ob.animation_data and ob.animation_data.action else None),
           nla=(len(ob.animation_data.nla_tracks) if ob.animation_data else 0), bones={})
for p in ob.pose.bones:
    if not p.name.startswith("c_"): continue
    b = p.bone
    cols = [c.name for c in b.collections]
    vis = any(c.is_visible for c in b.collections) and not b.hide
    out["bones"][p.name] = dict(mode=p.rotation_mode, lock_loc=list(p.lock_location), lock_rot=list(p.lock_rotation), lock_scale=list(p.lock_scale),
                                parent=b.parent.name if b.parent else None, deform=b.use_deform, visible=vis, cols=cols,
                                cons=[(c.type, getattr(c, "subtarget", ""), round(c.influence, 3), c.mute) for c in p.constraints],
                                props={k: (p[k] if isinstance(p[k], (int, float, str, bool)) else str(type(p[k]))) for k in p.keys()},
                                local_loc=b.use_local_location, inherit_rot=b.use_inherit_rotation)
json.dump(out, open(os.path.join(RV, "out", "inspect_controls.json"), "w"), indent=1)
print("controls", len(out["bones"]), "action", out["action"], "nla", out["nla"])
