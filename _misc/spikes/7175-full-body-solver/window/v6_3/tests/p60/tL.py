import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/p60")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/scenes"))
import h60, json, re
import tentacle_wall as TW, puppet_v60 as V60
M = sys.argv[sys.argv.index("--")+2]; G = h60.init("tube", sys.argv[sys.argv.index("--")+1]); V60.set_force(M); TW.build(G, method=M)
km = {}
for fc, _ in G["V57"].all_fcurves(G["R"].ob):
    m = re.match(r'^pose\.bones\["(.+?)"\]', fc.data_path); b = m.group(1) if m else "object"
    for k in fc.keyframe_points: km.setdefault(b, []).append((round(k.co.x, 2), "contact" if "contact" in fc.data_path else k.type))
json.dump(km, open(G["OUT"] + "/keymap_%s.json" % M, "w")); print("TL DONE")
