"""R1: frames and reference joints, both-sided ray hits, method floor and hand-drop errors, right arm, heavy biped,
inside test of every placed marker, timing. Own views (rv_common.PixView, pixels) and own jitter.
args: <light|heavy> <out json>"""
import os, sys, time, math, random, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
sys.path.insert(0, CODE)
import placement                      # the prototype's placement (under review)
import bfa_rig_drop as rd             # only data functions are used; nothing is registered here

subject, out_path = argv()[0], argv()[1]
NAME = {"light": "Light", "heavy": "Heavy"}[subject]
body = bpy.data.objects["BIPED " + NAME]
R = dict(subject=subject)

# ---------------------------------------------------------------- 1. reference joints and frames
ref = rig_joints(os.path.join(RIGS, "rigify__biped_%s.blend" % subject), "RIG BIPED " + NAME, "RGF BIPED " + NAME)
base = [Vector(v.co) for v in body.data.vertices]
R["frames"] = dict(
    body_matrix_translation=body.matrix_world.translation, body_rot_scale_identity=body.matrix_world.to_3x3() == Matrix.Identity(3),
    rig_arm_translation=ref["arm_matrix"].translation, rig_mesh_translation=ref["mesh_matrix"].translation,
    vertex_count_body=len(base), vertex_count_rig_mesh=len(ref["verts"]),
    max_vertex_diff_local_mm=max((a - b).length for a, b in zip(base, ref["verts"])) * 1000 if len(base) == len(ref["verts"]) else None,
    chain_checks={s: ref["J"][s + "_chain"] for s in "LR"},
    subsurf=[dict(obj=o.name, levels=m.levels, render_levels=m.render_levels) for o in bpy.context.scene.objects for m in o.modifiers if m.type == 'SUBSURF'])
to_mesh_local = ref["mesh_from_arm"]      # armature space -> rig mesh local (= body local after the vertex check)
R["frames"]["rig_mesh_parent"] = ref["mesh_parent"]
R["frames"]["mesh_from_arm_is_identity"] = all(abs(to_mesh_local[i][j] - (1.0 if i == j else 0.0)) < 1e-6 for i in range(4) for j in range(4))
MW = body.matrix_world
J = {s: {k: MW @ (to_mesh_local @ v) for k, v in ref["J"][s].items()} for s in "LR"}
JL = {s: {k: to_mesh_local @ v for k, v in ref["J"][s].items()} for s in "LR"}
R["joints_object_local"] = JL
# the template the operator would use: read from the asset file through the module's own reader
with bpy.data.libraries.load(os.path.join(WORK, "assets", "rig_parts.blend"), link=False) as (src, dst):
    dst.objects = ["Part Arm"]
part = dst.objects[0]
defn = rd.definition_from_object(part)
tpl_asset = rd.template_from(defn)
tpl_own = dict(root="shoulder", max_thickness=defn["max_thickness"], markers={k: JL["L"][k] - JL["L"]["shoulder"] for k in ("shoulder", "elbow", "wrist")})
R["template_asset_offsets"] = {k: v for k, v in tpl_asset["markers"].items()}
R["template_own_offsets"] = tpl_own["markers"]
R["proportion_diff_mm"] = {k: (tpl_asset["markers"][k] - tpl_own["markers"][k]).length * 1000 for k in ("elbow", "wrist")}
bpy.data.objects.remove(part)

dg = bpy.context.evaluated_depsgraph_get()
scene = bpy.context.scene
body_eval = body.evaluated_get(dg)

# ---------------------------------------------------------------- 2. both-sided hits (own random rays)
rng = random.Random(4471)
def cast_all(o, d, maxd=10.0):
    hits = []
    for _ in range(40):
        hit, loc, nor, face, obj, _m = scene.ray_cast(dg, o, d, distance=maxd)
        if not hit:
            break
        hits.append((loc.copy(), nor.dot(d), obj.name))
        o = loc + d * 1e-4
    return hits
rays = []
segs = [("upper", J["L"]["shoulder"], J["L"]["elbow"]), ("fore", J["L"]["elbow"], J["L"]["wrist"]),
        ("upper_R", J["R"]["shoulder"], J["R"]["elbow"]), ("torso", MW @ Vector((0, 0, 1.0)), MW @ Vector((0, 0, 1.3)))]
for name, a, b in segs:
    ax = (b - a).normalized()
    n = 0
    while n < 12:
        d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
        if abs(d.dot(ax)) > 0.7:            # keep rays crossing the segment at more than about 45 degrees
            continue
        p = a.lerp(b, rng.uniform(0.15, 0.85))
        h = cast_all(p - d * 3.0, d)
        rays.append(dict(seg=name, n_hits=len(h), signs=["in" if s < 0 else "out" for _l, s, _o in h], objects=sorted(set(o for _l, _s, o in h)),
                         alternate=all((h[i][1] < 0) == (i % 2 == 0) for i in range(len(h)))))
        n += 1
R["rays"] = dict(n=len(rays), even=sum(1 for r in rays if r["n_hits"] % 2 == 0 and r["n_hits"] > 0),
                 hit_count_hist={str(k): sum(1 for r in rays if r["n_hits"] == k) for k in sorted(set(r["n_hits"] for r in rays))},
                 alternating_in_out=sum(1 for r in rays if r["alternate"]), detail=rays)

# ---------------------------------------------------------------- 3. placement
def to_local(p):
    return MW.inverted() @ Vector(p)

def err(p, side, k):
    a, b = (JL[side]["shoulder"], JL[side]["elbow"]) if k != "wrist" else (JL[side]["elbow"], JL[side]["wrist"])
    q = to_local(p)
    ax = (b - a).normalized()
    v = q - JL[side][k]
    along = v.dot(ax)
    return (q - JL[side][k]).length * 1000, abs(along) * 1000, (v - ax * along).length * 1000

def jitter_pixels(view, pt, n, seed):
    """Gaussian aim error, sigma 4 mm per axis at the character, cut at 10 mm (re-drawn), in pixels."""
    g = random.Random(seed)
    mpp = view.metres_per_pixel(pt)
    xy0 = view.project(pt)
    out = []
    while len(out) < n:
        dx, dy = g.gauss(0, 0.004), g.gauss(0, 0.004)
        if dx * dx + dy * dy > 0.01 ** 2:
            continue
        out.append(((xy0[0] + dx / mpp, xy0[1] + dy / mpp), math.hypot(dx, dy) * 1000))
    return xy0, out

target = MW @ Vector((0, 0, 1.2))
modes = [("ortho", dict(persp=False)), ("persp5m", dict(persp=True, dist=5.0)), ("persp2.5m", dict(persp=True, dist=2.5))]
templates = {"asset": tpl_asset} if subject == "light" else {"asset": tpl_asset, "own": tpl_own}
table = {}
inside_all, inside_conf, chosen_objects = [0, 0], [0, 0], {}
for tname, tpl in templates.items():
    for mname, mk in modes:
        for vname, (cd, up) in view_set().items():
            view = PixView(target, cd, up, **mk)
            row = {}
            floor = {}
            for k in ("shoulder", "elbow", "wrist"):
                xy = view.project(J["L"][k])
                o, d = view.ray_at(xy)
                c, en, ex, th, obj, conf = placement.thickness_centre(dg, o, d, 20.0, None, tpl["max_thickness"])
                floor[k] = None if c is None else dict(total=err(c, "L", k)[0], thickness_mm=th * 1000, confident=conf, obj=obj.name)
            row["floor"] = floor
            xy0, jit = jitter_pixels(view, J["L"]["shoulder"], 20, zlib.crc32((vname + mname).encode()))
            ex = placement.place_part(dg, view, xy0, tpl)
            row["exact"] = dict(state=ex["state"], side=ex.get("side"), err={k: err(m["pos"], "L", k)[0] for k, m in ex["markers"].items()})
            per = {k: [] for k in ("shoulder", "elbow", "wrist")}
            across = {k: [] for k in per}
            states = {}
            aim = []
            for xy, aim_mm in jit:
                r = placement.place_part(dg, view, xy, tpl)
                states[r["state"]] = states.get(r["state"], 0) + 1
                aim.append(aim_mm)
                if r["object"] is not None:
                    chosen_objects[r["object"].name] = chosen_objects.get(r["object"].name, 0) + 1
                for k, m in r["markers"].items():
                    t, al, ac = err(m["pos"], "L", k)
                    per[k].append(t); across[k].append(ac)
                    if tname == "asset":
                        ins = is_inside(body_eval, m["pos"])[0]
                        inside_all[0] += bool(ins); inside_all[1] += 1
                        if m["confident"]:
                            inside_conf[0] += bool(ins); inside_conf[1] += 1
            row["jitter"] = {k: dict(median=stats(per[k]).get("median"), max=stats(per[k]).get("max"), across_median=stats(across[k]).get("median")) for k in per}
            row["states"] = states
            row["aim_mm_median"] = stats(aim).get("median")
            table["%s|%s|%s" % (tname, mname, vname)] = row
R["table"] = table
R["inside_asset_template"] = dict(all=inside_all, confident_only=inside_conf)
R["chosen_body_objects"] = chosen_objects

# ---------------------------------------------------------------- 4. right arm with the asset template (mirror path of the operator)
right = {}
for mname, mk in modes:
    for vname in ("front", "back", "q_front_charright", "top", "low_front_20up"):
        cd, up = view_set()[vname]
        view = PixView(target, cd, up, **mk)
        r = placement.place_part(dg, view, view.project(J["R"]["shoulder"]), tpl_asset)
        right["%s|%s" % (mname, vname)] = dict(state=r["state"], side=r.get("side"),
                                               err={k: err(m["pos"], "R", k)[0] for k, m in r["markers"].items()})
R["right_arm_exact"] = right

# ---------------------------------------------------------------- 5. timing (place_part, front persp)
view = PixView(target, (0, -1, 0), (0, 0, 1), persp=True)
xy = view.project(J["L"]["shoulder"])
ts = []
for i in range(41):
    t0 = time.perf_counter(); placement.place_part(dg, view, xy, tpl_asset); ts.append((time.perf_counter() - t0) * 1000)
R["timing_ms"] = dict(first=ts[0], median_next_40=stats(ts[1:])["median"], max_next_40=stats(ts[1:])["max"])
dump(out_path, R)
print("R1", subject, "frames", R["frames"]["max_vertex_diff_local_mm"], "rays even", R["rays"]["even"], "/", R["rays"]["n"],
      "inside", inside_all, inside_conf, "objects", chosen_objects, "timing", R["timing_ms"])
