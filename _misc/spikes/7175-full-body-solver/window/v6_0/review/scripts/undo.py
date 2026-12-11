"""REVIEW v6.0 item 9: random sessions with undo / redo, Layer method, headless (bpy.ops.ed.undo_push / ed.undo / ed.redo work in background, as in the v5.4-v5.6 reviews).
-- <plain|steps> <out> <tag> <n sessions> <ops> [seed0] [policy=ENTER|ALWAYS]
Ops: puppet drag with Auto key (random joint and frame), P on a foot / hand (contact on or off), a normal-mode rotate + key (tool left and entered again), list delete of a contact, Rebuild all,
the ALWAYS timer ticks (policy ALWAYS); every op is followed by one undo push (the window's operators have the UNDO flag; the timer has none).
After every undo / redo the state must equal the state recorded for that step: the animator's action (every key), the layer action (every key), NLA track / mute / blend type, contacts, pins, the pose."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, json, time, random, math, numpy as np, bpy
from mathutils import Euler
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT, TAG, NSEQ, NOPS = A[0], A[1], A[2], int(A[3]), int(A[4]); SEED0 = int(A[5]) if len(A) > 5 and "=" not in A[5] else 0
OPT = dict(a.split("=", 1) for a in A[5:] if "=" in a); POL = OPT.get("policy", "ENTER")
G = rv.init(KIND, OUT); C, R, S, E, V60, LAY, PW = G["C"], G["R"], G["S"], G["E"], G["V60"], G["LAY"], G["PW"]
V60.set_policy(C, POL); rv.autokey(True)
if KIND == "plain":
    rv.sc().frame_start = 1; rv.sc().frame_end = 24
    for f in (1, 24): rv.at(f); rv.key_all(f)
nm = lambda s: next(n for n in S.names if n.endswith(s))
DRAG = [nm(x) for x in ("Hips", "Spine2", "LeftHand", "RightHand", "Head")]; PINJ = [nm(x) for x in ("LeftFoot", "RightFoot", "LeftHand")]
HAND = [it[0] for it in R.plan(C.mode)][1:6]; H = R.height_world


def snap():
    ob = rv.arm(); ad = ob.animation_data; tr, st, la = LAY.layer_parts(C)
    an = {k: tuple((f, round(v[0], 7), v[1]) for f, v in sorted(d.items())) for k, d in rv.adump().items()}
    ly = {k: tuple((f, round(v, 7)) for f, v in sorted(d.items())) for k, d in rv.ldump().items()}
    R.rebind(); pose = {c: tuple(round(x, 6) for t in R.snapshot([c])[c] for x in t) for c in [it[0] for it in R.plan(C.mode)]}
    return dict(anim=an, layer=ly, nla=(tr is not None, tr.mute if tr else None, ad.action_blend_type if ad else None, (st.frame_start, st.frame_end) if st else None),
                contacts=tuple((c["jn"], c["kind"], c["a"], c["b"]) for c in E.read()), pins=tuple(sorted(C.pins)), frame=rv.sc().frame_current, pose=pose)


def diff(a, b):
    out = []
    for k in ("nla", "contacts", "pins", "frame"):
        if a[k] != b[k]: out.append((k, str(a[k])[:80], str(b[k])[:80]))
    for k in ("anim", "layer"):
        if a[k] != b[k]:
            ks = [x for x in set(a[k]) | set(b[k]) if a[k].get(x) != b[k].get(x)]; out.append((k, len(ks), str(ks[:2])[:120]))
    if a["pose"] != b["pose"]:
        w = max(max(abs(p - q) for p, q in zip(a["pose"][c], b["pose"][c])) for c in a["pose"] if c in b["pose"]); out.append(("pose", round(w, 5)))
    return out


def push(msg): bpy.ops.ed.undo_push(message=msg)


SLICES = OPT.get("slices") == "1"
def run_slices():   # what the timer does between two user actions (no undo push of its own)
    n = 0
    while SLICES and getattr(E, "_rv_pending", False) and n < 400:
        if V60._rv_continue() is None: break
        n += 1
    return n


def op_drag(rng):
    f = rng.randint(rv.sc().frame_start, rv.sc().frame_end); rv.at(f); j = rng.choice(DRAG); d = np.array([rng.uniform(-1, 1) for _ in range(3)]); d = d / np.linalg.norm(d) * 0.04 * H
    rv.drag(j, d); return "drag %s@%d" % (j.split(":")[-1], f)


def op_pin(rng):
    f = rng.randint(rv.sc().frame_start, rv.sc().frame_end); rv.at(f); j = rng.choice(PINJ); t = rv.toggle(j); return "P %s@%d: %s" % (j.split(":")[-1], f, t[0][:30])


def op_hand(rng):
    rv.leave(); f = rng.randint(rv.sc().frame_start, rv.sc().frame_end); rv.at(f); c = rng.choice(HAND); rv.rot_ctrl(c, (1, 0, 0), rng.uniform(-15, 15)); rv.key_bone(c, f)
    if POL == "ALWAYS":
        for _ in range(8):
            if V60._timer_always() is None: break
    rv.enter(); return "normal-mode key %s@%d" % (c.split(":")[-1], f)


def op_delete(rng):
    cs = E.holding()
    if not cs: return None
    c = rng.choice(cs); V60.delete_contact(C, c); return "delete contact %s %d" % (c["jn"].split(":")[-1], c["a"])


def op_rebuild(rng): V60.rebuild_all(C); return "rebuild all"


OPS = [(op_drag, 0.30), (op_pin, 0.30), (op_hand, 0.2), (op_delete, 0.1), (op_rebuild, 0.1)]
res = []
for seq in range(NSEQ):
    rng = random.Random(SEED0 + seq); stack = [snap()]; labels = ["start"]; idx = 0; push("seq %d start" % seq); log = []; bad = []
    for n in range(NOPS):
        r = rng.random(); can_u = idx > 0; can_r = idx < len(stack) - 1
        if r < 0.22 and can_u: op = "undo"
        elif r < 0.30 and can_r: op = "redo"
        else: op = "act"
        try:
            if op in ("undo", "redo"):
                (bpy.ops.ed.undo if op == "undo" else bpy.ops.ed.redo)(); idx += -1 if op == "undo" else 1; R.rebind(); PW.tool_sync()
                d = diff(stack[idx], snap()); log.append(dict(op=op, to=labels[idx], diff=d))
                if d: bad.append(dict(n=n, op=op, to=labels[idx], diff=d))
                run_slices()
            else:
                x = rng.random(); acc = 0
                for fn, w in OPS:
                    acc += w
                    if x <= acc: break
                lab = fn(rng)
                if lab is None: continue
                push(lab); stack = stack[:idx + 1]; labels = labels[:idx + 1]; stack.append(snap()); labels.append(lab); idx += 1; log.append(dict(op=lab, slices=run_slices()))
        except Exception as e:
            import traceback; traceback.print_exc(); bad.append(dict(n=n, op=op, error=repr(e))); log.append(dict(op=op, error=repr(e)))
    res.append(dict(seq=seq, n_undo=sum(1 for x in log if x["op"] in ("undo", "redo")), bad=bad, log=log)); rv.log("SEQ", seq, "undo/redo", res[-1]["n_undo"], "bad", len(bad))
summ = dict(kind=KIND, code=rv.CODE, policy=POL, slices=SLICES, sequences=NSEQ, undo_redo_checks=sum(r["n_undo"] for r in res), mismatches=sum(len(r["bad"]) for r in res), kinds={})
for r in res:
    for b in r["bad"]:
        for d in b.get("diff", [("error",)]): summ["kinds"][d[0]] = summ["kinds"].get(d[0], 0) + 1
rv.dumpj("undo_%s.json" % TAG, dict(summary=summ, runs=res)); rv.log("UNDO", json.dumps(summ))
