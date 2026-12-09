"""Map audit: every bone an animator can select, its free channels, whether the map writes it, and what it does to the deform bones in FK and in IK."""
import sys; sys.path.insert(0, "<work>/engines/mixamo/review/scripts")
from rv import *

written = set(rt.written_controls(R))
mapped_fk = {e["control"]: j for j, e in R.map["fk"].items()}
rows = []
cols = {c.name: dict(visible=c.is_visible, n=len(c.bones)) for c in ob.data.collections_all}
ik = []
for p in PB:
    for c in p.constraints:
        if c.type == "IK":
            ik.append(dict(owner=p.name, target=c.subtarget, pole=c.pole_subtarget, pole_angle_deg=round(math.degrees(c.pole_angle), 2), chain=c.chain_count, stretch=c.use_stretch, iterations=c.iterations))
lims = []
for p in PB:
    for c in p.constraints:
        if c.type.startswith("LIMIT"): lims.append((p.name, c.type, c.owner_space))
for b in ob.data.bones:
    p = PB[b.name]
    rows.append(dict(bone=b.name, deform=b.use_deform, hide=b.hide, hide_select=b.hide_select, collections=[c.name for c in b.collections], coll_visible=any(c.is_visible for c in b.collections) if b.collections else True,
                     rotmode=p.rotation_mode, lock_loc=list(p.lock_location), lock_rot=list(p.lock_rotation), lock_scale=list(p.lock_scale), props={k: p[k] for k in p.keys() if isinstance(p[k], (int, float))},
                     written=b.name in written, fk_joint=mapped_fk.get(b.name), parent=b.parent.name if b.parent else None, cons=[c.type for c in p.constraints], custom_shape=bool(p.custom_shape)))


def effect(sw):
    zero(sw); D0 = rt.def_points(R); out = {}
    for r in rows:
        n = r["bone"]
        if r["deform"]: continue
        e = {}
        snap = rt.snap_all(R)
        if not all(r["lock_loc"]):
            mov(n, UP * 0.05); e["move_up_5cm"] = round(rt.maxd(D0, rt.def_points(R)), 2); rt.restore_all(R, snap)
        for a in range(3):
            if r["lock_rot"][a]: continue
            rot(n, a, 20.0); e["turn_%s_20" % "XYZ"[a]] = round(rt.maxd(D0, rt.def_points(R)), 2); rt.restore_all(R, snap)
        out[n] = e
    return out


fx = {"fk": effect(1.0), "ik": effect(0.0)}
for r in rows:
    if r["deform"]: continue
    r["effect_fk"] = fx["fk"][r["bone"]]; r["effect_ik"] = fx["ik"][r["bone"]]
    r["moves_deform_fk"] = max(list(r["effect_fk"].values()) or [0]) > 0.5
    r["moves_deform_ik"] = max(list(r["effect_ik"].values()) or [0]) > 0.5
# what an animator can pick: has a custom shape (a widget), not hidden, in a visible collection, selectable
for r in rows:
    r["animator_selectable"] = (not r["deform"]) and r["custom_shape"] and not r["hide"] and not r["hide_select"] and r["coll_visible"]
sel = [r for r in rows if r["animator_selectable"]]
log("COLLECTIONS", cols)
log("IK", json.dumps(ik))
log("LIMITS", lims)
log("selectable controls:", len(sel), "written:", sum(1 for r in sel if r["written"]))
for r in sel:
    log("%-28s written=%-5s fkjoint=%-8s rot=%-4s lockL=%s lockR=%s | FK %s | IK %s" % (r["bone"], r["written"], r["fk_joint"], r["rotmode"], "".join("1" if x else "0" for x in r["lock_loc"]), "".join("1" if x else "0" for x in r["lock_rot"]), r["effect_fk"], r["effect_ik"]))
log("NOT SELECTABLE but not deform, with effect:")
for r in rows:
    if not r["deform"] and not r["animator_selectable"] and (r["moves_deform_fk"] or r["moves_deform_ik"]):
        log("   %-28s hide=%s cols=%s shape=%s | FK %s | IK %s" % (r["bone"], r["hide"], r["collections"], r["custom_shape"], r["effect_fk"], r["effect_ik"]))
dump("audit.json", dict(collections=cols, ik=ik, limits=lims, bones=rows))
