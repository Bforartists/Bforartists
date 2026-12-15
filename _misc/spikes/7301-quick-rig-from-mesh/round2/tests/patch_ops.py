"""patch_ops.py - review patch of the redo panel defaults (ops.py) and the armature display (build.py). Plain python, run once on the patched copy."""
import os, sys
D = sys.argv[1]
p = os.path.join(D, 'ops.py'); s = open(p).read()
old = '''    bone_length_auto: BoolProperty(name="Auto Bone Length", description="Thick parts get long bones, thin parts short ones",
                                   default=True)
    bone_length: FloatProperty(name="Bone Length", description="Longest bone in local radii", default=3.5, min=0.5, max=20.0)'''
new = '''    # Review patch: Auto sets a bone COUNT per limb from its length (chains.chain_bone_count); the factor is one bone per that many
    # mean radii of the limb. Default 12 gives about the Auto total on the 28 test shapes, so unticking Auto does not jump.
    bone_length_auto: BoolProperty(name="Auto Bone Length", description="Each limb gets a bone count from its length: a twig 2 or 3, a tentacle about 6",
                                   default=True)
    bone_length: FloatProperty(name="Bone Length", description="Length of one bone in thicknesses of its limb (larger = fewer bones)",
                               default=12.0, min=1.0, max=40.0)'''
assert old in s; s = s.replace(old, new)
old = '''    straighten: FloatProperty(name="Straighten", description="Nearly straight runs become one bone (tolerance in local radii)",
                              default=0.5, min=0.0, max=3.0)'''
new = '''    straighten: FloatProperty(name="Straighten", description="Nearly straight runs become one bone (tolerance in local radii)",
                              default=1.0, min=0.0, max=3.0)   # review patch: 0.5 -> 1.0 (pipeline.STRAIGHTEN_DEFAULT; the chain stays inside the limb)'''
assert old in s; s = s.replace(old, new)
open(p, 'w').write(s)
p = os.path.join(D, 'build.py'); s = open(p).read()
old = '''    ob = bpy.data.objects.new(name, arm)
    (collection or context.scene.collection).objects.link(ob)'''
new = '''    ob = bpy.data.objects.new(name, arm)
    # Review patch: In Front, so the new bones show through the mesh at once (most of them lie inside it: after the click an animator saw
    # no change on the duck). A display flag of the object, plain data that Blender opens the same.
    ob.show_in_front = True
    (collection or context.scene.collection).objects.link(ob)'''
assert old in s; s = s.replace(old, new)
open(p, 'w').write(s)
print('patched')
