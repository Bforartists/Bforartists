import bpy, sys
mo = bpy.data.objects[sys.argv[sys.argv.index("--") + 1]]
n0 = len(mo.vertex_groups)
g = mo.vertex_groups.new(name="user_added_group")
cnt = 0; mx = 0.0
for v in mo.data.vertices:
    for e in v.groups:
        if e.group == g.index:
            cnt += 1; mx = max(mx, e.weight)
print("NEWGROUP index", g.index, "groups before", n0, "vertices already weighted in the new empty group:", cnt, "max weight", round(mx, 3))
