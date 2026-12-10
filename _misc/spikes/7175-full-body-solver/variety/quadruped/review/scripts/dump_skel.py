"""Reviewer: dump a plain skeleton (deform bones), bend at each joint, and vertex weight overlap between each bone and its deform parent. usage: -- <out json>"""
import sys, json, math
import bpy
import numpy as np
A = sys.argv[sys.argv.index("--") + 1:]
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
meshes = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)]
bones = [b for b in arm.data.bones if b.use_deform]; nset = set(b.name for b in bones)
def dpar(b):
    p = b.parent
    while p is not None and p.name not in nset: p = p.parent
    return p.name if p else None
W = {}
for ob in meshes:
    gi = {g.index: g.name for g in ob.vertex_groups}
    for v in ob.data.vertices:
        for g in v.groups:
            n = gi.get(g.group)
            if n in nset and g.weight > 1e-4: W.setdefault(n, {})[(ob.name, v.index)] = g.weight
out = dict(armature=arm.name, meshes=[o.name for o in meshes], nverts=sum(len(o.data.vertices) for o in meshes), bones=[])
for b in bones:
    p = dpar(b); h = np.array(b.head_local); t = np.array(b.tail_local); d = t - h
    e = dict(name=b.name, parent=p, head=h.round(4).tolist(), tail=t.round(4).tolist(), length=round(float(np.linalg.norm(d)), 4), connect=b.use_connect,
             kids=[c.name for c in arm.data.bones if dpar(c) == b.name and c.use_deform], nweights=len(W.get(b.name, {})), rotmode=arm.pose.bones[b.name].rotation_mode)
    if p:
        pb = arm.data.bones[p]; pd = np.array(pb.tail_local) - np.array(pb.head_local)
        e["bend_deg"] = round(math.degrees(math.acos(max(-1, min(1, float(pd @ d / (np.linalg.norm(pd) * np.linalg.norm(d) + 1e-12)))))), 2)
        e["gap_from_parent_tail"] = round(float(np.linalg.norm(h - np.array(pb.tail_local))), 4)
        wa, wb = W.get(p, {}), W.get(b.name, {})
        sh = set(wa) & set(wb)
        e["shared_verts"] = len(sh)
        e["overlap"] = round(sum(min(wa[k], wb[k]) for k in sh) / max(1e-9, min(sum(wa.values()), sum(wb.values()))), 3) if wa and wb else 0.0
    out["bones"].append(e)
json.dump(out, open(A[0], "w"), indent=1)
for e in out["bones"]:
    print("%-24s par=%-22s len=%.3f bend=%6s gap=%s kids=%d w=%d shared=%s ov=%s" % (e["name"], e["parent"], e["length"], e.get("bend_deg"), e.get("gap_from_parent_tail"), len(e["kids"]), e["nweights"], e.get("shared_verts"), e.get("overlap")))
