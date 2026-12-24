import sys
p=sys.argv[1]+"/flat_ui.py"; s=open(p,newline='').read(); nl='\r\n' if '\r\n' in s else '\n'
a='''        if flat.flat_parts(depsgraph, mesh_hits[0]["obj"]):          # BFA #7394 - a cutout seen from the edge: no 3D guess either'''
b='''        # BFA #7394 - a cutout seen from the edge: no 3D guess either. Four flat pieces or more, a floor and a wall behind a 3D character are not a cutout character
        if flat.flat_parts(depsgraph, mesh_hits[0]["obj"]) and sum(1 for ob in scene.objects if ob.type == 'MESH' and ob.visible_get() and flat.flat_parts(depsgraph, ob)) >= 4:'''.replace('\n',nl)
assert s.count(a)==1; open(p,'w',newline='').write(s.replace(a,b))
