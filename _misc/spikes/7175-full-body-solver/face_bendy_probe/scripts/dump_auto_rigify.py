import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, fb, json, numpy as np
arm = bpy.data.objects["RIGIFY HUMAN FACE"]; m = fb.make_map(arm=arm, meshes=[o.name for o in bpy.data.objects if o.type == 'MESH'], subject="rigify_auto"); json.dump(m, open((__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/maps/rigify_auto_nonsense.json"), "w"), indent=1)
R = fb.start(m, "dump"); S = R.S; P = R.to_world(R.joint_world()[0])
np.savez((__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/out/face_auto/joints.npz"), P=P, parent=np.array(S.parent), names=np.array(S.names), is_end=np.array(S.is_end))
print("roots", sum(1 for p in S.parent if p < 0), "joints", S.N)
