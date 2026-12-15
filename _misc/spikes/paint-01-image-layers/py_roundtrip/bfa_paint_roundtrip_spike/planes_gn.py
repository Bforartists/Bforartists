# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike, not shippable. Camera planes, option (b): one Geometry Nodes modifier.
"""Camera planes, option (b): ONE object with ONE Geometry Nodes modifier, one quad per layer.

How it connects: __init__.build_planes() calls build() with the layers in draw order and their depths
(sync.ordered). Depths are written into the host mesh as the point attribute ``bfa_depth`` (one vertex per
plane); sync.refresh() rewrites it when a depth changes, so the node tree itself never changes for that.
The tree is rebuilt only when the layer list changes (the plane materials are fixed in Set Material nodes).

    host mesh points (bfa_depth) -> Mesh to Points -> Set Position on the camera frame at that depth
    Active Camera -> Camera Info (inverse projection matrix, orthographic) + Object Info (location, rotation)
    -> Instance on Points (Grid 1x1 with UVs, camera rotation, frame size) -> Realize -> Set Material per layer

Invariants and reasons
- Depth is the distance along the camera axis (like the Depth pass). The camera object's scale is ignored.
- Draw order: one object is drawn in material order, EEVEE does not sort faces of one object, so the points
  are ordered farthest first (sync.ordered).
- The Set Material nodes carry the materials because the evaluated mesh of a Geometry Nodes object does not
  keep the host's material slots in Cycles.
- The host object's own transform is cancelled at the end, so moving it can not move the planes.
- The modifier has no inputs on purpose: everything comes from the painting, so there is one place to edit.
Limits: follows the *active* camera of the scene (a camera switch follows, planes are not tied to one camera);
needs Camera Info / Active Camera nodes (Blender 5.2+, checked on 5.4).

Follow Camera off (sync.apply_follow): the planes must stay where they are. The tree reads the point attribute
``bfa_follow`` (1 live, 0 frozen) and picks, per plane, the live camera values or the frozen ones that Python wrote
into the host mesh (``bfa_fpos`` centre in world space, ``bfa_frot`` Euler rotation, ``bfa_fsize`` width and height).
Python computes the frozen values from the camera frame snapshot and the layer's depth, so a depth edit still moves
the plane along the frozen camera axis; turning Follow Camera on again only flips ``bfa_follow``.
"""

import bpy

GROUP = "BFA Paint Camera Planes"
PLANE_PROP = "bfa_paint_plane"
PLANE_METHOD = "bfa_paint_method"
VERSION = 5


class _B:
    """Tiny node builder."""

    def __init__(self, nt):
        self.nt = nt
        self.x = 0

    def node(self, idname, **kw):
        n = self.nt.nodes.new(idname)
        for k, v in kw.items():
            setattr(n, k, v)
        n.location = (self.x, 0)
        self.x += 180
        return n

    def link(self, out, inp):
        self.nt.links.new(out, inp)

    def math(self, op, a, b=None, c=None):
        n = self.node("ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = float(v)
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]

    def vmath(self, op, a, b=None):
        n = self.node("ShaderNodeVectorMath", operation=op)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (tuple, list)):
                n.inputs[i].default_value = v
            else:
                self.link(v, n.inputs[i])
        return n.outputs[0]


def _interface(ng):
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')


def _camera_only(ob):
    """Seen by the camera only: the planes must not light, shadow or reflect in the scene (Cycles)."""
    ob.visible_shadow = False
    ob.visible_diffuse = ob.visible_glossy = ob.visible_transmission = ob.visible_volume_scatter = False


def group_name(flat_name):
    return "%s %s" % (GROUP, flat_name)


def get_group(flat_name, materials):
    """One tree per painting: the plane materials are fixed in Set Material nodes (one per layer), because
    the Geometry Nodes output mesh does not keep the host object's material slots in Cycles."""
    name = group_name(flat_name)
    # The tree is rebuilt IN PLACE: deleting it and making a new one on every layer change broke undo (an
    # assert in the node tree cache while the depsgraph of the undo rebuilt its relations, then a hang).
    ng = bpy.data.node_groups.get(name)
    if ng is None:
        ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
        _interface(ng)
    else:
        ng.nodes.clear()
    ng["bfa_version"] = VERSION
    b = _B(ng)
    gin = ng.nodes.new("NodeGroupInput")
    gout = ng.nodes.new("NodeGroupOutput")
    gin.location = (-1800, 0)
    gout.location = (2400, 0)

    # The host mesh has one vertex per plane (nearest first) with the float attribute "bfa_depth",
    # written by sync.py from the painting's depth settings. Nothing is computed from near/far here.
    mtp = b.node("GeometryNodeMeshToPoints")
    b.link(gin.outputs[0], mtp.inputs["Mesh"])
    idx = b.node("GeometryNodeInputIndex")
    nd = b.node("GeometryNodeInputNamedAttribute", data_type='FLOAT')
    nd.inputs["Name"].default_value = "bfa_depth"
    dist = nd.outputs["Attribute"]

    # ---- camera
    cam = b.node("GeometryNodeInputActiveCamera")
    ci = b.node("GeometryNodeCameraInfo")
    b.link(cam.outputs[0], ci.inputs["Camera"])
    oi = b.node("GeometryNodeObjectInfo")
    oi.transform_space = 'ORIGINAL'
    b.link(cam.outputs[0], oi.inputs["Object"])
    inv = b.node("FunctionNodeInvertMatrix")
    b.link(ci.outputs["Projection Matrix"], inv.inputs[0])
    pa = b.node("FunctionNodeProjectPoint")
    pa.inputs["Vector"].default_value = (-1.0, -1.0, -1.0)
    b.link(inv.outputs[0], pa.inputs["Transform"])
    pb = b.node("FunctionNodeProjectPoint")
    pb.inputs["Vector"].default_value = (1.0, 1.0, -1.0)
    b.link(inv.outputs[0], pb.inputs["Transform"])
    sa = b.node("ShaderNodeSeparateXYZ")
    b.link(pa.outputs[0], sa.inputs[0])
    # perspective: scale the near-plane corners to distance d. orthographic: keep them.
    kp = b.math('DIVIDE', dist, b.math('MULTIPLY', sa.outputs["Z"], -1.0))
    ortho = b.node("GeometryNodeSwitch", input_type='FLOAT')
    b.link(ci.outputs["Is Orthographic"], ortho.inputs["Switch"])
    b.link(kp, ortho.inputs["False"])
    ortho.inputs["True"].default_value = 1.0
    k = ortho.outputs[0]
    summ = b.vmath('ADD', pa.outputs[0], pb.outputs[0])
    size = b.vmath('SUBTRACT', pb.outputs[0], pa.outputs[0])
    cx_node = b.node("ShaderNodeVectorMath", operation='SCALE')
    b.link(summ, cx_node.inputs[0])
    b.link(b.math('MULTIPLY', k, 0.5), cx_node.inputs[3])
    sz_node = b.node("ShaderNodeVectorMath", operation='SCALE')
    b.link(size, sz_node.inputs[0])
    b.link(k, sz_node.inputs[3])
    sep = b.node("ShaderNodeSeparateXYZ")
    b.link(cx_node.outputs[0], sep.inputs[0])
    comb = b.node("ShaderNodeCombineXYZ")
    b.link(sep.outputs["X"], comb.inputs["X"])
    b.link(sep.outputs["Y"], comb.inputs["Y"])
    b.link(b.math('MULTIPLY', dist, -1.0), comb.inputs["Z"])
    rot = b.node("FunctionNodeRotateVector")
    b.link(comb.outputs[0], rot.inputs["Vector"])
    b.link(oi.outputs["Rotation"], rot.inputs["Rotation"])
    world_live = b.vmath('ADD', rot.outputs[0], oi.outputs["Location"])

    # Follow Camera: live camera values or the frozen ones stored on the host mesh points
    nf = b.node("GeometryNodeInputNamedAttribute", data_type='FLOAT')
    nf.inputs["Name"].default_value = "bfa_follow"
    fol = b.node("FunctionNodeCompare", data_type='FLOAT', operation='GREATER_THAN')
    fol.inputs["B"].default_value = 0.5
    b.link(nf.outputs["Attribute"], fol.inputs["A"])

    def named_vec(name):
        n = b.node("GeometryNodeInputNamedAttribute", data_type='FLOAT_VECTOR')
        n.inputs["Name"].default_value = name
        return n.outputs["Attribute"]

    def pick(kind, live, frozen):
        sw = b.node("GeometryNodeSwitch", input_type=kind)
        b.link(fol.outputs["Result"], sw.inputs["Switch"])
        b.link(live, sw.inputs["True"])
        b.link(frozen, sw.inputs["False"])
        return sw.outputs[0]

    world = pick('VECTOR', world_live, named_vec("bfa_fpos"))
    erot = b.node("FunctionNodeEulerToRotation")
    b.link(named_vec("bfa_frot"), erot.inputs["Euler"])
    plane_rot = pick('ROTATION', oi.outputs["Rotation"], erot.outputs[0])
    ssep = b.node("ShaderNodeSeparateXYZ")
    b.link(sz_node.outputs[0], ssep.inputs[0])
    scomb = b.node("ShaderNodeCombineXYZ")
    b.link(ssep.outputs["X"], scomb.inputs["X"])
    b.link(ssep.outputs["Y"], scomb.inputs["Y"])
    scomb.inputs["Z"].default_value = 1.0
    fsz = b.node("ShaderNodeSeparateXYZ")
    b.link(named_vec("bfa_fsize"), fsz.inputs[0])
    fcomb = b.node("ShaderNodeCombineXYZ")
    b.link(fsz.outputs["X"], fcomb.inputs["X"])
    b.link(fsz.outputs["Y"], fcomb.inputs["Y"])
    fcomb.inputs["Z"].default_value = 1.0
    plane_scale = pick('VECTOR', scomb.outputs[0], fcomb.outputs[0])

    # ---- geometry
    setpos = b.node("GeometryNodeSetPosition")
    b.link(mtp.outputs[0], setpos.inputs["Geometry"])
    b.link(world, setpos.inputs["Position"])
    store = b.node("GeometryNodeStoreNamedAttribute", data_type='INT', domain='POINT')
    store.inputs["Name"].default_value = "bfa_layer"
    b.link(setpos.outputs[0], store.inputs["Geometry"])
    b.link(idx.outputs[0], store.inputs["Value"])
    grid = b.node("GeometryNodeMeshGrid")
    grid.inputs["Size X"].default_value = 1.0
    grid.inputs["Size Y"].default_value = 1.0
    grid.inputs["Vertices X"].default_value = 2
    grid.inputs["Vertices Y"].default_value = 2
    suv = b.node("GeometryNodeStoreNamedAttribute", data_type='FLOAT2', domain='CORNER')
    suv.inputs["Name"].default_value = "UVMap"
    b.link(grid.outputs["Mesh"], suv.inputs["Geometry"])
    b.link(grid.outputs["UV Map"], suv.inputs["Value"])
    iop = b.node("GeometryNodeInstanceOnPoints")
    b.link(store.outputs[0], iop.inputs["Points"])
    b.link(suv.outputs[0], iop.inputs["Instance"])
    b.link(plane_rot, iop.inputs["Rotation"])
    b.link(plane_scale, iop.inputs["Scale"])
    real = b.node("GeometryNodeRealizeInstances")
    b.link(iop.outputs[0], real.inputs[0])
    na = b.node("GeometryNodeInputNamedAttribute", data_type='INT')
    na.inputs["Name"].default_value = "bfa_layer"
    prev = real.outputs[0]
    for k, mat in enumerate(materials):
        cmp = b.node("FunctionNodeCompare", data_type='INT', operation='EQUAL')
        cmp.inputs["B"].default_value = k
        b.link(na.outputs["Attribute"], cmp.inputs["A"])
        sm = b.node("GeometryNodeSetMaterial")
        sm.inputs["Material"].default_value = mat
        b.link(prev, sm.inputs["Geometry"])
        b.link(cmp.outputs["Result"], sm.inputs["Selection"])
        prev = sm.outputs[0]
    # cancel the host object's transform
    selfo = b.node("GeometryNodeSelfObject")
    sinfo = b.node("GeometryNodeObjectInfo")
    sinfo.transform_space = 'ORIGINAL'
    b.link(selfo.outputs[0], sinfo.inputs["Object"])
    sinv = b.node("FunctionNodeInvertMatrix")
    b.link(sinfo.outputs["Transform"], sinv.inputs[0])
    tg = b.node("GeometryNodeTransform")
    b.link(prev, tg.inputs["Geometry"])
    b.link(sinv.outputs[0], tg.inputs["Transform"])
    b.link(tg.outputs[0], gout.inputs[0])
    return ng


def _find_object(flat_name):
    for o in bpy.data.objects:
        if o.get(PLANE_PROP) == flat_name and o.get(PLANE_METHOD) == 'NODES':
            return o
    return None


def find_object(flat_name):
    return _find_object(flat_name)


def modifier(ob):
    return ob.modifiers.get("Paint Planes") if ob is not None else None


def socket_id(ng, name):
    for it in ng.interface.items_tree:
        if it.item_type == 'SOCKET' and it.name == name and it.in_out == 'INPUT':
            return it.identifier
    return None


def build(scene, flat, layers, depths, plane_material):
    """layers: [(layer_key, layer_dict)] nearest first, depths: one float each. One object for all."""
    ob = _find_object(flat.name)
    if ob is None:
        me = bpy.data.meshes.new("%s.Planes" % flat.name)
        ob = bpy.data.objects.new("%s.Planes" % flat.name, me)
        ob[PLANE_PROP] = flat.name
        ob[PLANE_METHOD] = 'NODES'
        scene.collection.objects.link(ob)
        _camera_only(ob)
        ob.lock_location = ob.lock_rotation = ob.lock_scale = (True, True, True)
        ob.modifiers.new("Paint Planes", 'NODES')
    me = ob.data
    n = len(layers)
    me.clear_geometry()
    me.vertices.add(n)
    for name, kind in (("bfa_depth", 'FLOAT'), ("bfa_follow", 'FLOAT'), ("bfa_fpos", 'FLOAT_VECTOR'),
                       ("bfa_frot", 'FLOAT_VECTOR'), ("bfa_fsize", 'FLOAT_VECTOR')):
        if name not in me.attributes:
            me.attributes.new(name, kind, 'POINT')
    me.attributes["bfa_follow"].data.foreach_set("value", [1.0] * n)
    me.materials.clear()
    mats = [plane_material("%s.Plane" % L["image"].name, L["image"]) for key, L in layers]
    ob.modifiers.get("Paint Planes").node_group = get_group(flat.name, mats)
    set_depths(ob, depths)
    return ob


def set_depths(ob, depths):
    me = ob.data
    if len(me.vertices) != len(depths):
        return False
    me.attributes["bfa_depth"].data.foreach_set("value", [float(d) for d in depths])
    me.update()
    ob.update_tag()
    return True


def set_follow(ob, follow, snap, depths, placement):
    """Write the live / frozen switch and, when frozen, the frozen placement of every plane. ``placement`` is
    sync.frozen_placement (distance -> centre, euler, size). The depths are the ones of the planes, in vertex order."""
    me = ob.data
    n = len(me.vertices)
    if n != len(depths):
        return False
    me.attributes["bfa_follow"].data.foreach_set("value", [1.0 if follow else 0.0] * n)
    if not follow and snap is not None:
        pos, rot, size = [], [], []
        for d in depths:
            c, e, sz = placement(snap, d)
            pos.extend(c)
            rot.extend(e)
            size.extend((sz[0], sz[1], 0.0))
        me.attributes["bfa_fpos"].data.foreach_set("vector", pos)
        me.attributes["bfa_frot"].data.foreach_set("vector", rot)
        me.attributes["bfa_fsize"].data.foreach_set("vector", size)
    me.update()
    ob.update_tag()
    return True


def remove(flat_name):
    ob = _find_object(flat_name)
    if ob is not None:
        me = ob.data
        bpy.data.objects.remove(ob)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)
    ng = bpy.data.node_groups.get(group_name(flat_name))
    if ng is not None and ng.users == 0:
        bpy.data.node_groups.remove(ng)
