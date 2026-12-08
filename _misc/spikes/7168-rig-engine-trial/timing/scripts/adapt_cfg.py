"""List config controls / set-paths whose bones do not exist in the file; write an adapted config without them.
args: <config in> <config out>"""
import bpy, sys, json, re
a = sys.argv[sys.argv.index("--") + 1:]
cfg = json.load(open(a[0]))
rig = bpy.data.objects[cfg["armature"]]
pb = rig.pose.bones
removed = []
for v in cfg["variants"]:
    keep = []
    for c in v["controls"]:
        if c["bone"] in pb:
            keep.append(c)
        else:
            removed.append((v["name"], c["bone"], c.get("channel"), c.get("axis")))
    v["controls"] = keep
    ks = []
    for s in v.get("set", []):
        m = re.match(r'pose\.bones\["([^"]+)"\]', s["path"])
        if m and m.group(1) not in pb:
            removed.append((v["name"], "SET " + s["path"], None, None))
        else:
            ks.append(s)
    v["set"] = ks
    v["drag"] = 0
cfg["adapted_from"] = a[0].split("/")[-1]
cfg["adapted_removed"] = removed
json.dump(cfg, open(a[1], "w"), indent=1)
print("REMOVED", removed)
