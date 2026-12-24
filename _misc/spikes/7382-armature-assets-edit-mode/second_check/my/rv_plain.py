"""C: the built rigs opened in plain Blender: rest pose, evaluated pose, constraints valid, IK follows, the source asset still marked."""
import bpy, sys, json, glob, os
from mathutils import Vector, Matrix
out = {}
for f in sorted(glob.glob(sys.argv[-1] + "/*.blend")):
    I = json.load(open(f[:-6] + ".json")); n = os.path.basename(f)[:-6]
    bpy.ops.wm.open_mainfile(filepath=f)
    rig = bpy.data.objects[I["rig"]]; M = rig.matrix_world; bpy.context.view_layer.update()
    rest = max(max((M @ rig.data.bones[k].head_local - Vector(v[0])).length, (M @ rig.data.bones[k].tail_local - Vector(v[1])).length) for k, v in I["rest"].items()) * 1000
    mat = max(max(abs(a - b) for ra, rb in zip(rig.data.bones[k].matrix_local, v[2]) for a, b in zip(ra, rb)) for k, v in I["rest"].items())
    pose = max((rig.pose.bones[k].matrix.translation - Matrix(v).translation).length for k, v in I["pose"].items()) * 1000
    src = bpy.data.objects[I["source"]]
    bad = [(p.name, c.name) for p in rig.pose.bones for c in p.constraints if not c.is_valid]
    ik = None
    if I["ik"] and I["ik"][0]["tip_moved_mm"]:
        i = I["ik"][0]; h = rig.pose.bones[i["target"]]; pb = rig.pose.bones[i["bone"]]; p0 = pb.tail.copy()
        h.matrix = Matrix.Translation(Vector((0, 0, .06))) @ h.matrix; rig.update_tag(); bpy.context.view_layer.update()
        ik = dict(tip_moved_mm=round((pb.tail - p0).length * 1000, 1), gap_mm=round((pb.tail - h.head).length * 1000, 2))
    out[n] = dict(bones=(len(rig.data.bones), len(I["rest"])), rest_mm=round(rest, 5), matrix=round(mat, 7), pose_mm=round(pose, 4), invalid_constraints=len(bad), drivers_bad=sum(1 for d in (rig.animation_data.drivers if rig.animation_data else []) if not d.driver.is_valid), ik=ik,
                  asset=bool(src.asset_data), tag=[t.name for t in src.asset_data.tags] if src.asset_data else None, mods=[m.object.name for o in bpy.data.objects for m in o.modifiers if m.type == 'ARMATURE' and m.object])
    print("PLAIN", n, out[n])
json.dump(out, open(os.path.join(os.path.dirname(sys.argv[-1]), "c_plain.json"), "w"), indent=1)
