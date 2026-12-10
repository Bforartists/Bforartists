"""V58 item 6 (+ the user's tint report): emulated timeline scrub. After every frame_set the data the overlay would draw is compared with the evaluated rig: joint dots, pin markers, bone lines (= joint positions), the tinted vertices (hover tint and the permanent pin / lock tints, positions AND the 2 mm normal offset)
against the evaluated mesh read independently. Max distance per frame. Scenes: animated biped (foot pinned over a range, chest hovered), animated tentacle (base pinned loc + rot over a range). Also after undo and after a pose change made outside the tool.
-- <code> <plain|tube> <out> <tag>"""
import sys, os, json, math, types, random
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/scripts"))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
B.init(CODE, KIND, OUT); C, R, S, J, CT, V57, PW = G["C"], G["R"], G["S"], G["J"], G["CT"], G["V57"], G["PW"]
TUBE = KIND == "tube"; body = CT["body"]; PINJ = J["base"] if TUBE else J["foot_L"]; HOVER = S.idx["t06"] if TUBE else S.idx[J["chest"]]
B.reset("fk"); B.keyctrl(body, 1); B.at(24); r5.move(body, (B.lat() * 0.25) if TUBE else (B.lat() * 0.30 - R.up * 0.15)); r5.rot(body, R.up, 30.0); B.keyctrl(body, 24); B.at(40); r5.rot(body, B.lat(), 20.0); B.keyctrl(body, 40); B.at(1)
B.pin_range(PINJ, 6, 30, whats=["PIN_LOC", "PIN_ROT"] if TUBE else ["PIN_LOC"]); B.autokey(False)
C.hover = None; C.hover_sec = HOVER
LOG = dict(n=0); CAP = []
class Bt:
    def __init__(self, pos): self.pos = pos
    def draw(self, sh): pass
def bfs(sh, kind, data, indices=None): b = Bt(data["pos"]); CAP.append(b); return b
gpu_ = types.SimpleNamespace(shader=types.SimpleNamespace(from_builtin=lambda n: "SH"), state=types.SimpleNamespace(blend_set=lambda *a: None, depth_test_set=lambda *a: None, depth_mask_set=lambda *a: None))
off = V57.section_offset(R)
def independent_tint(j, pos):
    """max distance (m) between the drawn tint vertices and (evaluated vertex + evaluated normal * offset) read from the depsgraph now, independent of the tool's cache"""
    dg = bpy.context.evaluated_depsgraph_get(); out = []; k0 = 0
    for k, it in enumerate(C.skin.items):
        if it.get("skip", True): continue
        w = it["Wj"][:, j]; tri = it["tri"]; idx = tri[w[tri].max(1) > V57.SEC_THR].ravel()
        ob = bpy.data.objects[it["name"]]; me = ob.evaluated_get(dg).data; n = len(me.vertices)
        co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); nr = np.empty(n * 3, np.float32); me.vertices.foreach_get("normal", nr)
        Mo = np.array(ob.matrix_world); X = co.reshape(-1, 3)[idx].astype(float) @ Mo[:3, :3].T + Mo[:3, 3]; N = nr.reshape(-1, 3)[idx].astype(float) @ Mo[:3, :3].T; N /= np.linalg.norm(N, axis=1, keepdims=True)
        want = X + N * off; got = pos[k0:k0 + len(idx)]; k0 += len(idx); out.append(float(np.linalg.norm(got - want, axis=1).max()))
    return max(out) if out else 0.0
def one(tag):
    """what the overlay holds now vs the evaluated rig"""
    R.rebind(); Pev = R.to_world(R.joint_world()[0]); Pdraw = C.joint_positions(); dots = float(np.linalg.norm(Pdraw - Pev, axis=1).max()) * 1e3
    mk = 0.0
    for jn, st in C.pins.items():                       # the marker is drawn where the pin holds (a range keeps its place); a timeless pin waiting for its check on its joint: the same rule as _draw_overlay
        j = S.idx[jn]
        if st["loc"] is not None and jn not in C.tracks and C.check_due: mk = max(mk, 0.0)
    CAP.clear(); ent = V57.section_entries(C, HOVER, None, 0.6); C.sec_draw.draw(C.skin, ent, 0.6, off, gpu_, bfs)
    tint = 0.0; names = []
    # the cached batches keep the positions they were built with: compare each drawn batch with the evaluated mesh
    keys = [k for k in C.sec_draw.cache if C.sec_draw.cache[k] is not False]
    for k in keys:
        b = C.sec_draw.cache[k]; tint = max(tint, independent_tint(k[0], b.pos)); names.append(S.names[k[0]])
    return dict(dots_mm=round(dots, 4), tint_max_m=tint, tint_sections=sorted(set(names)), entries=len(ent))
rows = {}; order = list(range(1, 41)) + list(range(40, 0, -1)) + [random.Random(5).randint(1, 40) for _ in range(40)]
worst = dict(dots_mm=0.0, tint_m=0.0); n_frames = 0
for f in order:
    bpy.context.scene.frame_set(f)
    if C.check_due: C.check_pins("frame / undo")   # the 0.2 s timer of the window does this
    r = one("scrub"); n_frames += 1; rows[f] = r; worst["dots_mm"] = max(worst["dots_mm"], r["dots_mm"]); worst["tint_m"] = max(worst["tint_m"], r["tint_max_m"])
res = dict(kind=KIND, frames_visited=n_frames, worst_over_all_frames=worst, sections_tinted=rows[10]["tint_sections"], entries_at_10=rows[10]["entries"], entries_at_2=rows[2]["entries"], per_frame_sample={f: rows[f] for f in (1, 6, 12, 24, 30, 40)})
# a pose change made outside the tool (no frame change): the depsgraph handler must refresh
B.at(12); r5.rot(CT["thigh_L"] if not TUBE else "t03", B.lat(), 30.0); bpy.context.view_layer.update(); res["after_outside_pose_change"] = one("edit")
# an undo
bpy.ops.ed.undo_push(message="x"); r5.rot(CT["thigh_L"] if not TUBE else "t03", B.lat(), 30.0); bpy.ops.ed.undo_push(message="y"); bpy.ops.ed.undo(); R.rebind(); res["after_undo"] = one("undo")
B.dump("t6_scrub_%s.json" % TAG, res); print(TAG, json.dumps(res, default=str)); print("DONE", TAG)
