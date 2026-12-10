"""V6 item 5/6: chains (tube / tentacle / tail / arm chains): bend distribution, reach at wide angles, fade of a switched off pin and the release jump.
bforartists -b <blend> --python t_chain6.py -- <out json> map=<map json|auto> [tests=bend,wide,fade]
map=auto: the plain automatic map of plain5.auto_map (up +Z; V5.3 crashes on a chain that lies flat with it, so v5.3 runs use the reviewer's tilted map)"""
import sys, os, json, math, time
HERE6 = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
CODE = os.environ.get("PUPPET_CODE", HERE6 + "/../code").replace("\\", "/")
for p_ in (HERE6, CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy, numpy as np
import puppet as pp
A = sys.argv[sys.argv.index("--") + 1:]
OUT = A[0]; OPT = dict(a.split("=", 1) for a in A[1:] if "=" in a); TESTS = OPT.get("tests", "bend,wide,fade").split(",")
if OPT.get("map", "auto") == "auto":
    import plain5
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    mp = os.path.join(os.environ.get("TEMP", "."), "m_%d.json" % os.getpid()); json.dump(plain5.auto_map(arm, meshes), open(mp, "w"))
else: mp = OPT["map"]
R = pp.Rig(mp, os.environ.get("TEMP", ".")); S = R.S; K = R.K; MM = K * 1e-3
SOLV = R.make_solver("puppet")
ROOTN = S.names[0]
tips = [i for i in range(S.N) if S.is_end[i]]
# the longest chain from the root to a tip
def chain_to(t):
    c = [t]
    while S.parent[c[-1]] >= 0: c.append(int(S.parent[c[-1]]))
    return c[::-1]
CH = chain_to(S.idx[OPT["tip"]]) if OPT.get("tip") else max([chain_to(t) for t in tips], key=len); BODY = [j for j in CH if not S.is_end[j]]; TIP = CH[-1]; MIDJ = BODY[len(BODY) // 2]
L = float(sum(np.linalg.norm(S.P0[CH[k + 1]] - S.P0[CH[k]]) for k in range(len(CH) - 1)))
a0 = S.P0[TIP] - S.P0[0]; a0 /= np.linalg.norm(a0); z = np.array([0, 0, 1.0]); perp = np.cross(a0, z)
if np.linalg.norm(perp) < 0.2: perp = np.cross(a0, np.array([0, 1.0, 0]))
perp /= np.linalg.norm(perp)
def reset(): R.clear_animation(); R.reset_pose("fk"); R.vl.update()
def bends(P):
    out = []
    for k in range(1, len(BODY)):
        d1 = P[BODY[k]] - P[BODY[k - 1]]; d2 = (P[CH[CH.index(BODY[k]) + 1]] if CH.index(BODY[k]) + 1 < len(CH) else P[BODY[k]]) - P[BODY[k]]
        if np.linalg.norm(d2) < 1e-9: continue
        out.append(round(math.degrees(math.acos(max(-1.0, min(1.0, float(d1 @ d2) / np.linalg.norm(d1) / np.linalg.norm(d2))))), 1))
    return out
def smooth(a, b, n):
    t = np.linspace(0, 1, n + 1)[1:]; s = t * t * (3 - 2 * t); return [a + x * (b - a) for x in s]
class Clk:
    t = 0.0
def drag(targets, pins, mid=None, hold_ms=0, release_after=True):
    P0, _ = R.joint_world(); pose = R.read_pose()[0]; clk = Clk(); sess = pp.DragSession(R, SOLV, "fk", pinned=[]).press(pose.copy(), TIP, pin_specs=pins, locks=[], authored=False)
    if hasattr(sess, "clock_fn"): sess.clock_fn = lambda: clk.t / 1000.0
    prev = P0.copy(); fr = []
    for k, t in enumerate(targets):
        clk.t += 16.7
        if mid and k == mid[0]: mid[1](sess)
        sess.step(R.to_world(t)); P, _ = R.joint_world(); fr.append(float((np.linalg.norm(P - prev, axis=1)).max() / MM)); prev = P
    return sess, clk, fr, P0
CAPS = {}; FACES = [None]
def mesh_now():
    dg = bpy.context.evaluated_depsgraph_get(); out = []; tris = []; off = 0
    for n in R.map["meshes"]:
        ob = bpy.data.objects[n].evaluated_get(dg); me = ob.data; k = len(me.vertices); a = np.empty(k * 3, np.float32); me.vertices.foreach_get("co", a)
        Mo = np.array(bpy.data.objects[n].matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
        if FACES[0] is None: me.calc_loop_triangles(); tris.append(np.array([t.vertices[:] for t in me.loop_triangles], int) + off)
        off += k
    if FACES[0] is None: FACES[0] = np.concatenate(tris)
    return np.concatenate(out)
def cap(name, X0, P0, tg):
    CAPS[name + "|X0"] = X0.astype(np.float32); CAPS[name + "|X1"] = mesh_now().astype(np.float32); CAPS[name + "|P0"] = np.asarray(P0, np.float32); CAPS[name + "|P1"] = R.joint_world()[0].astype(np.float32); CAPS[name + "|extra"] = np.asarray([tg], np.float32)
rows = {}
def rec(n, **kw): rows[n] = kw; print("ROW", n, json.dumps(kw, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)), flush=True)
root_pin = [dict(joint=ROOTN, kind="loc")]
if "bend" in TESTS:
    for f, deg in ((0.5, 90), (0.7, 60)):
        reset(); X0_ = mesh_now(); P0 = R.joint_world()[0]; a = P0[TIP]; tg = P0[0] + f * L * K * (math.cos(math.radians(deg)) * a0 + math.sin(math.radians(deg)) * perp)
        sess, clk, fr, _ = drag(smooth(a, tg, 40), root_pin); [sess.settle() for _ in range(3)]; res = sess.release(); P1 = R.joint_world()[0]
        b = bends(P1); cap("bend%.1f_%d" % (f, deg), X0_, P0, tg)
        rec("bend_%.1fL_%d" % (f, deg), bends_deg=b, bend_max=max(b), bend_spread=round(float(np.std(b)), 1), miss_mm=round(float(np.linalg.norm(P1[TIP] - tg) / MM), 1), max_frame_mm=round(max(fr), 1), step_ms=None)
if "wide" in TESTS:
    for f, deg in ((1.5, 90), (1.5, 45)):
        reset(); X0_ = mesh_now(); P0 = R.joint_world()[0]; a = P0[TIP]; dirv = (math.cos(math.radians(deg)) * a0 + math.sin(math.radians(deg)) * perp); tg = P0[0] + f * L * K * dirv
        sess, clk, fr, _ = drag(smooth(a, tg, 50), root_pin); [sess.settle() for _ in range(4)]; res = sess.release(); P1 = R.joint_world()[0]
        cap("wide%.1f_%d" % (f, deg), X0_, P0, tg); v = P1[TIP] - P1[0]; reach = float(np.linalg.norm(v) / (L * K)); ang = math.degrees(math.acos(max(-1, min(1, float(v @ dirv) / np.linalg.norm(v)))))
        rec("wide_%.1fL_%d" % (f, deg), reach_fraction=round(reach, 3), angle_off_deg=round(ang, 1), max_frame_mm=round(max(fr), 1), pops=sum(1 for x in fr if x > 40.0))
if "fade" in TESTS:
    for wait in (0, 50, 150, 300, 600, 1000):
        reset(); P0 = R.joint_world()[0]; a = P0[TIP]; tg = P0[0] + 0.7 * L * K * (math.cos(math.radians(60)) * a0 + math.sin(math.radians(60)) * perp)
        pins = root_pin + [dict(joint=S.names[MIDJ], kind="loc")]
        path = smooth(a, tg, 40) + [tg] * 3
        sess, clk, fr, _ = drag(path, pins, mid=(len(path) - 1, lambda s: s.clear_pin(S.names[MIDJ])))
        P_before = R.joint_world()[0].copy(); creep = []
        n_w = int(round(wait / 16.7))
        for q in range(n_w):
            clk.t += 16.7; sess.settle(); sess.polish()
        P_wait = R.joint_world()[0].copy(); rel = sess.release(); P1 = R.joint_world()[0]
        rec("fade_wait_%d" % wait, creep_before_release_mm=round(float(np.linalg.norm(P_wait - P_before, axis=1).max() / MM), 1), release_jump_mm=round(float(np.linalg.norm(P1 - P_wait, axis=1).max() / MM), 1), total_mm=round(float(np.linalg.norm(P1 - P_before, axis=1).max() / MM), 1))
json.dump(dict(code=CODE, map=mp, L=L, tip=S.names[TIP], mid=S.names[MIDJ], rows=rows), open(OUT, "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
if CAPS and OPT.get("caps"):
    CAPS["FACES"] = FACES[0]; CAPS["parent"] = S.parent; CAPS["K"] = np.array([K]); np.savez_compressed(OPT["caps"], **CAPS)
print("DONE")
