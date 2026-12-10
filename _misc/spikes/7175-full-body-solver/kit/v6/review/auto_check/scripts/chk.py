"""check_map.run on the open file with an INDEPENDENT before/after comparison of the whole pose state.
-- <map> <out json> <tmp dir>
Own snapshot (not rigtools.snap_all): per pose bone matrix_basis (16 floats), loc/rot/scale, rotation_mode, all custom properties (any type, arrays as lists, strings),
constraint influence / mute / enabled / custom props, bone (data) custom props, object custom props, object location/rotation, selection/active."""
import sys, os, json, time
CODE = os.environ["PUPPET_CODE"].replace("\\", "/")
for p_ in (CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy, numpy as np
import puppet as pp
import check_map
A = sys.argv[sys.argv.index("--") + 1:]
MAP, OUT, TMP = A[0], A[1], A[2]
os.makedirs(TMP, exist_ok=True)


def cp(o):
    d = {}
    try: ks = list(o.keys())
    except Exception: return d
    for k in ks:
        v = o[k]
        try: d[k] = v.to_list() if hasattr(v, "to_list") else (list(v) if hasattr(v, "__len__") and not isinstance(v, str) else v)
        except Exception: d[k] = repr(v)
        if not isinstance(d[k], (int, float, str, bool, list, type(None))): d[k] = repr(d[k])
    return d


def snap():
    s = {}
    for ob in bpy.data.objects:
        if ob.type != 'ARMATURE': continue
        s["OB:" + ob.name] = dict(props=cp(ob), loc=tuple(ob.location), rot=tuple(ob.rotation_euler), mw=[tuple(r) for r in ob.matrix_world], mode=ob.mode)
        for p in ob.pose.bones:
            s[ob.name + "/" + p.name] = dict(mb=[tuple(r) for r in p.matrix_basis], loc=tuple(p.location), q=tuple(p.rotation_quaternion), e=tuple(p.rotation_euler), aa=tuple(p.rotation_axis_angle),
                                              sc=tuple(p.scale), rm=p.rotation_mode, props=cp(p), bprops=cp(p.bone), hide=p.bone.hide,
                                              cons=[(c.name, c.type, float(getattr(c, "influence", 1.0)), bool(c.mute), bool(getattr(c, "enabled", True)), cp(c)) for c in p.constraints])
        s["ACT:" + ob.name] = (ob.animation_data.action.name if ob.animation_data and ob.animation_data.action else None)
    return s


def flat(x, pre=""):
    if isinstance(x, dict):
        for k, v in x.items(): yield from flat(v, pre + "/" + str(k))
    elif isinstance(x, (list, tuple)) and x and not isinstance(x[0], str):
        for i, v in enumerate(x): yield from flat(v, pre + "[%d]" % i)
    else: yield pre, x


def diff(a, b):
    fa, fb = dict(flat(a)), dict(flat(b)); bad = []; mx = 0.0
    for k in set(fa) | set(fb):
        x, y = fa.get(k), fb.get(k)
        if x == y: continue
        if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool):
            d = abs(x - y)
            if d > 0: mx = max(mx, d); bad.append((k, x, y))
        else: bad.append((k, x, y))
    return bad, mx


R = pp.Rig(MAP, TMP)
s0 = snap()
t0 = time.time()
err = None; res = None
try: res = check_map.run(R)
except Exception as e:
    import traceback; traceback.print_exc(); err = repr(e)
bpy.context.view_layer.update()
s1 = snap()
bad, mx = diff(s0, s1)
summ = dict(map=os.path.basename(MAP), crashed=err, seconds=round(time.time() - t0, 1), kit_restored_flag=(res or {}).get("restored"), my_diff_count=len(bad), my_diff_max=mx,
            my_diff_first=[(k, str(x)[:60], str(y)[:60]) for k, x, y in bad[:12]], problems=(res or {}).get("problems"), warnings=(res or {}).get("warnings"), notes=(res or {}).get("notes"),
            stopped=(res or {}).get("stopped"))
if res:
    for k in res:
        if isinstance(res[k], dict) and "verdict" in res[k]: summ[k] = dict(verdict=res[k]["verdict"], **{kk: vv for kk, vv in res[k].items() if kk in ("per_joint_bad", "rot_max_deg", "mm_max", "n", "bad", "worst")})
        elif k in ("twist_check", "roundtrip_check", "straight_at_rest") or "verdict" in str(k): summ[k] = res[k]
    summ["keys"] = list(res.keys())
json.dump(dict(summary=summ, full=res), open(OUT, "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
print("CHK", json.dumps(summ, default=str)[:3000])
print("CHK DONE")
