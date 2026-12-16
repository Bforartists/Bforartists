"""REVIEW: the kit's own map check (check_map.run) on a face map. bforartists -b rig.blend --python r_checkmap.py -- <map.json> <out.json>"""
import sys, json, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/face_bendy_probe/scripts"))
import bpy, fb, check_map
MP, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
m = json.load(open(MP))
if len(sys.argv[sys.argv.index("--") + 1:]) > 2:   # 'addread': every joint on a non-deform bone gets read = its bone (what the check asks for), so the posing tests run on the builder's map too
    for jn, e in m["joints"].items():
        if not bpy.data.objects[m["armature"]].data.bones[e["bone"]].use_deform: e.setdefault("read", e["bone"])
R = fb.start(m, "chk"); R.reset_pose("fk"); R.vl.update(); t0 = time.perf_counter()
res = check_map.run(R); res["_s"] = round(time.perf_counter() - t0, 1)
fb.jd(OUT, res)
probs = res.get("problems", [])
print("CHECK", len(probs), "problems in", res["_s"], "s")
for p in probs: print("  P", str(p)[:300])
for k in ("warnings", "notes"):
    for p in res.get(k, [])[:40]: print("  %s" % k[0].upper(), str(p)[:300])
print("KEYS", [k for k in res.keys()])
