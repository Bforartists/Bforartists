# SPDX-License-Identifier: GPL-3.0-or-later
"""B/C (live): the arm graph in a real node editor. Builds the graph, shows it (screenshots), executes it through the editor's own operator,
exports and re-imports the .rig file with the editor context, and measures live re-execution through the add-on's depsgraph handler.
-- <backend> <tag>"""
import sys, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import live_boot_bridge as LB
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy

L.TAG_BASE = L.TAG


def shot(name, area=None):
    p = os.path.join(L.SCREENS, "%s_%s_%s.png" % (L.TAG, L.BACKEND, name))
    w = L.win()
    a = area or w.screen.areas[0]
    try:
        with bpy.context.temp_override(window=w, area=a, region=a.regions[-1], screen=w.screen):
            bpy.ops.screen.screenshot(filepath=p)
    except Exception as e:
        L.log("screenshot failed", name, repr(e))
    return p


def node_area():
    for a in L.win().screen.areas:
        if a.type == 'NODE_EDITOR':
            return a
    return None


def test():
    yield from L.dismiss_splash()
    LB.boot(with_kit=False)
    import arm_graph
    w = L.win()
    # --- 3D View split: left the node editor, right the 3D View
    w3, a3 = L.area3d()
    with bpy.context.temp_override(window=w, area=a3, region=L.region(a3, 'WINDOW'), screen=w.screen):
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.66)
    yield L.sleep(0.5)
    areas = sorted([a for a in w.screen.areas if a.type == 'VIEW_3D'], key=lambda a: a.x)
    left, right = areas[0], areas[-1]
    left.type = 'NODE_EDITOR'
    for a_ in (left, right):
        for attr in ('show_region_ui', 'show_region_toolbar', 'show_region_asset_shelf', 'show_region_tool_header'):
            try:
                setattr(a_.spaces.active, attr, False)
            except (AttributeError, TypeError):
                pass   # not every region exists in every editor or core
    yield L.sleep(0.3)
    na = node_area()
    sp = na.spaces.active
    sp.tree_type = 'MantisTree'
    tree, g, bones = arm_graph.build_arm_tree()
    sp.node_tree = tree
    yield L.sleep(0.5)
    L.OUT["nodes"], L.OUT["links"] = len(tree.nodes), len(tree.links)
    for n in tree.nodes:
        n.select = False
    with bpy.context.temp_override(window=w, area=na, region=L.region(na, 'WINDOW'), screen=w.screen):
        bpy.ops.node.view_all()
    yield L.sleep(0.8)
    shot("01_graph_all_before_run")
    # --- run through the add-on's operator, with the editor as context
    t0 = time.perf_counter()
    with bpy.context.temp_override(window=w, area=na, region=L.region(na, 'WINDOW'), screen=w.screen, space_data=sp):
        r = bpy.ops.mantis.execute_node_tree()
    L.OUT["execute_operator_s"] = round(time.perf_counter() - t0, 4)
    yield L.sleep(0.8)
    ob = bpy.data.objects.get("Arm")
    L.check("the editor operator executed the graph and made the armature", ob is not None and len(ob.data.bones) == 10, result=list(r), bones=len(ob.data.bones) if ob else None, secs=L.OUT["execute_operator_s"])
    ik_out = [s.name for s in tree.nodes["B_ik_hand"].outputs]
    L.OUT["ik_hand_outputs_after_editor_update"] = ik_out
    # the editor's display_update adds the output socket of the custom property by itself: it is there already because the headless builder added it; test the switch node link
    L.check("custom property output 'ik' present on the control bone node", "ik" in ik_out, outputs=ik_out)
    # --- views: 3D view shows the rig
    if ob:
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        ob.select_set(True); bpy.context.view_layer.objects.active = ob
        with bpy.context.temp_override(window=w, area=right, region=L.region(right, 'WINDOW'), screen=w.screen):
            bpy.ops.view3d.view_axis(type='FRONT')
            bpy.ops.view3d.view_selected()
    yield L.sleep(0.8)
    shot("02_graph_and_rig")
    # zoom on parts of the graph at a readable size. Node dimensions are measured (the sizes decide how readable a graph is)
    L.OUT["dims_px"] = {n.name: [round(n.dimensions.x), round(n.dimensions.y)] for n in tree.nodes if n.name in ("In_Elbow", "dUpper", "BendPlaneNormal", "M_Upper_Head", "M_Upper_Roll", "Name_DEF-forearm", "DEF-forearm_Parent", "CT_ik_DEF-forearm", "IK_forearm", "B_DEF-forearm", "B_ik_hand", "Prop_ik", "Switch_ik")}
    groups = {"03_zoom_inputs_math": ["In_Shoulder", "In_Elbow", "In_Wrist", "In_Tip", "In_Side", "dUpper", "dFore", "MidSW", "BendPlaneNormal", "BendVector", "UpperLength", "LimbAxis", "LimbAxisUnit", "BendAlongAxis"],
              "04_zoom_matrix_chain": ["M_Upper_Head", "M_Upper_Tail", "M_Upper_Roll", "M_Fore_Head", "M_Fore_Tail", "M_Fore_Roll", "RollAlignDir", "PoleOffset", "PolePos"],
              "05_zoom_deform_bone": ["Name_DEF-forearm", "DEF-forearm_Parent", "CT_fk_DEF-forearm", "CT_ik_DEF-forearm", "B_DEF-forearm"],
              "06_zoom_ik_and_switch": ["IK_forearm", "B_mch_ik_forearm", "B_ik_arm_pole", "B_ik_hand", "Prop_ik", "Switch_ik"]}
    for k, names in groups.items():
        for n in tree.nodes:
            n.select = n.name in names
        with bpy.context.temp_override(window=w, area=na, region=L.region(na, 'WINDOW'), screen=w.screen):
            bpy.ops.node.view_selected()
        yield L.sleep(0.8)
        shot(k)
    for n in tree.nodes:
        n.select = False
    with bpy.context.temp_override(window=w, area=na, region=L.region(na, 'WINDOW'), screen=w.screen):
        bpy.ops.node.view_all()
    # --- re-execution after changing a joint value. (1) from this timer with the node editor on screen: does the add-on's own handler re-run the graph?
    #     (2) an explicit parse + execute (what the bridge does): cost.
    tree.do_live_update = True
    head0 = ob.data.bones["fk_forearm.L"].head_local.copy()
    tree.nodes["In_Elbow"].outputs[0].default_value = (0.5, 0.06, 1.12)
    yield L.sleep(1.5)
    moved_auto = (bpy.data.objects["Arm"].data.bones["fk_forearm.L"].head_local - head0).length
    L.OUT["value_change_reran_by_itself"] = bool(moved_auto > 1e-4)
    L.log("value change re-ran the graph by itself (handler, no editor context in a timer):", L.OUT["value_change_reran_by_itself"])
    t0 = time.perf_counter()
    tree.do_live_update = False
    tree.update_tree(None, force=True); tree.execute_tree(bpy.context)
    tree.do_live_update = True
    L.OUT["explicit_reexec_s"] = round(time.perf_counter() - t0, 4)
    moved = (bpy.data.objects["Arm"].data.bones["fk_forearm.L"].head_local - head0).length
    L.check("an explicit update_tree + execute_tree after a value change moved the elbow bone", moved > 1e-4, moved_mm=round(moved * 1000, 3), secs=L.OUT["explicit_reexec_s"], by_itself=L.OUT["value_change_reran_by_itself"])
    yield L.sleep(0.6)
    shot("07_after_value_change")
    # --- export the .rig with the editor context and import it again
    outdir = os.path.join(L.W, "json"); os.makedirs(outdir, exist_ok=True)
    from bl_ext.repos.mantis.utilities import i_o
    res = {}
    with bpy.context.temp_override(window=w, area=na, region=L.region(na, 'WINDOW'), screen=w.screen, space_data=sp):
        try:
            for i in (1, 2):
                t0 = time.perf_counter()
                tree.is_exporting = True
                data = i_o.export_to_json([tree], tree, "", write_file=False)
                tree.is_exporting = False
                i_o.write_json_data(data, os.path.join(outdir, "arm_ikfk_%d.rig" % i))
                res["export_s_%d" % i] = round(time.perf_counter() - t0, 4)
        except Exception:
            import traceback; res["export_error"] = traceback.format_exc(); L.log(res["export_error"])
    if "export_error" not in res:
        a = open(os.path.join(outdir, "arm_ikfk_1.rig"), "rb").read(); b = open(os.path.join(outdir, "arm_ikfk_2.rig"), "rb").read()
        res.update(bytes=len(a), lines=a.count(b"\n"), identical_two_exports=(a == b))
        d = json.loads(a)["Arm_IKFK"]
        res["json_entry_len"] = len(d); res["json_nodes"] = len(d[2]); res["json_links"] = len(d[3])
        res["bone_node_keys"] = list(d[2]["B_fk_upper_arm"].keys())
        res["sample_input_node"] = d[2]["In_Elbow"]
        res["sample_link"] = d[3][0]
        res["node_order_first8"] = list(d[2].keys())[:8]
        # a value change = how many lines differ
        tree.nodes["In_Elbow"].outputs[0].default_value = (0.47, 0.06, 1.14)
        with bpy.context.temp_override(window=w, area=na, region=L.region(na, 'WINDOW'), screen=w.screen, space_data=sp):
            tree.is_exporting = True
            data2 = i_o.export_to_json([tree], tree, "", write_file=False)
            tree.is_exporting = False
            i_o.write_json_data(data2, os.path.join(outdir, "arm_ikfk_elbow_moved.rig"))
        import difflib
        c = open(os.path.join(outdir, "arm_ikfk_elbow_moved.rig"), "rb").read()
        dl = [l for l in difflib.unified_diff(a.decode().splitlines(), c.decode().splitlines(), lineterm="", n=0) if l[:1] in "+-" and l[:3] not in ("+++", "---")]
        res["lines_changed_after_one_value_edit"] = len(dl); res["diff_sample"] = dl[:10]
        # re-import: remove the tree and the rig, then import into the editor
        tree.nodes["In_Elbow"].outputs[0].default_value = (0.45, 0.03, 1.15)
        bpy.data.objects.remove(bpy.data.objects["Arm"])
        sp.node_tree = None
        bpy.data.node_groups.remove(tree)
        yield L.sleep(0.3)
        t0 = time.perf_counter()
        try:
            with bpy.context.temp_override(window=w, area=na, region=L.region(na, 'WINDOW'), screen=w.screen, space_data=sp):
                i_o.do_import_from_file(os.path.join(outdir, "arm_ikfk_1.rig"), bpy.context)
            res["import_s"] = round(time.perf_counter() - t0, 4)
        except Exception:
            import traceback; res["import_error"] = traceback.format_exc(); L.log(res["import_error"])
        yield L.sleep(0.6)
        t2 = bpy.data.node_groups.get("Arm_IKFK")
        res["reimported_tree"] = bool(t2)
        if t2:
            res["reimported_nodes"], res["reimported_links"] = len(t2.nodes), len(t2.links)
            sp.node_tree = t2
            yield L.sleep(0.4)
            t0 = time.perf_counter()
            with bpy.context.temp_override(window=w, area=na, region=L.region(na, 'WINDOW'), screen=w.screen, space_data=sp):
                bpy.ops.mantis.execute_node_tree()
            res["reimported_execute_s"] = round(time.perf_counter() - t0, 4)
            ob2 = bpy.data.objects.get("Arm")
            res["reimported_bones"] = len(ob2.data.bones) if ob2 else None
            res["reimported_head_forearm"] = [round(x, 4) for x in ob2.data.bones["fk_forearm.L"].head_local] if ob2 else None
            res["reimported_drivers"] = len(ob2.animation_data.drivers) if ob2 and ob2.animation_data else 0
            res["reimported_ik_prop"] = ob2.pose.bones["ik_hand.L"].get("ik") if ob2 else None
    L.OUT["json"] = res
    L.check("export + import round trip of the .rig file rebuilt the same rig", res.get("reimported_bones") == 10 and res.get("reimported_drivers") == 3 and "export_error" not in res and "import_error" not in res, **{k: v for k, v in res.items() if k in ("reimported_bones", "reimported_drivers", "bytes", "lines", "identical_two_exports", "export_error", "import_error")})
    yield L.sleep(0.5)
    shot("08_after_reimport")


L.run(test, limit=170.0)
