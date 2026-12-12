import bpy
ws = bpy.context.workspace
print("WS", ws.name, [s.name for s in bpy.data.screens][:5])
for mode in ('OBJECT', 'POSE', 'EDIT_ARMATURE', 'PAINT_WEIGHT'):
    try:
        t = ws.tools.from_space_view3d_mode(mode, create=False)
        print("TOOL", mode, t.idname if t else None)
    except Exception as e:
        print("TOOL", mode, "ERR", e)
for sc in bpy.data.screens:
    for a in sc.areas:
        if a.type == 'VIEW_3D':
            s = a.spaces.active
            print("V3D", sc.name, "show_gizmo", s.show_gizmo, "obj tr/rot/scale", s.show_gizmo_object_translate, s.show_gizmo_object_rotate, s.show_gizmo_object_scale, "tool", s.show_gizmo_tool, "ctx", s.show_gizmo_context)
            break
p = bpy.context.preferences
print("drag_threshold_mouse", p.inputs.drag_threshold_mouse, "drag_threshold", p.inputs.drag_threshold, "gizmo_size", p.view.gizmo_size, "reduce_motion", getattr(p.view, "use_reduce_motion", "NA"))
kc = bpy.context.window_manager.keyconfigs
print("KC active", kc.active.name if kc.active else None, "default", kc.default.name if kc.default else None)
th = p.themes[0]
print("theme vertex_size", th.view_3d.vertex_size, "handle_vertex_size", th.graph_editor.handle_vertex_size)
