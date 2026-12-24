"""Review rigs: made by script with joints known beforehand (not read from any chain logic), plus the generated legs of two production rig generators, whose joints are those of their
own hand-placed metarig. Writes rigs/<name>.blend and rigs/<name>.json (truth in armature space)."""
import bpy, os, json
from mathutils import Vector as V
H = os.path.dirname(os.path.abspath(__file__)); SPLIT = "" + os.environ.get("RIG_TESTFILES", ".") + "/rigs/"
OUT = os.path.join(H, "rigs")

def new(name):
    bpy.ops.wm.read_homefile(use_empty=True)
    a = bpy.data.armatures.new(name); o = bpy.data.objects.new(name, a)
    bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT')
    def b(n, h, t, p=None, d=True, conn=False):
        e = a.edit_bones.new(n); e.head, e.tail = V(h), V(t); e.use_deform = d
        if p: e.parent = a.edit_bones[p]; e.use_connect = conn
        return n
    return o, b

def con(o, bone, typ, target, **kw):
    c = o.pose.bones[bone].constraints.new(typ); c.target = o; c.subtarget = target
    for k, v in kw.items(): setattr(c, k, v)
    return c

def save(o, name, truth, tpl, what):
    bpy.ops.object.mode_set(mode='OBJECT') if o.mode != 'OBJECT' else None
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, name + ".blend"), compress=True)
    json.dump(dict(rig=o.name, truth=[list(t) for t in truth], template=tpl, what=what), open(os.path.join(OUT, name + ".json"), "w"))
    print("RIG", name, len(o.data.bones))

SH, EL, WR, TIP = V((.18, 0, 1.40)), V((.44, .02, 1.30)), V((.68, -.02, 1.20)), V((.77, -.03, 1.16))
def lerp(a, b, t): return a + (b - a) * t

# 1 production arm: clavicle and fingers deform, twist helpers beside the chain, IK with pole, FK controls off the chain, a root
o, b = new("Hero Arm")
b("root", (0, 0, 0), (0, .2, 0), d=False)
b("DEF-clavicle.L", (.02, 0, 1.42), SH, "root")
b("DEF-upper_arm.L", SH, EL, "DEF-clavicle.L", conn=True)
b("DEF-upper_twist.L", SH, lerp(SH, EL, .5), "DEF-clavicle.L")
b("DEF-forearm.L", EL, WR, "DEF-upper_arm.L", conn=True)
b("DEF-fore_twist_1.L", lerp(EL, WR, .33), lerp(EL, WR, .66), "DEF-forearm.L")
b("DEF-fore_twist_2.L", lerp(EL, WR, .66), WR, "DEF-forearm.L")
b("DEF-hand.L", WR, TIP, "DEF-forearm.L", conn=True)
for i, y in enumerate((-.03, 0, .03)):
    p = "DEF-hand.L"; q = TIP + V((0, y, 0))
    for k in range(3):
        r = q + V((.035, 0, -.012)); p = b("DEF-finger%d_%d.L" % (i, k), q, r, p); q = r
b("CTRL-ik_hand.L", WR, WR + V((.1, 0, 0)), "root", d=False)
b("CTRL-pole.L", EL + V((0, .45, 0)), EL + V((0, .5, 0)), "root", d=False)
for n, h, t in (("CTRL-fk_upper.L", SH, EL), ("CTRL-fk_fore.L", EL, WR)): b(n, h + V((0, .1, 0)), t + V((0, .1, 0)), "root", d=False)
bpy.ops.object.mode_set(mode='POSE')
c = con(o, "DEF-forearm.L", 'IK', "CTRL-ik_hand.L", chain_count=2); 
save(o, "hero_arm", [SH, EL, WR, TIP], "arm", "clavicle and fingers in the deform chain, twist helpers, IK")

# 2 leg with gaps, bones not connected, mixed names, no suffix scheme
HI, KN, AN, TO = V((.1, 0, .92)), V((.1, -.03, .50)), V((.1, .02, .09)), V((.1, -.2, .02))
o, b = new("bein_rig")
b("Master", (0, 0, 0), (0, .3, 0), d=False)
b("Bip01 L Thigh", HI, lerp(HI, KN, .82), "Master")
b("unterschenkel_l", KN, lerp(KN, AN, .80), "Bip01 L Thigh")
b("LeftFoot", AN, lerp(AN, TO, .6), "unterschenkel_l")
b("toe.L.003", lerp(AN, TO, .7), TO, "LeftFoot")
b("ik", AN, AN + V((0, .1, 0)), "Master", d=False)
bpy.ops.object.mode_set(mode='POSE')
save(o, "gap_leg", [HI, KN, AN, TO], "leg", "bones end short of the next joint, mixed names")

# 3 flat deform bones, each under its own control (a common production layout), straight arm with a small bend
o, b = new("Flat Arm")
b("root", (0, 0, 0), (0, .2, 0), d=False)
prev = "root"
for n, h, t in (("upper", SH, EL), ("lower", EL, WR), ("hand", WR, TIP)):
    prev = b("c_" + n, h, t, prev, d=False); b("def_" + n, h, t, prev)
bpy.ops.object.mode_set(mode='POSE')
save(o, "flat_arm", [SH, EL, WR, TIP], "arm", "every deform bone hangs under its own control")

# 4 upper body: chest root and two mirrored arms; the artist wants the left one
o, b = new("Upper Body")
m = lambda v: V((-v.x, v.y, v.z))
b("chest", (0, 0, 1.1), (0, 0, 1.45))
for s, f in ((".R", m), (".L", lambda v: v)):
    b("upper_arm" + s, f(SH), f(EL), "chest"); b("forearm" + s, f(EL), f(WR), "upper_arm" + s, conn=True); b("hand" + s, f(WR), f(TIP), "forearm" + s, conn=True)
bpy.ops.object.mode_set(mode='POSE')
save(o, "two_arms", [SH, EL, WR, TIP], "arm", "chest with a mirrored pair of arms")

# 5, 6, 7 generated single legs
for name, f, rig in (("cloudrig_leg", "cloudrig__leg_single", "CLOUD RIG LEG Single"), ("arp_leg", "arp__leg_single", "ARP RIG LEG Single"), ("rigify_leg", "rigify__leg_single", "RIG LEG Single")):
    bpy.ops.wm.open_mainfile(filepath=SPLIT + f + ".blend")
    o = bpy.data.objects[rig]; 
    for x in bpy.context.view_layer.objects: x.select_set(False)
    bpy.context.view_layer.objects.active = o
    save(o, name, [V((0, 0, .925)), V((.002, -.012, .5)), V((0, .016, .085)), V((0, -.22, .022))], "leg", "generated by a production rig generator, joints from its metarig")
