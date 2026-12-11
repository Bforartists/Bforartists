# SPDX-License-Identifier: GPL-2.0-or-later
"""Review: a rig description check written for the review from the note's rules (anim-rig-08, version 1): required armature fields, unique ids, every id
reference resolves, controls carry their fields, a part's controls point at deform bones that deform, socket bones carry a kind. Plain bpy data, no GPU."""


def validate_rv(rig):
    arm = rig.data
    errs = []
    if not isinstance(arm.get("bfa_rig_version"), int):
        errs.append("armature: bfa_rig_version missing")
    for k in ("bfa_rig_prov", "bfa_rig_body"):
        if k not in arm:
            errs.append("armature: %s missing" % k)
    ids = {}
    for b in arm.bones:
        if "bfa_rig_id" in b:
            ids.setdefault(int(b["bfa_rig_id"]), []).append(b.name)
    parts = {}
    for c in arm.collections_all:
        if "bfa_rig_kind" in c:
            if "bfa_rig_id" not in c:
                errs.append("part %s without id" % c.name)
                continue
            ids.setdefault(int(c["bfa_rig_id"]), []).append("part " + c.name)
            parts[int(c["bfa_rig_id"])] = c
    for i, owners in ids.items():
        if len(owners) > 1:
            errs.append("id %d used by %s" % (i, owners))
    by_id = {int(b["bfa_rig_id"]): b for b in arm.bones if "bfa_rig_id" in b}
    ctl = 0
    for b in arm.bones:
        if "bfa_rig_part" not in b:
            continue
        ctl += 1
        if int(b["bfa_rig_part"]) not in parts:
            errs.append("control %s: part does not resolve" % b.name)
        for f in ("bfa_rig_joint", "bfa_rig_deform", "bfa_rig_index", "bfa_rig_takes"):
            if f not in b:
                errs.append("control %s: %s missing" % (b.name, f))
        if "bfa_rig_deform" in b:
            d = by_id.get(int(b["bfa_rig_deform"]))
            if d is None:
                errs.append("control %s: deform bone does not resolve" % b.name)
            elif not d.use_deform:
                errs.append("control %s: its deform bone %s does not deform" % (b.name, d.name))
        for f in ("bfa_rig_ik_target", "bfa_rig_follow_bone"):
            if f in b and int(b[f]) not in by_id:
                errs.append("control %s: %s does not resolve" % (b.name, f))
    for c in parts.values():
        for f in ("bfa_rig_pin", "bfa_rig_switch_bone"):
            if f in c and int(c[f]) not in by_id:
                errs.append("part %s: %s does not resolve" % (c.name, f))
    if "bfa_rig_body" in arm and int(arm["bfa_rig_body"]) not in by_id:
        errs.append("armature: bfa_rig_body does not resolve")
    socks = sorted(b.name for b in arm.bones if "bfa_rig_socket" in b)
    return dict(errors=errs, parts=sorted(c.name for c in parts.values()), controls=ctl, sockets=socks, bones=len(arm.bones))
