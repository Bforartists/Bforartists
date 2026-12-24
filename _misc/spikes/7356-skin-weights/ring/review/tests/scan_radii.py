# What it is: envelope radii and deform parents in the 79 test rigs (issue #7356 review): how many radii look
#   like a Blender default, and how many deform bones would get no joint ring. Must never: save the rigs.
import bpy, glob, json, os, re
from collections import defaultdict
SP = os.environ.get("SKIN_RIGS", "testdata/rigs")
rows = defaultdict(lambda: defaultdict(int)); per = {}
def near(a, b, t=1e-3): return abs(a - b) <= t * max(abs(b), 1e-9)
def default_like(b):
    L = b.length; h, t = b.head_radius, b.tail_radius
    if near(h, .1) and near(t, .05): return "absolute 0.10/0.05"
    for n, x, y in (("0.1L/0.05L", .1, .05), ("0.25L/0.1L", .25, .1)):
        if near(h, x * L) and near(t, y * L): return n
    if near(h, .1): return "head 0.10"
    if near(t, .05) or near(t, .05*L) or near(t, .1*L): return "tail only default"
    p = b.parent
    if p and b.use_connect and near(h, p.tail_radius): return "head = parent tail"
    return "none"
for f in sorted(glob.glob(SP + "/*.blend")):
    bpy.ops.wm.open_mainfile(filepath=f, load_ui=False, use_scripts=False)
    eng = os.path.basename(f).split("__")[0]
    rig = next((o for o in bpy.data.objects if o.type == "ARMATURE" and re.match(r"(RIG|ARP RIG|CLOUD RIG|RC RIG|MX RIG) ", o.name)), None)
    if not rig: print("no rig", f); continue
    d = [b for b in rig.data.bones if b.use_deform]
    noring = 0; dis = 0; roots = 0
    shared = defaultdict(int)
    for b in d:
        p = b.parent
        while p and not p.use_deform: p = p.parent
        noring += p is None
        if b.use_connect and b.parent:
            dis += abs(b.parent.tail_radius - b.head_radius) > 1e-5
            shared[b.parent.name] += 1
        rows[eng][default_like(b)] += 1
    rows[eng]["TOTAL"] += len(d); rows[eng]["no ring (no deform ancestor)"] += noring; rows[eng]["connected, radii disagree"] += dis
    rows[eng]["tips shared by 2+ connected"] += sum(v > 1 for v in shared.values())
    per[os.path.basename(f)] = (len(d), noring)
for e, r in rows.items(): print(e, json.dumps(r))
print(json.dumps({k: v for k, v in per.items() if "male_real" in k or "biped_light" in k or "hand" in k}))
