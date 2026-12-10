"""REVIEW q1b: the tester's frame rule (auto_map2: up = +Z only if the joints extend at least half their bounding-box diagonal along Z, else up = root -> farthest joint) applied to a body
that is longer than tall and has a tail (the plain dog of the quadruped subject, a copy). Which 'up' does it pick, and what changes in the kit (height, trunk groups, neck)."""
import sys, json
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/scripts"))
import bpy, numpy as np
import tlr as tl, plain5
import puppet as pp, solve_puppet as SP
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH' and any(md.type == 'ARMATURE' for md in o.modifiers)]
res = {}
for tag, fr in (("plain5_zup", "z"), ("tester_rule", "auto")):
    m = tl.auto_map2(arm, meshes, "dog", fr)
    p = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/tmp/dog_%s.json") % tag; json.dump(m, open(p, "w"))
    R = pp.Rig(p, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/tmp")); S = R.S
    st = SP.derive_stages(S, R.up)
    res[tag] = dict(frame=m["frame"], frame_info=m.get("_frame_info"), height=R.height, g2=[S.names[j] for j in st["g2"]], g3=[S.names[j] for j in st["g3"]], top=S.names[st["top"]],
                    neck_in_trunk=sorted(S.names[j] for j in st["trunk_set"]))
    print(tag, json.dumps(res[tag]), flush=True)
json.dump(res, open((__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/out/q1_dog.json"), "w"), indent=1)
print("DONE")
