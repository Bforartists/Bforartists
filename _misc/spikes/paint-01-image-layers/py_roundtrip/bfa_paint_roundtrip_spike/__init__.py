# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike (paint-01), not shippable. Paint over a render and send the paint back.

bl_info = {
    "name": "Paint Over Round Trip (spike)",
    "author": "Bforartists",
    "version": (0, 1, 0),
    "blender": (5, 4, 0),
    "location": "Image Editor > Sidebar > Paint Over",
    "description": "Research spike: paint over a render, composite or project it back",
    "category": "Paint",
}

import math

import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, FloatProperty, StringProperty
from mathutils import Matrix, Vector

from . import render_pixels, stack_min

NODE_IMAGE = "BFA Paint Image"
NODE_OVER = "BFA Paint Over"
PLANE_PROP = "bfa_paint_plane"      # value: flat image name
PLANE_LAYER = "bfa_paint_plane_layer"


# ---------------------------------------------------------------- helpers

def _flat_from(context, image_name):
    if image_name:
        img = bpy.data.images.get(image_name)
    else:
        sd = getattr(context, "space_data", None)
        img = getattr(sd, "image", None) if sd is not None and sd.type == 'IMAGE_EDITOR' else None
    return img if stack_min.is_stack(img) else None


def _show_in_editor(context, img):
    sd = getattr(context, "space_data", None)
    if sd is not None and sd.type == 'IMAGE_EDITOR':
        sd.image = img


def _reference_index(flat):
    for i in range(stack_min.layer_count(flat)):
        if stack_min.layer(flat, i)["reference"]:
            return i
    return -1


def _fill_render_layers(flat, arr, scene):
    """Replace/create the reference layer pixels."""
    flat["bfa_scene"] = scene.name
    flat["bfa_camera"] = scene.camera.name if scene.camera else ""
    flat["bfa_frame"] = scene.frame_current


@persistent
def _render_post(scene, *args):
    render_pixels.last_rendered_scene = scene.name


@persistent
def _save_pre(*args):
    for flat in stack_min.all_stacks():
        stack_min.pack_all(flat)


def _render_scene_problem(scene):
    """Render Result is global (before PR 167202): refuse when another scene rendered last."""
    last = render_pixels.last_rendered_scene
    if last is not None and last != scene.name:
        return "The last render was of scene '%s', not '%s'" % (last, scene.name)
    return None


def _make_paint_over(context, arr, label):
    scene = context.scene
    h, w = arr.shape[:2]
    name = bpy.path.clean_name("%s %s f%d" % (label, scene.name, scene.frame_current))
    flat = stack_min.create_stack(name, w, h, float_buffer=True)
    stack_min.add_layer(flat, "Render", arr, locked=1, reference=1, make_active=False)
    stack_min.add_layer(flat, "Paint", None, make_active=True)
    _fill_render_layers(flat, arr, scene)
    stack_min.flatten(flat)
    stack_min.pack_all(flat)
    return flat


# ---------------------------------------------------------------- 1, 2, 3 pull

class BFA_OT_paint_over_render(bpy.types.Operator):
    bl_idname = "bfa_paint.paint_over_render"
    bl_label = "Paint Over Render"
    bl_description = "Copy the current render into a new layered image with an empty Paint layer"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        problem = _render_scene_problem(context.scene)
        if problem:
            self.report({'ERROR'}, problem)
            return {'CANCELLED'}
        arr = render_pixels.render_pixels(context.scene)
        if arr is None:
            self.report({'ERROR'}, "No render to copy")
            return {'CANCELLED'}
        flat = _make_paint_over(context, arr, "Paint Over")
        _show_in_editor(context, flat)
        self.report({'INFO'}, "Created %s" % flat.name)
        return {'FINISHED'}


class BFA_OT_paint_over_viewport(bpy.types.Operator):
    bl_idname = "bfa_paint.paint_over_viewport"
    bl_label = "Paint Over Viewport"
    bl_description = "Same as Paint Over Render, from a viewport snapshot through the camera"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        arr = render_pixels.viewport_pixels(context)
        if arr is None:
            self.report({'ERROR'}, "Viewport snapshot failed")
            return {'CANCELLED'}
        flat = _make_paint_over(context, arr, "Paint Over View")
        _show_in_editor(context, flat)
        return {'FINISHED'}


class BFA_OT_refresh_render_layer(bpy.types.Operator):
    bl_idname = "bfa_paint.refresh_render_layer"
    bl_label = "Refresh Render Layer"
    bl_description = "Replace the reference layer with the latest render, keep the paint"
    bl_options = {'REGISTER', 'UNDO'}

    image_name: StringProperty(default="", options={'SKIP_SAVE'})

    def execute(self, context):
        flat = _flat_from(context, self.image_name)
        if flat is None:
            self.report({'ERROR'}, "No layered image")
            return {'CANCELLED'}
        ri = _reference_index(flat)
        if ri < 0:
            self.report({'ERROR'}, "No reference layer")
            return {'CANCELLED'}
        scene = bpy.data.scenes.get(flat.get("bfa_scene", ""))
        if scene is None:
            self.report({'ERROR'}, "Scene '%s' of this painting does not exist" % flat.get("bfa_scene", ""))
            return {'CANCELLED'}
        problem = _render_scene_problem(scene)
        if problem:
            self.report({'ERROR'}, problem)
            return {'CANCELLED'}
        arr = render_pixels.render_pixels(scene)
        if arr is None:
            self.report({'ERROR'}, "No render to copy")
            return {'CANCELLED'}
        L = stack_min.layer(flat, ri)
        if tuple(L["image"].size) != (arr.shape[1], arr.shape[0]):
            # BFA spike: v1 format wants same-size layers, resizing is out of scope
            self.report({'ERROR'}, "Render size changed (%dx%d), make a new Paint Over" %
                        (arr.shape[1], arr.shape[0]))
            return {'CANCELLED'}
        stack_min.set_pixels(L["image"], arr)       # only this layer's buffer is touched
        _fill_render_layers(flat, arr, scene)
        stack_min.flatten(flat)                      # reference is left out, so flat is unchanged
        stack_min.pack_all(flat)
        return {'FINISHED'}


# ---------------------------------------------------------------- 4 composite
#
# Two ways, chosen with `method`:
#  EFFECT  the painting is its own compositor effect ("BFA Paint Over", Scene.compositor_effects).
#          Does not touch the user's node tree. The effect gets the picture so far as its Image
#          input. The list has no reorder call, so it stacks after whatever effects exist now.
#  SPLICE  Image node + Alpha Over spliced in front of the Group Output of the old
#          Scene.compositing_node_group (deprecated in 5.4).

FX_NAME = "BFA Paint Over"


def _ensure_comp_tree(scene):
    ng = scene.compositing_node_group
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new("Compositing Nodetree", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    out = ng.nodes.new("NodeGroupOutput")
    out.location = (400, 0)
    rl = ng.nodes.new("CompositorNodeRLayers")
    rl.location = (-300, 0)
    ng.links.new(rl.outputs["Image"], out.inputs[0])
    scene.compositing_node_group = ng
    scene.render.use_compositing = True
    return ng


def _group_output(ng):
    for n in ng.nodes:
        if n.bl_idname == 'NodeGroupOutput':
            return n
    return None


def _splice(scene, flat):
    ng = _ensure_comp_tree(scene)
    out = _group_output(ng)
    if out is None:
        return "Compositor tree has no Group Output"
    img_node = ng.nodes.get(NODE_IMAGE)
    over = ng.nodes.get(NODE_OVER)
    if img_node is None:
        img_node = ng.nodes.new("CompositorNodeImage")
        img_node.name = NODE_IMAGE
        img_node.label = "Paint"
    img_node.image = flat
    if over is None:
        over = ng.nodes.new("CompositorNodeAlphaOver")
        over.name = NODE_OVER
        over.label = "Paint Over"
        sock = out.inputs[0]
        src = sock.links[0].from_socket if sock.is_linked else None
        if src is None:
            # Group Output is unlinked: feed the render through from the Render Layers node
            rl = next((n for n in ng.nodes if n.bl_idname == 'CompositorNodeRLayers'), None)
            if rl is None:
                rl = ng.nodes.new("CompositorNodeRLayers")
                rl.location = (out.location.x - 600, out.location.y)
            src = rl.outputs["Image"]
        ng.links.new(src, over.inputs["Background"])
        ng.links.new(over.outputs[0], sock)
        over.location = (out.location.x - 250, out.location.y)
        img_node.location = (over.location.x - 250, over.location.y - 250)
    ng.links.new(img_node.outputs["Image"], over.inputs["Foreground"])
    over.inputs["Straight Alpha"].default_value = False   # flat is premultiplied
    return None


def _unsplice(scene):
    ng = scene.compositing_node_group
    if ng is None:
        return
    over = ng.nodes.get(NODE_OVER)
    img_node = ng.nodes.get(NODE_IMAGE)
    if over is not None:
        bg = over.inputs["Background"]
        src = bg.links[0].from_socket if bg.is_linked else None
        # Relink whatever was actually connected to our output (a node added after ours stays
        # connected), not just the Group Output.
        targets = [l.to_socket for l in over.outputs[0].links]
        ng.nodes.remove(over)
        if src is not None:
            for t in targets:
                ng.links.new(src, t)
    if img_node is not None:
        ng.nodes.remove(img_node)


def _fx_find(scene):
    return next((e for e in scene.compositor_effects if e.name == FX_NAME), None)


def _fx_add(scene, flat):
    eff = _fx_find(scene)
    if eff is None:
        prev_active = scene.compositor_effects.active
        eff = scene.compositor_effects.new(FX_NAME)
        ng = bpy.data.node_groups.new(FX_NAME, "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out='INPUT', socket_type='NodeSocketColor')
        ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
        gi = ng.nodes.new("NodeGroupInput")
        go = ng.nodes.new("NodeGroupOutput")
        im = ng.nodes.new("CompositorNodeImage")
        im.name = NODE_IMAGE
        ao = ng.nodes.new("CompositorNodeAlphaOver")
        ao.name = NODE_OVER
        gi.location, im.location, ao.location, go.location = (-300, 0), (-300, -250), (0, 0), (300, 0)
        ng.links.new(gi.outputs[0], ao.inputs["Background"])
        ng.links.new(im.outputs["Image"], ao.inputs["Foreground"])
        ng.links.new(ao.outputs[0], go.inputs[0])
        ao.inputs["Straight Alpha"].default_value = False
        eff.node_group = ng
        if prev_active is not None:
            try:
                scene.compositor_effects.active = prev_active   # do not steal the user's active effect
            except Exception:
                pass
    eff.node_group.nodes[NODE_IMAGE].image = flat
    eff.enable_for_render = True
    scene.render.use_compositing = True


def _fx_remove(scene):
    eff = _fx_find(scene)
    if eff is None:
        return
    ng = eff.node_group
    scene.compositor_effects.remove(eff)
    if ng is not None and ng.users == 0:
        bpy.data.node_groups.remove(ng)


class BFA_OT_composite_over_render(bpy.types.Operator):
    bl_idname = "bfa_paint.composite_over_render"
    bl_label = "Composite Over Render"
    bl_description = "Add the painting over every render with an Image node and Alpha Over"
    bl_options = {'REGISTER', 'UNDO'}

    image_name: StringProperty(default="", options={'SKIP_SAVE'})
    method: EnumProperty(
        name="Method", default='EFFECT',
        items=(('EFFECT', "Compositor Effect", "Own compositor effect, user's nodes untouched"),
               ('SPLICE', "Splice Nodes", "Nodes spliced in front of the Group Output")))

    def execute(self, context):
        flat = _flat_from(context, self.image_name)
        if flat is None:
            self.report({'ERROR'}, "No layered image")
            return {'CANCELLED'}
        scene = context.scene
        stack_min.flatten(flat)
        stack_min.pack_all(flat)
        if self.method == 'EFFECT':
            _fx_add(scene, flat)
        else:
            err = _splice(scene, flat)
            if err:
                self.report({'ERROR'}, err)
                return {'CANCELLED'}
        scene.render.use_compositing = True
        return {'FINISHED'}


class BFA_OT_composite_remove(bpy.types.Operator):
    bl_idname = "bfa_paint.composite_remove"
    bl_label = "Remove Composite"
    bl_description = "Remove the painting from the compositor and restore the previous links"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        _fx_remove(context.scene)
        _unsplice(context.scene)
        return {'FINISHED'}


# ---------------------------------------------------------------- 5 camera background

class BFA_OT_show_in_camera(bpy.types.Operator):
    bl_idname = "bfa_paint.show_in_camera"
    bl_label = "Show in Camera"
    bl_description = "Show the painting in front of the scene camera view"
    bl_options = {'REGISTER', 'UNDO'}

    image_name: StringProperty(default="", options={'SKIP_SAVE'})
    opacity: FloatProperty(name="Opacity", default=1.0, min=0.0, max=1.0)

    def execute(self, context):
        flat = _flat_from(context, self.image_name)
        cam = context.scene.camera
        if flat is None or cam is None:
            self.report({'ERROR'}, "Need a layered image and a scene camera")
            return {'CANCELLED'}
        stack_min.flatten(flat)
        cd = cam.data
        cd.show_background_images = True
        bg = next((b for b in cd.background_images if b.image == flat), None)
        if bg is None:
            bg = cd.background_images.new()
        bg.source = 'IMAGE'
        bg.image = flat
        bg.display_depth = 'FRONT'
        bg.frame_method = 'FIT'
        bg.alpha = self.opacity
        bg.show_background_image = True
        flat.update()
        flat.gl_free()      # drop the GPU texture so the 3D view re-uploads it
        for win in context.window_manager.windows:
            for area in win.screen.areas:
                if area.type == 'VIEW_3D':
                    area.tag_redraw()
        return {'FINISHED'}


class BFA_OT_show_in_camera_remove(bpy.types.Operator):
    bl_idname = "bfa_paint.show_in_camera_remove"
    bl_label = "Remove from Camera"
    bl_description = "Remove this painting from the camera background images"
    bl_options = {'REGISTER', 'UNDO'}

    image_name: StringProperty(default="", options={'SKIP_SAVE'})

    def execute(self, context):
        cam = context.scene.camera
        flat = _flat_from(context, self.image_name)
        if cam is None or flat is None:
            return {'CANCELLED'}
        cd = cam.data
        for b in list(cd.background_images):
            if b.image == flat:             # only this painting's entry, not other backgrounds
                cd.background_images.remove(b)
        return {'FINISHED'}


# ---------------------------------------------------------------- 6 camera planes

def bias_curve(u, bias, near, far):
    """Map u in 0..1 (0 = nearest plane) to 0..1 of the Near..Far range.

    Exponential curve, so neighbouring gaps keep a constant ratio:
        e(u, a) = (exp(a * u) - 1) / (exp(a) - 1),  a = |bias| * ln(far / near)
    bias < 0: f(u) = e(u, a). At bias -1 the distance is near * (far / near) ** u, geometric spacing
              bunched at the camera, each gap (far / near) ** (1 / (n - 1)) times the one before.
    bias = 0: a = 0, f(u) = u, even spacing.
    bias > 0: f(u) = 1 - e(1 - u, a), the mirror image, bunched at Far.
    In between, a scales linearly with |bias|.
    """
    a = abs(bias) * math.log(far / near) if far > near > 0.0 else 0.0
    if abs(a) < 1e-9:
        return u

    def e(x):
        return math.expm1(a * x) / math.expm1(a)
    return e(u) if bias < 0 else 1.0 - e(1.0 - u)


def camera_frame_at(scene, cam, distance):
    """(center_x, center_y, width, height) of the camera frame at distance, in camera space."""
    vf = cam.data.view_frame(scene=scene)
    xs = [v.x for v in vf]
    ys = [v.y for v in vf]
    cx, cy = (max(xs) + min(xs)) / 2.0, (max(ys) + min(ys)) / 2.0
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    if cam.data.type == 'ORTHO':
        return cx, cy, w, h
    k = distance / -vf[0].z
    return cx * k, cy * k, w * k, h * k


def _plane_mesh():
    me = bpy.data.meshes.get("BFA Paint Plane")
    if me is None:
        me = bpy.data.meshes.new("BFA Paint Plane")
        me.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new(name="UVMap")
        for l, co in zip(me.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
            uv.data[l.index].uv = co
        me.materials.append(None)      # one slot, linked per object so planes share the mesh
    return me


def _plane_material(name, image):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.name = "Image"
        tex.interpolation = 'Closest'
        tex.extension = 'EXTEND'
        em = nt.nodes.new("ShaderNodeEmission")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
        nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
        for i, n in enumerate((tex, em, tr, mix, out)):
            n.location = (i * 220, 0)
        mat.surface_render_method = 'BLENDED'
        mat.use_backface_culling = False
    mat.node_tree.nodes["Image"].image = image
    return mat


def find_planes(flat_name):
    return [o for o in bpy.data.objects if o.get(PLANE_PROP) == flat_name]


def build_planes(context, flat, near, far, bias, include_reference=False):
    scene = context.scene
    cam = scene.camera
    # reference layers (the render, traced photos) are not part of the painting: no plane
    layers = [i for i in range(stack_min.layer_count(flat))
              if stack_min.layer(flat, i)["visible"]
              and (include_reference or not stack_min.layer(flat, i)["reference"])]
    layers.sort(reverse=True)                  # top layer first = nearest
    n = len(layers)
    existing = {o.get(PLANE_LAYER): o for o in find_planes(flat.name)}
    me = _plane_mesh()
    result = []
    for k, li in enumerate(layers):
        L = stack_min.layer(flat, li)
        u = k / (n - 1) if n > 1 else 0.0
        d = near + (far - near) * bias_curve(u, bias, near, far)
        cx, cy, w, h = camera_frame_at(scene, cam, d)
        key = "L%03d" % li
        ob = existing.pop(key, None)
        if ob is None:
            ob = bpy.data.objects.new("%s.%s Plane" % (flat.name, L["name"]), me)
            ob[PLANE_PROP] = flat.name
            ob[PLANE_LAYER] = key
            scene.collection.objects.link(ob)
            ob.parent = cam
            ob.visible_shadow = False
        mat = _plane_material("%s.Plane" % L["image"].name, L["image"])
        ob.material_slots[0].link = 'OBJECT'
        ob.material_slots[0].material = mat
        # Planes must not inherit the camera's object scale (scale 2 would double distance and
        # size): cancel it with the parent inverse, the frame maths below are in unscaled units.
        sc = cam.matrix_world.to_scale()
        ob.matrix_parent_inverse = Matrix.Diagonal(
            (1.0 / (sc.x or 1.0), 1.0 / (sc.y or 1.0), 1.0 / (sc.z or 1.0))).to_4x4()
        ob.location = (cx, cy, -d)
        ob.rotation_euler = (0, 0, 0)
        ob.scale = (w, h, 1.0)
        ob["bfa_paint_distance"] = d
        result.append(ob)
    for ob in existing.values():               # layers that are gone or hidden now
        bpy.data.objects.remove(ob)
    return result


class BFA_OT_layers_to_camera_planes(bpy.types.Operator):
    bl_idname = "bfa_paint.layers_to_camera_planes"
    bl_label = "Layers to Camera Planes"
    bl_description = "Make one plane per visible layer in front of the camera, top layer nearest"
    bl_options = {'REGISTER', 'UNDO'}

    image_name: StringProperty(default="", options={'SKIP_SAVE'})
    near: FloatProperty(name="Near", default=1.0, min=0.001, soft_max=100.0, unit='LENGTH')
    far: FloatProperty(name="Far", default=10.0, min=0.001, soft_max=1000.0, unit='LENGTH')
    bias: FloatProperty(name="Bias", default=0.0, min=-1.0, max=1.0)
    include_reference: BoolProperty(name="Include Reference Layers", default=False)

    def execute(self, context):
        flat = _flat_from(context, self.image_name)
        if flat is None or context.scene.camera is None:
            self.report({'ERROR'}, "Need a layered image and a scene camera")
            return {'CANCELLED'}
        if self.far < self.near:
            self.report({'ERROR'}, "Far must not be smaller than Near")
            return {'CANCELLED'}
        build_planes(context, flat, self.near, self.far, self.bias, self.include_reference)
        return {'FINISHED'}


class BFA_OT_camera_planes_remove(bpy.types.Operator):
    bl_idname = "bfa_paint.camera_planes_remove"
    bl_label = "Remove Camera Planes"
    bl_description = "Delete the planes made from this layered image"
    bl_options = {'REGISTER', 'UNDO'}

    image_name: StringProperty(default="", options={'SKIP_SAVE'})

    def execute(self, context):
        flat = _flat_from(context, self.image_name)
        if flat is None:
            return {'CANCELLED'}
        for ob in find_planes(flat.name):
            bpy.data.objects.remove(ob)
        return {'FINISHED'}


# ---------------------------------------------------------------- 7 panel

class BFA_PG_settings(bpy.types.PropertyGroup):
    opacity: FloatProperty(name="Opacity", default=1.0, min=0.0, max=1.0)
    near: FloatProperty(name="Near", default=1.0, min=0.001, soft_max=100.0, unit='LENGTH')
    far: FloatProperty(name="Far", default=10.0, min=0.001, soft_max=1000.0, unit='LENGTH')
    bias: FloatProperty(name="Bias", default=0.0, min=-1.0, max=1.0)


class IMAGE_PT_bfa_paint_over(bpy.types.Panel):
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = "Paint Over"
    bl_label = "Paint Over"

    def draw(self, context):
        layout = self.layout
        st = context.window_manager.bfa_paint_spike
        layout.operator("bfa_paint.paint_over_render", icon='RENDER_RESULT')
        layout.operator("bfa_paint.paint_over_viewport", icon='VIEW3D')
        layout.operator("bfa_paint.refresh_render_layer", icon='FILE_REFRESH')
        layout.separator()
        layout.label(text="Paint back into the render")
        layout.operator("bfa_paint.composite_over_render", icon='NODE_COMPOSITING')
        layout.operator("bfa_paint.composite_remove", icon='X')
        layout.separator()
        layout.label(text="Camera")
        layout.prop(st, "opacity")
        op = layout.operator("bfa_paint.show_in_camera", icon='CAMERA_DATA')
        op.opacity = st.opacity
        layout.operator("bfa_paint.show_in_camera_remove", icon='X')
        layout.separator()
        layout.label(text="Camera planes")
        layout.prop(st, "near")
        layout.prop(st, "far")
        layout.prop(st, "bias", slider=True)
        op = layout.operator("bfa_paint.layers_to_camera_planes", icon='MESH_PLANE')
        op.near, op.far, op.bias = st.near, st.far, st.bias
        layout.operator("bfa_paint.camera_planes_remove", icon='X')


classes = (
    BFA_PG_settings,
    BFA_OT_paint_over_render, BFA_OT_paint_over_viewport, BFA_OT_refresh_render_layer,
    BFA_OT_composite_over_render, BFA_OT_composite_remove,
    BFA_OT_show_in_camera, BFA_OT_show_in_camera_remove,
    BFA_OT_layers_to_camera_planes, BFA_OT_camera_planes_remove,
    IMAGE_PT_bfa_paint_over,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.bfa_paint_spike = bpy.props.PointerProperty(type=BFA_PG_settings)
    bpy.app.handlers.render_post.append(_render_post)
    bpy.app.handlers.save_pre.append(_save_pre)


def unregister():
    for h, f in ((bpy.app.handlers.render_post, _render_post), (bpy.app.handlers.save_pre, _save_pre)):
        if f in h:
            h.remove(f)
    del bpy.types.WindowManager.bfa_paint_spike
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
