"""draws the sidebar panel against a recording stand-in layout (no GPU, no window) and the overlay data path; checks: no exception, the Contacts list rows, no offer / hold buttons. -- <out>"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/p59")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/scenes"))
import h59, json, bpy
import tentacle_wall as TW
G = h59.init("tube", sys.argv[sys.argv.index("--") + 1]); PW = G["PW"]; TW.build(G)
LOG = []
class Lay:
    def __init__(s, name="L"): s.n = name
    def __getattr__(s, k):
        def f(*a, **kw):
            LOG.append((k, a[:1], {x: kw[x] for x in ("text", "icon") if x in kw}))
            if k in ("operator",): return type("Op", (), {})()
            return Lay(k)
        return f
    enabled = True; use_property_split = True
class Self:
    layout = Lay()
    def _contacts_box(self, L, c, P): return PW.VIEW3D_PT_puppet_w5._contacts_box(self, L, c, P)
ctx = bpy.context
PW.VIEW3D_PT_puppet_w5.draw(Self(), ctx)
texts = [kw.get("text") for k, a, kw in LOG if kw.get("text")]; ops = [a[0] for k, a, kw in LOG if k == "operator"]
res = dict(labels=[t for t in texts if t][:60], operators=sorted(set(ops)), has_offer_buttons=any(o in ("puppet.hold", "puppet.hold_remove", "puppet.range") for o in ops), contacts_rows=[t for t in texts if t and "frames" not in t and ("-" in t and "t12" in t)])
print("UI", json.dumps(res)); h59.dump("ui.json", res)
# overlay data: the contacts the overlay draws and the marker at the plant while scrubbing inside the contact
E = G["E"]; C = G["C"]; cl = E.cache_list(); print("UI contacts", [(c["jn"], c["a"], c["b"], c["method"]) for c in cl])
for f in (10, 20, 30, 45):
    h59.at(f); PW.CORE.check_pins("frame"); print("UI frame", f, "pin at plant:", "t12.tip" in C.pins and C.pins["t12.tip"]["loc"] is not None)
