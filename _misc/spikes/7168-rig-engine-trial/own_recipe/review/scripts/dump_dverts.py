"""dump raw vertex-group entries (group index, weight) of a mesh plus its group names"""
import bpy, sys, json
argv = sys.argv[sys.argv.index("--") + 1:]
mo = bpy.data.objects[argv[0]]
json.dump({"mesh": mo.name, "groups": [g.name for g in mo.vertex_groups],
           "dverts": [[[g.group, round(g.weight, 6)] for g in v.groups] for v in mo.data.vertices]},
          open(argv[1], "w"))
print("DV DONE", len(mo.vertex_groups))
