"""Review test 7: is 10 % a safe limit? Break a right guess in one place at a time and see what the built-in test snap says. Usage: --"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import copy
from rv_lib import *
rig = get_rig(); g = rig_guess.guess(rig); P = rig_guess.Probe(rig); P.snapshot(); passed = total = 0
big = [l for l in g["limbs"] if l["status"] == "guessed" and not l["kind"].startswith("small")]
def test(l, what, **k):
    global passed, total
    m = copy.deepcopy(l); m.update(k); h = {"limbs": [m]}
    try: v = rig_guess.self_check(P, h, 0)
    except Exception as e: v = "error " + type(e).__name__
    total += 1; ok = isinstance(v, float) and v <= 10; passed += ok
    if ok or isinstance(v, str): print("T7", engine, l["side"], l["kind"], what, "->", v, "(right guess %s)" % l["self_check_pct"], "OFFERED" if ok else "")
engine = os.path.basename(bpy.data.filepath)
for l in big[:1] + big[-1:]:
    other = next(o for o in big if o["kind"] == l["kind"] and o["side"] != l["side"]) if len(big) > 1 else None
    L = l["length_m"]; tip = P.tail[l["solver_chain"][-1]]
    for c in sorted((c for c in P.controls if (P.head[c] - tip).length < .4 * L and c != l["ik_control"] and c not in l["fk_controls"]), key=lambda c: (P.head[c] - tip).length)[:12]: test(l, "IK control is " + c, ik_control=c)
    test(l, "no pole", pole_control=None, pole_role=None)
    test(l, "values swapped", ik_value=l["fk_value"], fk_value=l["ik_value"])
    if len(l["fk_controls"]) > 3: test(l, "toe left out", fk_controls=l["fk_controls"][:3], deform=l["deform"][:3], result=l["result"][:3], ik_extra={})
    test(l, "FK hand left out", fk_controls=l["fk_controls"][:2] + [None] + l["fk_controls"][3:])
    if l["ik_extra"]: test(l, "toe control in IK left out", ik_extra={})
    if other:
        test(l, "pole of the other side", pole_control=other["pole_control"]); test(l, "IK control of the other side", ik_control=other["ik_control"])
        test(l, "switch of the other side", switch_bone=other["switch_bone"], switch_prop=other["switch_prop"]); test(l, "FK controls of the other side", fk_controls=other["fk_controls"])
print("T7 TOTAL", engine, "broken guesses", total, "still offered", passed)
