import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fb, json, bpy
m = fb.make_map(subject="x"); J = m["joints"]
for n in ("spine", "spine.003", "face", "jaw", "tongue", "lip.T.L", "thigh.L", "forearm.L", "ear.L", "ear.L.004.tip", "brow.T.L"): 
    if n in J: print(n, J[n], "FK", m["fk"].get(n))
print([ (b.name) for b in fb.arm_obj().data.bones if b.name.endswith("face") or b.name=="face"])
print(m["meshes"], len(m["mesh_follow"]), list(m["mesh_follow"].items())[:5])
