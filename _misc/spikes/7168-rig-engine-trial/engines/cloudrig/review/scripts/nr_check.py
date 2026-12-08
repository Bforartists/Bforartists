"""Hand check of the harness 'no_response' driver families on any CloudRig file (no add-on, scripts off).
Counter-rotate: read driven value in FK mode after turning the first FK control about Y, and in IK mode after moving the pole.
Limit Distance: scale the bones whose .length the driver reads by 1.1 on Y."""
import bpy, sys, os, math, re
sys.path.insert(0, os.path.dirname(__file__))
import rv_common as C
out = C.args()[0]
R = C.find_rig(); P = R.pose.bones
res = {"addon_registered": "bl_ext.user_default.cloudrig" in bpy.context.preferences.addons, "checks": []}


def upd():
    R.update_tag(); bpy.context.view_layer.update()


def val(path):
    ev = R.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return ev.path_resolve(path)


def rot_y(pb, a):
    if pb.rotation_mode == 'QUATERNION':
        from mathutils import Quaternion
        pb.rotation_quaternion = Quaternion((0, 1, 0), a)
    elif pb.rotation_mode == 'AXIS_ANGLE':
        pb.rotation_axis_angle = (a, 0, 1, 0)
    else:
        e = pb.rotation_euler.copy(); e[1] = a; pb.rotation_euler = e


def reset():
    for pb in P:
        pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
        pb.rotation_axis_angle = (0, 0, 1, 0)


props = P["Properties"] if "Properties" in P else None
for fc in R.animation_data.drivers:
    dp = fc.data_path
    if "Counter-Rotate" in dp:
        m = re.match(r'pose\.bones\["STR-([A-Za-z]+)_1\.(L|R)"\]', dp)
        base, side = m.group(1), m.group(2)
        limb = [k for k in props.keys() if k.startswith("ik_") and not k.startswith(("ik_pole", "ik_stretch", "ik_parents"))]
        # find the IK switch of this limb from the constraint influence drivers of the ORG bone
        sw = None
        for f2 in R.animation_data.drivers:
            if f2.data_path.startswith('pose.bones["%s.%s"].constraints' % (base, side)) and 'influence' in f2.data_path:
                for v in f2.driver.variables:
                    p = v.targets[0].data_path
                    if '"ik_' in p:
                        sw = re.search(r'\["(ik_[^"]+)"\]', p).group(1)
        r = {"driver": dp, "switch": sw}
        reset(); props[sw] = 0.0; upd(); r["fk_rest"] = round(val(dp), 5)
        rot_y(P["FK-%s.%s" % (base, side)], 0.4); upd(); r["fk_first_control_rotY_0.4rad"] = round(val(dp), 5)
        reset(); props[sw] = 1.0; upd(); r["ik_rest"] = round(val(dp), 5)
        pole = [n for n in P.keys() if n.startswith("POLE-") and n.endswith("." + side) and not n.startswith("POLE-LINE")]
        # pick the pole of this limb: the IK constraint pole target of the chain containing base
        polename = None
        for pb in P:
            for c in pb.constraints:
                if c.type == 'IK' and c.pole_subtarget and pb.name.endswith("." + side) and pb.parent and pb.parent.name == "IK-M-%s.%s" % (base, side):
                    polename = c.pole_subtarget
        r["pole"] = polename
        if polename:
            P[polename].location = (0.1, 0, 0); upd(); r["ik_pole_x_0.1m"] = round(val(dp), 5)
            P[polename].location = (0.3, 0, 0); upd(); r["ik_pole_x_0.3m"] = round(val(dp), 5)
        reset(); props[sw] = 1.0; upd()
        res["checks"].append(r)
    elif dp.endswith('constraints["Limit Distance"].distance'):
        r = {"driver": dp, "reads": []}
        reset(); upd(); r["rest"] = round(val(dp), 5)
        for v in fc.driver.variables:
            for t in v.targets[:1]:
                m = re.match(r'pose\.bones\["([^"]+)"\]\.length', t.data_path or "")
                if m:
                    r["reads"].append(m.group(1)); P[m.group(1)].scale = (1, 1.1, 1)
        upd(); r["after_scaleY_1.1"] = round(val(dp), 5)
        reset(); upd()
        res["checks"].append(r)
for k in res["checks"]:
    print(k)
C.dump(res, out)
