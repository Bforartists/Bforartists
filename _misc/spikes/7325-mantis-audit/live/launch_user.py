# SPDX-License-Identifier: GPL-3.0-or-later
"""Hands-on window of the #7325 audit. args after "--": <mode graph|bridge> [selfquit]
graph : Mantis loaded, the arm graph open in a node editor next to a 3D View, executed once.
bridge: Mantis loaded + the kit with the graph builder, light biped, kit switched on (Builder = Graph in the Rig tab)."""
import sys, os
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(W, "code")); sys.path.insert(0, os.path.join(W, "bridge"))
os.environ.setdefault("MANTIS_WORK", W.replace("\\", "/"))
import bpy
import mantis_boot
A = sys.argv[sys.argv.index("--") + 1:]
mode = A[0]; selfquit = len(A) > 1 and A[1] == "selfquit"
mantis_boot.enable(verbose=False)
if mode == "bridge":
    import bfa_rigging
    bfa_rigging.register()
    bpy.context.window_manager.bfa_rig_builder = "GRAPH"
step = [0]


def setup():
    step[0] += 1
    wm = bpy.context.window_manager
    if not wm.windows:
        return 0.5
    win = wm.windows[0]
    if step[0] == 1:
        if mode == "bridge":
            body = bpy.data.objects["BIPED Light"]
            for o in bpy.context.view_layer.objects:
                o.select_set(False)
            body.select_set(True); bpy.context.view_layer.objects.active = body
            wm.bfa_rig_kit = True
            for a in win.screen.areas:
                if a.type == 'VIEW_3D':
                    with bpy.context.temp_override(window=win, area=a, region=[r for r in a.regions if r.type == 'WINDOW'][0]):
                        bpy.ops.view3d.view_axis(type='FRONT'); bpy.ops.view3d.view_selected()
        else:
            import arm_graph
            a3 = [a for a in win.screen.areas if a.type == 'VIEW_3D'][0]
            with bpy.context.temp_override(window=win, area=a3, region=[r for r in a3.regions if r.type == 'WINDOW'][0], screen=win.screen):
                bpy.ops.screen.area_split(direction='VERTICAL', factor=0.66)
        return 1.0
    if mode == "graph" and step[0] == 2:
        import arm_graph
        areas = sorted([a for a in win.screen.areas if a.type == 'VIEW_3D'], key=lambda a: a.x)
        areas[0].type = 'NODE_EDITOR'
        sp = areas[0].spaces.active
        sp.tree_type = 'MantisTree'
        tree, g, b = arm_graph.build_arm_tree()
        sp.node_tree = tree
        return 0.8
    if mode == "graph" and step[0] == 3:
        na = [a for a in win.screen.areas if a.type == 'NODE_EDITOR'][0]
        with bpy.context.temp_override(window=win, area=na, region=[r for r in na.regions if r.type == 'WINDOW'][0], screen=win.screen, space_data=na.spaces.active):
            bpy.ops.node.view_all()
            bpy.ops.mantis.execute_node_tree()
        return 1.0
    print("MANTIS WINDOW READY mode=%s" % mode, flush=True)
    if selfquit:
        import gpu
        bpy.ops.screen.screenshot(filepath=os.path.join(W, "screens", "launcher_%s.png" % mode))
        bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(setup, first_interval=1.5)
