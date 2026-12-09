# shared by reconnect_diag.py (exec'd): keying and recording helpers
CFG = json.load(open("<work>/engines/mixamo/configs/mixamo__biped_light.json"))
FR = (1, 11, 21)


def key_all(rig, keyed_switch, ik_only=False):
    pb = rig.pose.bones
    activate(rig, "POSE"); zero(rig)
    vis = (0,) if ik_only else (0, 1)
    for fr, f in zip(FR, (0.0, 0.5, 1.0)):
        bpy.context.scene.frame_set(fr)
        for vi in vis:
            for c in CFG["variants"][vi]["controls"]:
                p = pb[c["bone"]]; ax = "XYZ".index(c["axis"])
                if c["channel"] == "location":
                    l = p.location.copy(); l[ax] = c["amount"] * f; p.location = l
                else:
                    e = p.rotation_euler.copy(); e[ax] = math.radians(c["amount"]) * f; p.rotation_euler = e
        for n in SW:
            pb[n]["ik_fk_switch"] = 0.0 if ik_only else ((1.0 if fr == FR[-1] else 0.0) if keyed_switch else 1.0)
        for vi in vis:
            for c in CFG["variants"][vi]["controls"]:
                p = pb[c["bone"]]
                p.keyframe_insert("location" if c["channel"] == "location" else "rotation_euler", frame=fr, group=p.name)
        if keyed_switch:
            for n in SW:
                pb[n].keyframe_insert('["ik_fk_switch"]', frame=fr, group=n)
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig.animation_data.action


def record(rig, names=None):
    out = {}
    for fr in FR:
        bpy.context.scene.frame_set(fr); upd()
        out[fr] = {n: (rig.matrix_world @ rig.pose.bones[n].matrix).copy() for n in (names or deform(rig))}
    return out


def rdiff(a, b, only=None, skip=()):
    t = r = 0.0; per = {}
    for fr in a:
        A_ = {n: m for n, m in a[fr].items() if (only is None or n in only) and n not in skip}
        tt, rr = mdiff(A_, b.get(fr, {})); t = max(t, tt); r = max(r, rr)
        for n, v in mdiff_bones(A_, b.get(fr, {})).items():
            per[n] = max(per.get(n, 0), v)
    return {"mm": round(t, 4), "deg": round(r, 4), "worst": sorted(per.items(), key=lambda kv: -kv[1])[:3]}
