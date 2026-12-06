"""Review probe: which IK constraints the rig has, the armature's IK solver, and whether IK moves anything in this build.
args: <path> <route: open|lib> <out json>"""
import bpy, sys, json
a = sys.argv[sys.argv.index("--") + 1:]
path, route, out = a[0], a[1], a[2]
res = dict(build=bpy.app.binary_path, version=bpy.app.version_string, route=route)
if route == "open":
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
else:
    with bpy.data.libraries.load(path, link=False) as (src, dst): dst.objects = list(src.objects)
    for o in bpy.data.objects:
        if not o.users_collection: bpy.context.scene.collection.objects.link(o)
arms = sorted([o for o in bpy.data.objects if o.type == 'ARMATURE'], key=lambda o: -len(o.data.bones))
rig = arms[0]; res["armature"] = rig.name; res["ik_solver"] = rig.pose.ik_solver
ik = []
for p in rig.pose.bones:
    for c in p.constraints:
        if c.type in ('IK', 'SPLINE_IK'):
            ik.append(dict(bone=p.name, type=c.type, target=getattr(c.target, "name", None), subtarget=getattr(c, "subtarget", ""), chain=getattr(c, "chain_count", None),
                           influence=round(c.influence, 3), mute=c.mute, enabled=c.enabled if hasattr(c, "enabled") else None, use_tail=getattr(c, "use_tail", None),
                           pole=getattr(c, "pole_subtarget", ""), use_rotation=getattr(c, "use_rotation", None), driven=any(d.data_path.startswith('pose.bones["%s"].constraints["%s"]' % (p.name, c.name)) for d in (rig.animation_data.drivers if rig.animation_data else []))))
res["ik_constraints"] = ik
vl = bpy.context.view_layer; vl.update()
def snap():
    return {p.name: [round(v, 5) for v in list(p.head) + list(p.tail)] for p in rig.pose.bones}
s0 = snap()
# move each IK target (and pole) bone by 10 cm and see which bones move
moved = {}
for c in ik:
    t = c["subtarget"]
    if t and t in rig.pose.bones:
        pb = rig.pose.bones[t]; old = pb.location.copy(); pb.location = old + __import__("mathutils").Vector((0.1, 0.1, 0.1)); vl.update()
        s1 = snap(); pb.location = old; vl.update()
        moved[c["bone"] + " <- " + t] = sorted([n for n in s1 if max(abs(x - y) for x, y in zip(s1[n], s0[n])) > 1e-4 and n != t])[:12]
res["moved_by_ik_target"] = moved
json.dump(res, open(out, "w"), indent=1); print(json.dumps(res, indent=1))
