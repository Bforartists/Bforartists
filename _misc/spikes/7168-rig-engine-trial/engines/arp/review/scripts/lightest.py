"""Lightest rig the add-on's own options give: apply Limb Options changes (stored on reference bones, run through the
add-on's Limb Options operator), press Match to Rig, measure size and hops (own depth code).
  -- <armature> <out.json> <refbone:key=v,key=v> [<refbone:...> ...]"""
import bpy, os, sys, importlib.util, json
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rv", os.path.join(here, "rv_common.py"))
rv = importlib.util.module_from_spec(spec); spec.loader.exec_module(rv)
A = rv.argv(); rig = bpy.data.objects[A[0]]; OUT = A[1]; changes = A[2:]
rv.enable_arp()
modname = next(m for m in sys.modules if m.endswith(".src.auto_rig") and "auto_rig_pro" in m)
rv.init_stand_in(modname, "ARP_OT_show_limb_params")
res = {"before": rv.rig_counts(rig)}
hb = rv.hops(rig); hb.pop("per_bone")
res["before_hops"] = {k: hb[k] for k in ("max", "median", "over4", "n_deform", "hist")}
res["steps"] = []
for ch in changes:
    refb, kv = ch.split(":", 1)
    if bpy.context.mode != 'EDIT_ARMATURE':
        rv.select_only(rig)
        try:
            rv.op(bpy.ops.arp.edit_ref)
        except RuntimeError:
            rv.op(bpy.ops.object.mode_set, mode='EDIT')
    eb = rig.data.edit_bones
    for b in eb:
        b.select = b.select_head = b.select_tail = False
    e = eb[refb]; e.select = e.select_head = e.select_tail = True; eb.active = e
    for item in kv.split(","):
        k, v = item.split("=")
        e[k] = int(v)
    try:
        r = rv.op(bpy.ops.arp.show_limb_params, 'EXEC_DEFAULT', load_settings_when_exec=True)
        err = None
    except Exception as ex:
        r, err = None, repr(ex)[:300]
    res["steps"].append({"change": ch, "result": str(r), "error": err})
p = rv.press_match(rig)
res["press"] = p
res["after"] = rv.rig_counts(rig)
h = rv.hops(rig); h.pop("per_bone")
res["after_hops"] = {k: h[k] for k in ("max", "median", "over4", "n_deform", "hist", "worst_bone", "worst_path")}
k = {}
for b in rig.data.bones:
    if any(c.name == "Reference" for c in b.collections):
        c = "reference"
    elif b.use_deform:
        c = "deform"
    else:
        c = "other"
    k[c] = k.get(c, 0) + 1
res["after_classes"] = k
rv.dump(res, OUT)
print("LIGHT", res["before"], res["before_hops"]["max"], "->", res["after"], res["after_hops"]["max"], res["after_hops"]["median"], res["after_hops"]["over4"], "/", res["after_hops"]["n_deform"])
