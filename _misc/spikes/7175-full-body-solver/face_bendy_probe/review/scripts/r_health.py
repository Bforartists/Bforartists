"""REVIEW: run patch/map_health.py on a rig + map (or 'auto'). bforartists -b rig.blend --python r_health.py -- <map.json|auto> <armature> <out.json>"""
import sys, os, json, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/scripts")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/review/patch"))
import bpy, fb, map_health
A = sys.argv[sys.argv.index("--") + 1:]; MP, ARM, OUT = A[:3]
arm = bpy.data.objects[ARM]
m = fb.make_map(arm=arm, meshes=[o.name for o in bpy.data.objects if o.type == 'MESH' and any(md.type == 'ARMATURE' and md.object == arm for md in o.modifiers)], subject="h") if MP == "auto" else json.load(open(MP))
R = fb.start(m, "health"); t0 = time.perf_counter(); ok, txt = map_health.map_health(R); ms = (time.perf_counter() - t0) * 1e3
res = dict(map=MP, armature=ARM, ok=ok, text=txt, ms=round(ms, 1)); json.dump(res, open(OUT, "w"), indent=1); print("HEALTH", json.dumps(res))
