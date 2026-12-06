import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
reset()
print("blend_type enum:", [(i.identifier, i.name) for i in bpy.types.NlaStrip.bl_rna.properties['blend_type'].enum_items])
print("extrapolation enum:", [i.identifier for i in bpy.types.NlaStrip.bl_rna.properties['extrapolation'].enum_items])

o = new_empty("O")
o["cp"] = 0.0
o.id_properties_ui("cp").update(default=2.0)   # custom property with a non-zero default
o["cp0"] = 0.0                                  # custom prop without default
o.animation_data_create()
ad = o.animation_data

def qmul(a, b): return Quaternion(a) @ Quaternion(b)
def qpow(q, i):
    q = Quaternion(q).normalized()
    ax, an = q.to_axis_angle()
    return Quaternion(ax, an * i)

kinds = {
 # name: (path, n, lowerVals, upperVals, base(default))
 'location':       ("location", 3, [1.0, 2.0, 3.0], [0.5, -1.0, 4.0], [0, 0, 0]),
 'euler':          ("rotation_euler", 3, [0.3, 0.2, 0.1], [0.1, 0.4, -0.2], [0, 0, 0]),
 'quaternion':     ("rotation_quaternion", 4, list(Quaternion((0, 0, 1), 0.6)), list(Quaternion((1, 0, 0), 0.8)), [1, 0, 0, 0]),
 'axis_angle':     ("rotation_axis_angle", 4, [0.5, 0, 0, 1], [0.2, 0, 0, 1], [0, 0, 0, 0]),
 'scale':          ("scale", 3, [2.0, 1.5, 3.0], [1.5, 2.0, 0.5], [1, 1, 1]),
 'custom_default2':('["cp"]', 1, [3.0], [5.0], [2.0]),
 'custom_nodefault':('["cp0"]', 1, [3.0], [5.0], [0.0]),
}
def predict(kind, mode, lower, upper, base, infl):
    n = len(lower)
    if mode == 'REPLACE':  return [l*(1-infl)+u*infl for l,u in zip(lower, upper)]
    if mode == 'ADD':      return [l+u*infl for l,u in zip(lower, upper)]
    if mode == 'SUBTRACT': return [l-u*infl for l,u in zip(lower, upper)]
    if mode == 'MULTIPLY': return [infl*l*u+(1-infl)*l for l,u in zip(lower, upper)]
    if mode == 'COMBINE':
        if kind == 'quaternion':
            return list(qmul(Quaternion(lower).normalized(), qpow(upper, infl)))
        if kind == 'scale':
            return [l*pow(u/(b if b else 1), infl) for l,u,b in zip(lower, upper, base)]
        return [l+(u-b)*infl for l,u,b in zip(lower, upper, base)]

def getv(kind, path, n):
    if path.startswith('['): return [o[path[2:-2]]]
    return list(getattr(o, path))

results = {}
for kind, (path, n, lower, upper, base) in kinds.items():
    for k in list(ad.nla_tracks): ad.nla_tracks.remove(k)
    lo, lslot = make_action("lo_"+kind, o, {(path, i): lower[i] for i in range(n)})
    up, uslot = make_action("up_"+kind, o, {(path, i): upper[i] for i in range(n)})
    add_strip(ad, lo, lslot)
    tr, st = add_strip(ad, up, uslot, blend='REPLACE')
    for infl in (1.0, 0.5):
        for mode in ('REPLACE', 'ADD', 'SUBTRACT', 'MULTIPLY', 'COMBINE'):
            st.blend_type = mode; set_influence(st, infl)
            ev(10)
            m = getv(kind, path, n)
            p = predict(kind, mode, lower, upper, base, infl)
            ok = verdict("%s %s infl=%.1f" % (kind, mode, infl), m, p, 1e-3)
            results[(kind, mode, infl)] = ok
print("SUMMARY: %d/%d predictions matched" % (sum(results.values()), len(results)))
print("failed:", [k for k, v in results.items() if not v])
