"""REVIEW v6.3 item 3 (a, b, 3): End contact / P / O inside a contact: is the pressed frame held, label, status, Auto key on and off.  -- <out> <kind> """
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND = A[0], A[1]
G = rv.init(KIND, OUT); C, R, S, PW, V60 = G["C"], G["R"], G["S"], G["PW"], G["V60"]
res = dict(kind=KIND, cases=[]); L = lambda *a: print("END34", *a, flush=True)
def cl(): return sorted((c["jn"].split(":")[-1], c["kind"], c["a"], c["b"], c["e"], PW.contact_numbers(c)) for c in C.contacts.read() if c["kind"] in ("loc", "rot"))
def jp(jn, f): rv.at(f); R.rebind(); return np.array(R.to_world(R.joint_world()[0][S.idx[jn]])).copy() * 1e3
snap0 = C.snap_all()
c0 = [c for c in C.contacts.read() if c["kind"] == "loc"][0]; jn = c0["jn"]; a, e, b = c0["a"], c0["e"], c0["b"]; L("contact", jn, a, b, e)
plant = jp(jn, a)
def case(name, ak, f, how):
    rv.autokey(ak); rv.at(f); d0 = {k: float(np.linalg.norm(jp(jn, k) - plant)) for k in (f - 1, f, f + 1, f + 2)}
    rv.at(f)
    if how == "pie_end": msg = C.pie_do(jn, "END_CONTACT")
    elif how == "P": msg = C.toggle(jn, "PIN_LOC")
    elif how == "O": msg = C.toggle(jn, "PIN_ROT")
    elif how == "pie_remove": msg = C.pie_do(jn, "REMOVE_CONTACT")
    PW.CORE.contacts._cl_key = None
    d1 = {k: float(np.linalg.norm(jp(jn, k) - plant)) for k in (f - 1, f, f + 1, f + 2)}
    r = dict(case=name, autokey=ak, frame=f, how=how, msg=msg, contacts=cl(), dist_to_plant_mm_before={str(k): round(v, 4) for k, v in d0.items()}, dist_to_plant_mm_after={str(k): round(v, 4) for k, v in d1.items()}, step_f_to_f1_mm=round(float(np.linalg.norm(jp(jn, f + 1) - jp(jn, f))), 4))
    res["cases"].append(r); L(json.dumps(r)[:700])
    return r
def fresh():  # undo the keys of the previous case: reload the pristine keys through the saved blend copy is not possible here; the cases are run on separate processes via argv instead
    pass
SEL = A[3] if len(A) > 3 else "1"
cases = {"1": (False, a + 4, "pie_end"), "2": (True, a + 4, "P"), "3": (False, a + 4, "P"), "4": (False, a + 4, "O"), "5": (False, a, "P"), "6": (True, a, "P"), "7": (False, e, "pie_end"), "8": (False, e, "P"), "9": (True, a + 4, "O"), "10": (False, b, "P")}
cases.update({"11": (False, a + 4, "O"), "12": (True, a + 4, "O"), "13": (False, a + 1, "O")})
n = SEL
if n in ("11", "12", "13"): rv.autokey(False); rv.at(a + 1 if n != "13" else a); L("setup", C.pie_do(jn, "KEY_CONTACT_ROT")); plant = jp(jn, a)   # a rotation contact first (from a+1; case 13: from a: then O on its first frame)
case("case" + n, *cases[n])
rv.dumpj("end34_%s_%s.json" % (KIND, n), res)
