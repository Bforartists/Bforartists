"""Review test 2: rigs built by hand here, each a way real rigs are wired. Truth is known because this script builds them.
Usage: -- <out name>"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json
from rv_lib import *


def build(name, limbs, body=True):
    """limbs: dicts(prefix, joints [4 points], case, prop, holder). Three chains per limb: skin, FK controls, IK solver"""
    arm = bpy.data.armatures.new(name); ob = bpy.data.objects.new(name, arm); bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); eb = arm.edit_bones
    def bone(n, h, t, par=None, deform=False):
        b = eb.new(n); b.head, b.tail = h, t; b.use_deform = deform
        if par: b.parent = eb[par]
        return b
    bone("root", (0, 0, 0), (0, 0.3, 0)); bone("skin_body", (0, 0, 1), (0, 0, 1.5), "root", True); bone("props", (0, -.5, 0), (0, -.3, 0), "root")
    for l in limbs:
        p, J = l["p"], [Vector(j) for j in l["J"]]; single = l["case"] == "single"
        for kind in (("S",) if single else ("S", "F", "M")):
            for i in range(len(J) - 1):
                bone(p + kind + str(i), J[i], J[i + 1], (p + kind + str(i - 1)) if i else ("root" if kind == "S" else "skin_body"), kind == "S")
        k = len(J) - 2                      # index of the end bone (hand)
        bone(p + "IK", J[k], J[k + 1], "root")
        n = (J[1] - J[0]).cross(J[2] - J[1]).normalized(); d = (J[k] - J[0]).normalized(); out = d.cross(n)
        if out.dot(J[1] - (J[0] + d * (J[1] - J[0]).dot(d))) < 0: out = -out
        bone(p + "POLE", J[1] + out * 0.5, J[1] + out * 0.6, "root")
    bpy.ops.object.mode_set(mode='POSE'); pb = ob.pose.bones
    for l in limbs:
        p, k, case = l["p"], len(l["J"]) - 2, l["case"]; single = case == "single"
        solver = pb[p + ("S" if single else "M") + str(k - 1)]
        c = solver.constraints.new('IK'); c.chain_count = k
        if case == "empty_target":
            e = bpy.data.objects.new(p + "target", None); bpy.context.collection.objects.link(e); e.location = l["J"][k]; c.target = e
        else:
            c.target, c.subtarget = ob, p + "IK"
            if not single:
                c.pole_target, c.pole_subtarget = ob, p + "POLE"
                best = min(range(-180, 180, 2), key=lambda a: (setattr(c, "pole_angle", math.radians(a)), bpy.context.view_layer.update(), (pb[p + "M1"].head - Vector(l["J"][1])).length)[-1])
                c.pole_angle = math.radians(best)
        holder = {"object": ob, "data": ob.data}.get(l.get("holder"), pb["props"])
        base = {"object": "", "data": ""}.get(l.get("holder"), 'pose.bones["props"]')
        def drive(con, prop, expr):
            if prop not in holder: holder[prop] = l.get("start", 0.0)
            f = con.driver_add("influence").driver; f.type = 'SCRIPTED'; v = f.variables.new(); v.name = "v"
            v.targets[0].id_type = 'ARMATURE' if l.get("holder") == "data" else 'OBJECT'
            v.targets[0].id = ob.data if l.get("holder") == "data" else ob
            v.targets[0].data_path = '%s["%s"]' % (base, prop); f.expression = expr
        ikx, fkx = {"inverted": ("1-v", "v"), "percent": ("v/100", "1-v/100")}.get(case, ("v", "1-v"))
        if single:
            drive(c, l["prop"], "v"); continue
        for i in range(k + 1):
            s = pb[p + "S" + str(i)]
            f = s.constraints.new('COPY_TRANSFORMS'); f.target, f.subtarget = ob, p + "F" + str(i)
            m = s.constraints.new('COPY_TRANSFORMS'); m.target, m.subtarget = ob, p + ("M" + str(i) if i < k else "IK")
            if case == "no_switch":
                m.influence = 1.0; continue
            drive(m, l["prop"] + ("_hand" if case == "two_props" and i == k else ""), ikx)
        if case != "empty_target": pass
    bpy.ops.object.mode_set(mode='OBJECT'); upd(ob); return ob


ARM = lambda s, x0=.2: [(s * x0, 0, 1.4), (s * (x0 + .3), .03, 1.4), (s * (x0 + .58), 0, 1.4), (s * (x0 + .68), 0, 1.4)]
TAIL = [(0, .1, 1), (0, .35, 1.05), (0, .6, 1.0), (0, .85, .95), (0, 1.0, .9)]
SPINE = [(0, 0, 1), (0, -.03, 1.2), (0, 0, 1.45), (0, 0, 1.6)]
one = lambda **k: [dict(dict(p="a_", J=ARM(1), case="plain", prop="blend"), **k)]
RIGS = {
    "one property, 1 is IK": one(), "one property, 1 is FK": one(case="inverted"), "blended by two properties": one(case="two_props"),
    "no switch, FK and IK chains": one(case="no_switch"), "switch on the object": one(holder="object"), "switch on the armature data": one(holder="data"),
    "switch on the object, now in IK": one(holder="object", start=1.0),
    "percent switch 0-100": one(case="percent"), "IK aims at an empty": one(case="empty_target"), "one chain, IK influence driven": one(case="single"),
    "both arms on one property": [dict(p="a_", J=ARM(1), case="plain", prop="blend"), dict(p="b_", J=ARM(-1), case="plain", prop="blend")],
    "names swapped left/right": [dict(p="arm.R.", J=ARM(1), case="plain", prop="FK"), dict(p="arm.L.", J=ARM(-1), case="plain", prop="FK2")],
    "tail with FK/IK": one(J=TAIL), "spine with FK/IK": one(J=SPINE), "integer switch": one(start=0), "toggle switch (true/false)": one(start=False)}
out = {}
for title, limbs in RIGS.items():
    rig = build("rig", limbs); before = channels(rig)
    try:
        g = rig_guess.guess(rig)
    except Exception as e:
        print("T2", title, "-> CRASH", type(e).__name__, e); out[title] = "crash %r" % e; bpy.data.objects.remove(rig); continue
    print("T2 ==", title, "->", g["messages"], "changed", changed(before, channels(rig)))
    rec = out[title] = {"messages": g["messages"], "limbs": []}
    rig_guess.write_description(rig, g); bpy.ops.object.mode_set(mode='POSE')
    for l in g["limbs"]:
        row = {k: l.get(k) for k in ("side", "kind", "status", "message", "confidence", "self_check_pct", "ik_control", "pole_role", "pole_control", "fk_controls", "switch_bone", "switch_prop", "ik_value")}
        if l["status"] == "guessed":
            d = bfa_rig_ops.Desc(rig); part = next(c for c in d.part_by_id.values() if c.name.endswith(" %d" % g["limbs"].index(l)))
            switch(rig, l, l["ik_value"]); shift(rig, l["ik_control"], Vector((-.1, -.15, .1)))
            for o in limbs:                 # the other limb is posed in IK too, so a shared switch shows
                if o["p"] + "IK" != l["ik_control"] and o["case"] == "plain": shift(rig, o["p"] + "IK", Vector((.1, -.15, .1)))
            want = bones_state(rig); bfa_rig_ops.do_snap_ik_to_fk(bpy.context, d, part); switch(rig, l, l["fk_value"])
            row["ik_to_fk"] = [round(x, 3) if isinstance(x, float) else x for x in bone_diff(want, bones_state(rig), rig)]
            for p_ in rig.pose.bones: p_.matrix_basis = Matrix()
            switch(rig, l, l["fk_value"]); turn(rig, l["fk_controls"][0], Vector((0, 0, 1)), 25); turn(rig, l["fk_controls"][1], Vector((0, 0, 1)), 50 if l["kind"] != "x" else 0)
            want = bones_state(rig); bfa_rig_ops.do_snap_fk_to_ik(bpy.context, d, part); switch(rig, l, l["ik_value"])
            row["fk_to_ik"] = [round(x, 3) if isinstance(x, float) else x for x in bone_diff(want, bones_state(rig), rig)]
            for p_ in rig.pose.bones: p_.matrix_basis = Matrix()
        rec["limbs"].append(row); print("T2   ", row)
    bpy.ops.object.mode_set(mode='OBJECT'); bpy.data.objects.remove(rig)
json.dump(out, open(os.path.join(R, "results", sys.argv[sys.argv.index("--") + 1]), "w"), indent=1)
