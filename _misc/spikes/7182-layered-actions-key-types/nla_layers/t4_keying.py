import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
reset()
rig = new_armature("Rig", 1)
pb = rig.pose.bones["b0"]
rig.animation_data_create(); ad = rig.animation_data
P = 'pose.bones["b0"].'
FR = 50

def rot_eq(a, b, tol=1e-3):
    qa, qb = Quaternion(a).normalized(), Quaternion(b).normalized()
    return abs(qa.dot(qb)) > 1 - tol

KINDS = {
 # kind: (rna attr, n, base value, wanted value)
 'location':  ('location', 3, (1.0, 0.5, 0.0), (3.0, 2.0, 1.0)),
 'euler':     ('rotation_euler', 3, (0.3, 0.1, 0.0), (0.7, -0.2, 0.4)),
 'quaternion':('rotation_quaternion', 4, tuple(Quaternion((0,0,1),0.6)), tuple(Quaternion((1,0,0),0.9))),
 'scale':     ('scale', 3, (2.0, 1.5, 1.0), (3.0, 1.0, 2.0)),
}
def clear():
    if ad.use_tweak_mode: ad.use_tweak_mode = False
    for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
    ad.action = None

def build(kind, blend, infl, upper=None, layer_neutral=None):
    """base REPLACE strip, layer strip (blend, infl) with neutral keys at frame 1 and 100, optional upper layer."""
    clear()
    attr, n, base, wanted = KINDS[kind]
    path = P + attr
    base_act, bs = make_action("base_"+kind, rig, {(path, i): base[i] for i in range(n)})
    neutral = {'ADD':[0]*n, 'SUBTRACT':[0]*n}
    if attr == 'rotation_quaternion': neu = (1,0,0,0)
    elif attr == 'scale': neu = (1,1,1) if blend == 'COMBINE' else ((0,0,0) if blend in ('ADD','SUBTRACT') else (1,1,1))
    else: neu = (0,)*n
    if blend == 'MULTIPLY': neu = (1,)*n
    if blend == 'REPLACE': neu = base
    if layer_neutral is not None: neu = layer_neutral
    lay_act, ls = make_action("layer_"+kind, rig, {(path, i): [(1, neu[i]), (100, neu[i])] for i in range(n)})
    add_strip(ad, base_act, bs, start=1)
    tr, st = add_strip(ad, lay_act, ls, start=1, blend=blend, influence=infl, name="layer")
    up = None
    if upper:
        ub, uinf, uvals = upper
        uact, us = make_action("upper_"+kind, rig, {(path, i): uvals[i] for i in range(n)})
        utr, ust = add_strip(ad, uact, us, start=1, blend=ub, influence=uinf, name="upper")
        up = (utr, ust)
    return tr, st, up

def enter_tweak(tr, st, via='python', upper_eval=False):
    for t in ad.nla_tracks: t.select = False
    ad.nla_tracks.active = tr
    tr.select = True
    for t in ad.nla_tracks:
        for s in t.strips: s.select = False
    st.select = True
    if via == 'python':
        ad.use_tweak_mode = True
    return ad.use_tweak_mode

def run(label, kind, blend, infl, upper=None, upper_eval=False, expect_ok=True, via_python_key=True, layer_neutral=None):
    attr, n, base, wanted = KINDS[kind]
    tr, st, up = build(kind, blend, infl, upper, layer_neutral)
    ev(FR)
    pre = list(getattr(pb, attr))
    ok_enter = enter_tweak(tr, st)
    if not ok_enter:
        print("FAIL", label, "| could not enter tweak mode (use_tweak_mode stayed False); active strip needed"); return
    ev(FR)
    seen_in_tweak = list(getattr(pb, attr))
    setattr(pb, attr, wanted)
    try:
        keyed = pb.keyframe_insert(attr, frame=FR)
    except Exception as e:
        keyed = "EXC " + repr(str(e))
    ev(FR)
    after_key_tweak = list(getattr(pb, attr))
    ad.use_tweak_mode = False
    ev(FR)
    final = list(getattr(pb, attr))
    eq = rot_eq(final, wanted) if kind == 'quaternion' else close(final, wanted, 1e-3)
    status = "PASS" if eq else "FAIL"
    if not eq and not expect_ok: status = "EXPECTED-FAIL"
    # what key did it write?
    kv = None
    act = st.action
    cb = [c for c in act.layers[0].strips[0].channelbags if c.slot_handle == st.action_slot.handle][0]
    kv = [round(fc.evaluate(FR), 4) for fc in cb.fcurves if fc.data_path == P+attr and fc.array_index < n]
    print("%s %s | keyframe_insert=%s | pre=%s inTweakBeforeKey=%s wanted=%s afterKeyInTweak=%s finalAfterExit=%s | keyvalue_in_layer_action=%s" % (
        status, label, keyed, [round(x,4) for x in pre], [round(x,4) for x in seen_in_tweak], [round(x,4) for x in wanted],
        [round(x,4) for x in after_key_tweak], [round(x,4) for x in final], kv))
    return eq

print("== A. layer is the top strip, Python keyframe_insert in tweak mode")
for kind in KINDS:
    for blend in ('COMBINE', 'ADD'):
        for infl in (1.0, 0.5):
            run("A %s %s infl=%.1f" % (kind, blend, infl), kind, blend, infl)

print("== B. tweaked layer with ANOTHER track above (default tweak mode: upper tracks disabled while tweaking)")
for kind in ('location', 'euler', 'quaternion'):
    attr, n, base, wanted = KINDS[kind]
    uvals = {'location':(1.0,1.0,1.0), 'euler':(0.2,0.2,0.2), 'quaternion':tuple(Quaternion((0,1,0),0.5))}[kind]
    up_neutral_note = "upper COMBINE infl 1.0 offset"
    run("B %s layer COMBINE 1.0 + upper COMBINE (python setter, upper not evaluated)" % kind, kind, 'COMBINE', 1.0,
        upper=('COMBINE', 1.0, uvals), expect_ok=False)
print("   (B finals are expected to differ from wanted by the upper layer's offset: the key is made relative to the stack below the tweaked strip only)")

print("== C. cases that should refuse or give a wrong value")
run("C influence 0.0 COMBINE location", 'location', 'COMBINE', 0.0, expect_ok=False)
run("C MULTIPLY layer, base loc has zero comp (division by zero case)", 'location', 'MULTIPLY', 1.0, expect_ok=False)
run("C REPLACE layer infl=0.5 location", 'location', 'REPLACE', 0.5, expect_ok=True)
run("C REPLACE layer infl=1.0 location", 'location', 'REPLACE', 1.0, expect_ok=True)
run("C SUBTRACT layer infl=1.0 location", 'location', 'SUBTRACT', 1.0, expect_ok=True)
run("C MULTIPLY layer on scale infl=1.0", 'scale', 'MULTIPLY', 1.0, expect_ok=True)
run("C COMBINE on scale infl=0.5", 'scale', 'COMBINE', 0.5, expect_ok=True)
