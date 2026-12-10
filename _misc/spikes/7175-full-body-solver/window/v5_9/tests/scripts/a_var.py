"""v5.7 review: surface drags on a variety rig (window clock, hand-like mouse, emulated camera): the branching trunk joint, a mid joint of the longest chain, a limb joint; auto 100 mm sideways and Ctrl twist 40 deg; root pinned.
bforartists -b <copy> --python a_var.py -- <code> <launch kind> <out> <tag>"""
import sys, os, json, math; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, a_common as A
A_ = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A_[:4]
G = A.init(KIND, CODE, OUT); C, R, S, V57 = G["C"], G["R"], G["S"], G["V57"]
up = A.unit(R.up); fwd = A.unit(R.fwd); lat = np.cross(up, fwd); res = dict(kind=KIND, cases={})
kids = {j: [c for c in range(S.N) if S.parent[c] == j] for j in range(S.N)}
def depth(j): n = 0; 
def chain_len(j): return 0 if not kids[j] else 1 + max(chain_len(c) for c in kids[j])
branch = max((j for j in range(1, S.N) if len(kids[j]) >= 2), key=lambda j: len(kids[j]), default=None)
longest = []; j = 0
while kids[j]: j = max(kids[j], key=chain_len); longest.append(j)
mid = longest[len(longest) // 2] if longest else None
limb = next((j for j in range(S.N) if len(kids[j]) == 1 and not S.is_end[kids[j][0]] and len(kids[kids[j][0]]) == 1 and j not in longest), None)
secs = [x for x in dict.fromkeys([branch, mid, limb]) if x is not None]
init = C.snap_all()
for J in secs:
    for mode, disp in (("auto", lat * 0.10), ("twist", None)):
        C.restore_all(init); C.pins = {}; C.tracks = {}; C.mem = None; R.vl.update(); C.toggle(S.names[0], "PIN_LOC")
        cam = A.Cam(yaw=28); pix, hit = A.section_pixel(cam, J, t_along=0.45, wmin=0.4)
        if pix is None: res["cases"]["%s %s" % (S.names[J], mode)] = dict(error="no skin pixel"); continue
        P0, D0 = A.rigPD()
        if mode == "twist":
            ax = A.unit(D0[J] @ S.Q[J][:, 1]); a = hit["hit"] - P0[J]; ap = a - (a @ ax) * ax; rho = max(np.linalg.norm(ap), V57.TWIST_RHO_MIN * R.height_world)
            t = A.unit(np.cross(ax, ap)); p = A.unit(t - (t @ cam.view) * cam.view); disp = p * (math.radians(40) * rho / (p @ t))
        end = cam.px(hit["hit"] + disp)[0]; ev = A.px_path(np.array(pix), end, np.random.default_rng(7))
        o = A.wdrag(cam, pix, ev, surface=True, mode0=mode)
        o.update(section_rot_deg=round(A.rot_deg(o["_D0"][J], o["_D1"][J]), 1), section_twist_deg=round(A.twist_deg(J, o["_D0"], o["_D1"]), 1))
        res["cases"]["%s %s" % (S.names[J], mode)] = A.clean(o); c = o
        print(TAG, S.names[J], mode, c.get("plan_kind"), "lever", c.get("lever"), "ff %s mouse1 %s max %s slip %s pin %s pops %s %s ms %s/%s rot %s twist %s" % (c["first_frame_max_mm"], c["first_mouse_mm"], c["max_moved_mm"], c["slip_worst_mm"], c["pin_moved_vs_press_mm"], c["pops"], c["pop_list"][:2], c["step_ms_median"], c["step_ms_max"], c["section_rot_deg"], c["section_twist_deg"]), flush=True)
A.dumpj("a_var_%s%s.json" % (KIND, "_patch" if "code_patch" in CODE else ""), res)
