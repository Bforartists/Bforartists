"""Library test: link the rig file (read only), make a library override of the armature hierarchy in memory, run the measurer on the override and compare with the direct run.
usage: -- <rigkey> <module> <tag>        (the file is never saved)"""
import bpy, sys, os, json, importlib, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigload, numpy as np
a = rigload.args(); key, modname, tag = a[0], a[1], a[2]
M = importlib.import_module(modname)
path = rigload.RIGS[key]["path"]; armname = rigload.RIGS[key].get("arm")
with bpy.data.libraries.load(path, link=True) as (src, dst):
    dst.objects = list(src.objects)
sc = bpy.context.scene
for o in bpy.data.objects:
    if o.library and len(o.users_collection) == 0: sc.collection.objects.link(o)
bpy.context.view_layer.update()
rig0 = rigload.find_armature(armname)
print("linked rig", rig0.name, "library", rig0.library.filepath if rig0.library else None, "override?", bool(rig0.override_library))
ov = rig0.override_hierarchy_create(sc, bpy.context.view_layer, do_fully_editable=False)
bpy.context.view_layer.update()
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.override_library and o.override_library.reference == rig0]
rig = rig[0] if rig else ov
print("override rig", rig.name, "is override", bool(rig.override_library), "linked ref", rig.override_library.reference.name if rig.override_library else None)
bpy.context.view_layer.objects.active = rig
extra = json.load(open("D:/bfa_spikes_work/7171-measure/tmp/extra_%s.json" % key))
t0 = time.perf_counter()
meta, arrays = M.collect(rig, extra_bones=extra)
ana = M.analyse(meta, arrays)
meta["library_test"] = dict(library_path=rig0.library.filepath, is_override=bool(rig.override_library), override_ref=rig.override_library.reference.name)
R = "D:/bfa_spikes_work/7171-measure/results/"
json.dump(dict(meta=meta, analysis=ana), open(R + "%s_%s.json" % (tag, key), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
print("LIBTEST", key, "unchanged", meta["unchanged"], meta["hash_parts_changed"], "evals", meta["cost"]["evaluations"], "%.1fs" % (time.perf_counter() - t0))
