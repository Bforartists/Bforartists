"""Name the Ch29 shells involved in the bone heat failure: material per shell, size, smallest triangle."""
import bpy, bmesh, sys, json
FBX = sys.argv[sys.argv.index('--') + 1]
bpy.ops.import_scene.fbx(filepath=FBX)
m = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
bm = bmesh.new(); bm.from_mesh(m.data); bm.transform(m.matrix_world)
seen = set(); shells = []
for v in bm.verts:
    if v.index in seen: continue
    comp = [v]; seen.add(v.index); st = [v]
    while st:
        x = st.pop()
        for e in x.link_edges:
            o = e.other_vert(x)
            if o.index not in seen: seen.add(o.index); st.append(o); comp.append(o)
    faces = {f for vv in comp for f in vv.link_faces}
    mats = sorted({m.data.materials[f.material_index].name if m.data.materials else '-' for f in faces})
    c = sum((vv.co for vv in comp), comp[0].co * 0) / len(comp)
    shells.append(dict(n=len(comp), mats=mats, center=[round(x, 3) for x in c], min_face_area_mm2=round(min(f.calc_area() for f in faces) * 1e6, 4),
                       median_face_area_mm2=round(sorted(f.calc_area() for f in faces)[len(faces) // 2] * 1e6, 4)))
shells.sort(key=lambda s: -s['n'])
for s in shells: print("SHELL", s)
