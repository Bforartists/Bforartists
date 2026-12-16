# SPDX-License-Identifier: GPL-3.0-or-later
# Review of #7325: lists the sockets of the node kinds the review graph uses (names, types, defaults), headless.
import os, sys, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import rboot
rboot.enable()
KINDS = ["LinkStretchTo", "LinkDampedTrack", "LinkSplineIK", "LinkLimitRotation", "UtilityDriver", "UtilityDriverVariable", "UtilityFCurve",
         "UtilityKeyframe", "LinkDrivenParameter", "MantisNodeGroup", "xFormGeometryObject", "InputExistingGeometryObject", "xFormGetBone",
         "UtilityMetaRig", "UtilityIntToString", "MathStaticFloat", "MathStaticInt", "UtilityPointFromCurve", "UtilityMatricesFromCurve",
         "UtilityMatrixFromCurve", "MantisSchemaGroup", "xFormBoneNode", "UtilityCustomProperty", "UtilityDeclareCollections", "InputWidget"]
SK = ["SchemaIndex", "SchemaArrayInput", "SchemaArrayOutput", "SchemaConstInput", "SchemaConstOutput", "SchemaOutgoingConnection",
      "SchemaIncomingConnection", "SchemaArrayInputGet", "SchemaArrayInputAll"]
out = {}
t = bpy.data.node_groups.new("probe", "MantisTree")
st = bpy.data.node_groups.new("probe_schema", "SchemaTree")
for kinds, tree in ((KINDS, t), (SK, st)):
    for k in kinds:
        try:
            n = tree.nodes.new(k)
        except Exception as e:
            out[k] = "ERR " + str(e)[:200]
            continue

        def dv(s):
            v = getattr(s, "default_value", None)
            try:
                return list(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
            except Exception:
                return str(v)
        out[k] = {"in": [(s.name, s.bl_idname, str(dv(s))[:40]) for s in n.inputs], "out": [(s.name, s.bl_idname) for s in n.outputs]}
json.dump(out, open(os.path.join(rboot.REVIEW, "results", "probe_sockets.json"), "w"), indent=1, default=str)
print("PROBE DONE")
