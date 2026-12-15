# SPDX-License-Identifier: GPL-3.0-or-later
# Spike #7325 (bridge): the two-bone IK/FK arm as a Mantis graph, built from Python when the file has no tree of that name.
# Why a script here: the spike has no stored graph part yet; a real part would ship the graph as data (a .rig file or a node group in parts.blend).
# (Copy of code/arm_graph.py of the audit; the header below is the audit's.)
# Spike #7325: builds a two-bone IK/FK arm as a Mantis graph (MantisTree) from Python.
# Inputs of the graph are four vector input nodes (Shoulder, Elbow, Wrist, Tip) and one string node (Side).
# Why a script and not a hand-made .blend: the graph must be reproducible and diffable; the node
# layout (columns) is set here so a screenshot of the editor reads left to right:
#   inputs -> vector math -> bone matrices -> bones with their constraints -> armature.
# Why the output sockets for custom properties are added by hand: Mantis creates them in the node's
# display_update(), which needs a node editor space; headless there is none (measured, see AUDIT.md).
import bpy

COL = 330   # horizontal grid
ROW = 230


class Graph:
    def __init__(self, tree, prefix="", row0=0):
        self.tree = tree
        self.count = 0
        self.prefix = prefix   # lets several arms live in one tree (the larger test graph)
        self.row0 = row0

    def n(self, idname, name, col, row, label=None, **vals):
        node = self.tree.nodes.new(idname)
        node.name = self.prefix + name
        node.label = label or name
        # bone and constraint nodes (columns 12 and up) are tall (a bone node has 70 sockets): more room between their rows
        node.location = (col * COL, -(row + self.row0) * ROW * (2.0 if col >= 12 else 1.0))
        for k, v in vals.items():
            sock = node.inputs[k.replace("__", " ")]
            sock.default_value = v
        self.count += 1
        return node

    def link(self, a, out, b, inp):
        o = a.outputs[out] if isinstance(out, (str, int)) else out
        i = b.inputs[inp] if isinstance(inp, (str, int)) else inp
        return self.tree.links.new(o, i)


def vec_op(g, name, op, col, row, a=None, b=None, scalar=None):
    node = g.n("MathStaticVector", name, col, row, Operation=op)
    if a is not None:
        g.link(*a, node, "Vector A")
    if b is not None:
        g.link(*b, node, "Vector B")
    if scalar is not None:
        g.link(*scalar, node, "Scalar A")
    return node


def build_arm_tree(name="Arm_IKFK", joints=None, side=".L", armature_name="Arm", tree=None, prefix="", row0=0):
    """joints: dict Shoulder/Elbow/Wrist/Tip -> (x, y, z). Returns (tree, graph)."""
    if tree is None:
        tree = bpy.data.node_groups.new(name, "MantisTree")
        tree.use_fake_user = True
    g = Graph(tree, prefix, row0)
    j = joints or {"Shoulder": (0.2, 0.0, 1.4), "Elbow": (0.45, 0.03, 1.15),
                   "Wrist": (0.70, 0.0, 0.95), "Tip": (0.80, 0.0, 0.88)}
    # ---- inputs (column 0)
    pts = {}
    for i, k in enumerate(("Shoulder", "Elbow", "Wrist", "Tip")):
        nd = g.n("InputVectorNode", "In_" + k, 0, i, label="Joint " + k)
        nd.outputs[0].default_value = j[k]
        pts[k] = (nd, 0)
    side_n = g.n("InputStringNode", "In_Side", 0, 4, label="Side")
    side_n.outputs[0].default_value = side

    # ---- vector math (columns 1-3)
    dU = vec_op(g, "dUpper", "SUBTRACT", 1, 0, a=pts["Elbow"], b=pts["Shoulder"])
    dF = vec_op(g, "dFore", "SUBTRACT", 1, 1, a=pts["Wrist"], b=pts["Elbow"])
    mid = vec_op(g, "MidSW", "LINEAR_INTERP", 1, 2, a=pts["Shoulder"], b=pts["Wrist"])
    mid.inputs["Scalar A"].default_value = 0.5
    nrm = vec_op(g, "BendPlaneNormal", "CROSS", 2, 0, a=(dU, 0), b=(dF, 0))
    bend = vec_op(g, "BendVector", "SUBTRACT", 2, 2, a=pts["Elbow"], b=(mid, 0))
    ulen = vec_op(g, "UpperLength", "LENGTH", 2, 1, a=(dU, 0))
    # the pole must stand sideways of the limb axis: take the bend vector (elbow minus the middle of shoulder-wrist) and remove its part along the axis
    axis = vec_op(g, "LimbAxis", "SUBTRACT", 1, 3, a=pts["Wrist"], b=pts["Shoulder"])
    axis_u = vec_op(g, "LimbAxisUnit", "NORMALIZE", 2, 3, a=(axis, 0))
    along = vec_op(g, "BendAlongAxis", "DOT", 3, 3, a=(bend, 0), b=(axis_u, 0))
    along_v = vec_op(g, "BendAlongVector", "SCALE", 4, 1, a=(axis_u, 0), scalar=(along, 1))
    bend_perp = vec_op(g, "BendSideways", "SUBTRACT", 5, 1, a=(bend, 0), b=(along_v, 0))
    pole_off = vec_op(g, "PoleOffset", "SCALE", 6, 2, a=(bend_perp, 0), scalar=(ulen, 1))
    pole_pos = vec_op(g, "PolePos", "ADD", 7, 2, a=pts["Elbow"], b=(pole_off, 0))
    # a quarter upper arm for the pole bone length: scale the offset by 0.25 via a second static vector
    quarter = g.n("MathStaticVector", "PoleLenQuarter", 7, 3, Operation="MULTIPLY")
    g.link(pole_off, 0, quarter, "Vector A")
    quarter.inputs["Vector B"].default_value = (0.25, 0.25, 0.25)
    pole_tail = vec_op(g, "PoleTail", "ADD", 8, 3, a=(pole_pos, 0), b=(quarter, 0))

    # ---- bone matrices: head -> tail -> roll aligned so that local X is the hinge
    def matrix_chain(prefix, head, tail, col, row, align=True):
        m1 = g.n("UtilityMatrixSetLocation", prefix + "_Head", col, row)
        g.link(*head, m1, "Location")
        m2 = g.n("UtilitySetBoneMatrixTail", prefix + "_Tail", col + 1, row)
        g.link(m1, 0, m2, "Matrix")
        g.link(*tail, m2, "Tail Location")
        if not align:
            return m2
        m3 = g.n("UtilityMatrixAlignRoll", prefix + "_Roll", col + 2, row)
        g.link(m2, 0, m3, "Matrix")
        g.link(roll_dir, 0, m3, "Alignment Vector")
        return m3

    # roll: the bone's X axis (the elbow's hinge, as in the kit's recipes) must stand on the bend plane normal, so its Z axis points along normal x axis
    roll_dir = vec_op(g, "RollAlignDir", "CROSS", 8, 5, a=(nrm, 0), b=(axis_u, 0))
    M_up = matrix_chain("M_Upper", pts["Shoulder"], pts["Elbow"], 9, 5)
    M_fo = matrix_chain("M_Fore", pts["Elbow"], pts["Wrist"], 9, 6)
    M_ha = matrix_chain("M_Hand", pts["Wrist"], pts["Tip"], 9, 7)
    M_po = matrix_chain("M_Pole", (pole_pos, 0), (pole_tail, 0), 9, 8, align=False)

    # ---- armature (column 9)
    arm = g.n("xFormArmatureNode", "Armature", 13, -2, Name=armature_name)

    # ---- bones
    def inherit(prefix, parent_node, col, row):
        nd = g.n("linkInherit", prefix + "_Parent", col, row)
        g.link(parent_node, "xForm Out", nd, "Parent")
        return nd

    def name_node(base, col, row):
        nd = g.n("UtilityCatStrings", "Name_" + base, col, row, label=base, String_1=base)
        g.link(side_n, 0, nd, "String_2")
        return nd

    bones = {}

    def bone(key, matrix_node, parent, col, row, collection, deform=False, constraints=(), props=()):
        """constraints: list of node builders (callables taking the previous relationship output)"""
        nm = name_node(key, col, row)
        b = g.n("xFormBoneNode", "B_" + key, col + 4, row, Deform=deform)
        b.inputs["Bone Collection"].default_value = collection
        g.link(nm, 0, b, "Name")
        g.link(matrix_node, 0, b, "Matrix")
        parent_rel = inherit(key, parent, col + 2, row)
        rel = (parent_rel, "Inheritance")
        for i, mk in enumerate(constraints):
            c = mk(col + 3, row, i)
            g.link(rel[0], rel[1], c, "Input Relationship")
            rel = (c, "Output Relationship")
        g.link(rel[0], rel[1], b, "Relationship")
        bones[key] = b
        return b

    # FK chain
    bone("fk_upper_arm", M_up, arm, 12, 0, "FK")
    bone("fk_forearm", M_fo, bones["fk_upper_arm"], 12, 1, "FK")
    bone("fk_hand", M_ha, bones["fk_forearm"], 12, 2, "FK")

    # IK controls and mechanism chain
    ikh = bone("ik_hand", M_ha, arm, 12, 3, "IK")
    ikp = bone("ik_arm_pole", M_po, arm, 12, 4, "IK")
    prop = g.n("UtilityCustomProperty", "Prop_ik", 12, 9, label="ik switch", Name="ik", Type="FLOAT")
    prop.inputs["Default (Float)"].default_value = 1.0
    prop.inputs["Min (Float)"].default_value = 0.0
    prop.inputs["Max (Float)"].default_value = 1.0
    prop.inputs["Soft Min (Float)"].default_value = 0.0
    prop.inputs["Soft Max (Float)"].default_value = 1.0
    g.link(prop, 0, ikh, "Custom Properties")
    ikh.outputs.new("ParameterFloatSocket", "ik")  # what display_update would add in an editor
    sw = g.n("UtilitySwitch", "Switch_ik", 12, 10, label="ik -> influence")
    g.link(ikh, "ik", sw, "Parameter")

    bone("mch_ik_upper_arm", M_up, arm, 12, 5, "MCH")

    def ik_con(col, row, i):
        c = g.n("LinkInverseKinematics", "IK_forearm", col, row, label="IK 2 bones")
        c.inputs["Chain Length"].default_value = 2
        g.link(ikh, "xForm Out", c, "Target")
        g.link(ikp, "xForm Out", c, "Pole Target")
        return c
    bone("mch_ik_forearm", M_fo, bones["mch_ik_upper_arm"], 12, 6, "MCH", constraints=(ik_con,))

    # deform chain: FK first, IK on top with influence = ik
    def ct(target_key, influenced, label):
        def mk(col, row, i):
            c = g.n("LinkCopyTransforms", "CT_%s_%s" % (label, bones_name_hint[0]), col + (i * 0), row,
                    label="Copy %s" % target_key)
            g.link(bones[target_key], "xForm Out", c, "Target")
            if influenced:
                g.link(sw, "Driver", c, "Influence")
            return c
        return mk
    bones_name_hint = [""]
    for key, fk, ik, parent in (("DEF-upper_arm", "fk_upper_arm", "mch_ik_upper_arm", arm),
                                ("DEF-forearm", "fk_forearm", "mch_ik_forearm", None),
                                ("DEF-hand", "fk_hand", "ik_hand", None)):
        bones_name_hint[0] = key
        mat = {"DEF-upper_arm": M_up, "DEF-forearm": M_fo, "DEF-hand": M_ha}[key]
        par = parent or bones[{"DEF-forearm": "DEF-upper_arm", "DEF-hand": "DEF-forearm"}[key]]
        row = {"DEF-upper_arm": 7, "DEF-forearm": 8, "DEF-hand": 9}[key]
        bone(key, mat, par, 12, row, "DEF", deform=True,
             constraints=(ct(fk, False, "fk"), ct(ik, True, "ik")))
    return tree, g, bones


def execute(tree, context=None):
    """The headless call sequence the add-on uses for the editor: parse, then execute."""
    context = context or bpy.context
    tree.do_live_update = False  # we drive execution ourselves; avoids handler-triggered runs
    err = tree.update_tree(None, force=True)  # None: display_update needs a node editor space
    tree.execute_tree(context)
    return err
