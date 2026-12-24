# What it is: small checks (issue #7356 review): rings found on the 79 real rigs, the shared solver setting, the
#   clothes copy at other sizes. Must never: save the rigs. usage: t6_misc.py rigs|coarsest|scale
import os, sys, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from realcommon import *
from collections import defaultdict
do = sys.argv[-1]
if do == "rigs":
    n = defaultdict(lambda: [0, 0, 0]); bad = defaultdict(int)
    for f in sorted(glob.glob(os.path.join(SPLIT, "rigs", "*.blend"))):
        bpy.ops.wm.open_mainfile(filepath=f, load_ui=False, use_scripts=False)
        rig = next((o for o in bpy.data.objects if o.type == "ARMATURE" and re.match(r"(RIG|ARP RIG|CLOUD RIG|RC RIG|MX RIG) ", o.name)), None)
        if not rig: continue
        bones = [b for b in rig.data.bones if b.use_deform]; seg = [(np.array(b.head_local), np.array(b.tail_local)) for b in bones]
        a = (lambda v: np.array(v),) if os.environ.get("RV_METHODS", "patched") == "patched" else ()
        J = vh_ring.find_joints(bones, seg, *a); e = os.path.basename(f).split("__")[0]; n[e][0] += len(bones); n[e][1] += len(J); n[e][2] += 1
        # sanity: does the child start near its parent bone?
        for j in J:
            h, t = seg[j["parent"]]; x = j["centre"]; u = np.clip((x-h) @ (t-h)/max((t-h) @ (t-h), 1e-12), 0, 1)
            bad[e] += np.linalg.norm(x-h-u*(t-h)) > 1.0*max(np.linalg.norm(t-h), j["length_c"])
        if "body_male_realistic" in f or "biped_light" in f: print(os.path.basename(f), len(bones), "no ring:", [b.name for i, b in enumerate(bones) if i not in {j["child"] for j in J}][:14])
    for e in n: print(e, "rigs %d deform bones %d with ring %d (%.0f %%), parent further away than its own length: %d" % (n[e][2], n[e][0], n[e][1], 100*n[e][1]/n[e][0], bad[e]))
if do == "coarsest":
    import vh_solve; c = Case("biped_light"); W = []
    print("vh_solve.COARSEST after importing the ring:", vh_solve.COARSEST)
    for k in (1500, 300, 1500, 300):
        vh_solve.COARSEST = k; arm, ms = c.build(); t = time.perf_counter(); r = volume_heat.compute_weights(ms, arm, dict(core=.6, tie=100.)); W.append(read_weights(ms, c.names)); print("volume_heat alone, coarsest %d: %.1f s, solve %.1f" % (k, time.perf_counter()-t, r["stage_seconds"]["solve"]))
    print("largest weight change", np.abs(W[0]-W[1]).max())
if do == "scale":
    import vh_clothes
    c = Case("biped_light"); B = {b["name"]: np.array(b["head"]) for b in c.bones}; out = []
    zz = np.linspace(B["DEF-spine"][2]+.03, B["DEF-shin.L"][2], 24); a = np.arange(28)*2*np.pi/28; k = np.linspace(0, 1, 24)
    v = np.concatenate([np.stack([(.2+.15*t)*np.cos(a), (.15+.2*t)*np.sin(a), 0*a+z], 1) for z, t in zip(zz, k)]); f = [[r*28+s, (r+1)*28+s, (r+1)*28+(s+1) % 28, r*28+(s+1) % 28] for r in range(23) for s in range(28)]
    arm, ms = c.build(); auto_weights(ms, arm); W = normalised(read_weights(ms, c.names))
    for sc in (1, .01, 100):
        reset(); arm = SK.build_armature([dict(b, head=[x*sc for x in b["head"]], tail=[x*sc for x in b["tail"]]) for b in c.bones]); ms = [mesh("skin", c.co*sc, c.faces)]; cl = mesh("cloth", v*sc, f)
        a_ = (ring_heat.read_groups,) if os.environ.get("RV_METHODS", "patched") == "patched" else (); vh_clothes.copy_from_skin([cl], ms, arm, c.names, W, *a_); out.append(normalised(read_weights([cl], c.names)))
        print("skirt copied at size x%g: cloth points that differ from size 1 by more than 0.1: %d of %d" % (sc, (np.abs(out[-1]-out[0]).sum(1)/2 > .1).sum(), len(v)))
