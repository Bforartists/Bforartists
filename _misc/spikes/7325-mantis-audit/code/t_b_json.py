# SPDX-License-Identifier: GPL-3.0-or-later
# B: the JSON component format of Mantis (.rig): size, readability, stability (export twice, byte-equal?),
# and a round trip (import into a clean session, run, compare bones). Headless.
#   run.sh <core> t_b_json.py -- export <dir>    |    run.sh <core> t_b_json.py -- import <file.rig> <out.json>
import os, sys, json, time, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import mantis_boot, arm_graph

argv = sys.argv[sys.argv.index("--") + 1:]
mantis_boot.enable(verbose=False)
from bl_ext.repos.mantis.utilities import i_o

if argv[0] == "export":
    d = argv[1]
    tree, g, bones = arm_graph.build_arm_tree()
    out = {}
    for i in (1, 2):
        t0 = time.perf_counter()
        data = i_o.export_to_json([tree], tree, "", write_file=False)
        i_o.write_json_data(data, os.path.join(d, "arm_ikfk_%d.rig" % i))
        out["export_s_%d" % i] = round(time.perf_counter() - t0, 4)
    a = open(os.path.join(d, "arm_ikfk_1.rig"), "rb").read(); b = open(os.path.join(d, "arm_ikfk_2.rig"), "rb").read()
    out.update(bytes=len(a), lines=a.count(b"\n"), identical_two_exports=(a == b), sha=hashlib.sha1(a).hexdigest()[:10])
    data = json.loads(a)
    t = data["Arm_IKFK"]
    out["top_level_keys"] = list(data.keys()); out["entry_len"] = len(t)
    out["nodes_in_json"] = len(t[2]); out["links_in_json"] = len(t[3])
    n0 = t[2]["B_fk_upper_arm"]
    out["bone_node_json_keys"] = list(n0.keys())
    out["bone_node_json_chars"] = len(json.dumps(n0, indent=4))
    out["sample_input_node"] = t[2]["In_Elbow"]
    out["sample_link"] = t[3][0]
    # one more export after changing one input value: how many lines differ?
    tree.nodes["In_Elbow"].outputs[0].default_value = (0.47, 0.06, 1.14)
    data2 = i_o.export_to_json([tree], tree, "", write_file=False)
    i_o.write_json_data(data2, os.path.join(d, "arm_ikfk_elbow_moved.rig"))
    c = open(os.path.join(d, "arm_ikfk_elbow_moved.rig"), "rb").read()
    import difflib
    dl = [l for l in difflib.unified_diff(a.decode().splitlines(), c.decode().splitlines(), lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("+++", "---")]
    out["lines_changed_after_one_value_edit"] = len(dl); out["diff_sample"] = dl[:12]
    # node names order / sorted keys?
    out["node_order_first5"] = list(t[2].keys())[:5]
    json.dump(out, open(os.path.join(d, "b_json_export_%s.json" % ("bfa" if "bforartists" in bpy.app.binary_path.lower() else "blender"), ), "w"), indent=1)
    print("EXPORTED", {k: v for k, v in out.items() if k not in ("diff_sample", "sample_input_node", "sample_link")})
else:
    f, outp = argv[1], argv[2]
    import json as j
    ctx = bpy.context
    t0 = time.perf_counter()
    err = None
    try:
        i_o.do_import_from_file(f, ctx)
    except Exception as e:
        import traceback; traceback.print_exc(); err = repr(e)
    t_imp = time.perf_counter() - t0
    trees = [n.name for n in bpy.data.node_groups if n.bl_idname in ("MantisTree", "SchemaTree")]
    res = {"import_s": round(t_imp, 4), "trees": trees, "error": err}
    if "Arm_IKFK" in bpy.data.node_groups:
        tr = bpy.data.node_groups["Arm_IKFK"]
        res["nodes"], res["links"] = len(tr.nodes), len(tr.links)
        # custom property sockets on the bone nodes are not saved/reconstructed in a headless import? check
        res["ik_output_on_ik_hand"] = "ik" in [s.name for s in tr.nodes["B_ik_hand"].outputs]
        try:
            tr.do_live_update = False
            tr.update_tree(None, force=True); tr.execute_tree(ctx)
            ob = bpy.data.objects.get("Arm")
            res["built"] = bool(ob); res["bones"] = [b.name for b in ob.data.bones] if ob else None
            res["head_tail"] = {b.name: [[round(x, 5) for x in b.head_local], [round(x, 5) for x in b.tail_local]] for b in ob.data.bones} if ob else None
            res["drivers"] = len(ob.animation_data.drivers) if ob and ob.animation_data else 0
        except Exception as e:
            import traceback; traceback.print_exc(); res["exec_error"] = repr(e)
    j.dump(res, open(outp, "w"), indent=1)
    print("IMPORTED", {k: v for k, v in res.items() if k != "head_tail"})
