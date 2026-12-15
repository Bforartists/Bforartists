"""Q1: does the Puppet Pose prototype's automatic map accept a converted rig? Works on an in-memory copy of a plain biped file (read only, never saved).
Steps: (1) automap on the plain biped, (2) convert every chain (Quick Bendy Bone, one unit per bone, and one unit per chain), automap again on the deform bones as the
prototype reads them, (3) automap on a proxy skeleton made from the CONTROLS (bone from control head to the next control head), (4) compare.
Run: run_bfa.sh D:/.../wp_f_plainchain/blends/A.blend tests/q1_puppet.py"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
CODE = "" + os.environ.get("RIG_WORK", ".") + "/wp_d_puppet/v6_5p_window/code"
sys.path[:0] = [CODE, CODE + "/solver"]
import automap
qb = load_addon(); qb.register()
out = {}


def summarize(m):
    keys = sorted(k for k in m.keys() if not k.startswith("_"))
    G = m.get("_guesses", [])
    return dict(keys=keys, joints=len(m.get("joints", m.get("bones", []))) if isinstance(m.get("joints", m.get("bones", [])), (list, dict)) else None,
                guesses=[(g.get("item"), str(g.get("what"))[:140], g.get("certain")) for g in G])


def run_map(arm, label):
    mesh = [o.name for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith("BendyShape")]   # the tool passes the meshes bound to the rig, not the hidden control shape
    try:
        m = automap.auto_map(arm, mesh, "A")
        s = summarize(m)
        s["error"] = None
        s["map_json_size"] = len(json.dumps({k: v for k, v in m.items() if not k.startswith('_')}, default=str))
        s["raw_keys_sample"] = {k: (len(v) if hasattr(v, '__len__') else v) for k, v in m.items() if not k.startswith('_')}
    except Exception as e:
        import traceback
        s = dict(error=repr(e), trace=traceback.format_exc()[-600:])
    if s.get("error") is None:
        s["joint_names"] = sorted(str(j).replace(".bendy", "") for j in (m.get("joints") or []))
        s["limb_branches"] = [g for g in s.get("guesses", []) if g[0] == "branches"]
    out[label] = s
    print("==", label, json.dumps({k: v for k, v in s.items() if k != 'guesses'}, default=str)[:900])
    for g in s.get("guesses", [])[:14]:
        print("    ", g)
    return m if s.get("error") is None else None

arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
src = os.path.basename(bpy.data.filepath)
m0 = run_map(arm, "plain biped (as the prototype expects)")
snap0 = {b.name: (tuple(b.head_local), tuple(b.tail_local), b.parent.name if b.parent else None) for b in arm.data.bones}

# ---- convert every chain
bpy.context.view_layer.objects.active = arm
for label, cfg in (("converted, one unit per bone", dict(units='PER_BONE')), ("converted, one unit per chain", dict(units='ALL'))):
    bpy.ops.wm.open_mainfile(filepath=bpy.data.filepath) if False else None
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    # reload the original each time
    bpy.ops.wm.open_mainfile(filepath="" + os.environ.get("RIG_WORK", ".") + "/wp_f_plainchain/blends/A.blend")
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    r = convert(arm, **cfg)
    deform = [b.name for b in arm.data.bones if b.use_deform]
    ctrls = [b.name for b in arm.data.bones if not b.use_deform]
    out[label + " (rig facts)"] = dict(result=str(r), bones=len(arm.data.bones), deform=len(deform), controls=len(ctrls))
    print("--", label, out[label + " (rig facts)"])
    mm = run_map(arm, label + ": automap on the deform bones as it reads them")
    # deform-parent view the map sees: parent of a bendy bone among DEFORM bones
    dp = {}
    for b in arm.data.bones:
        if not b.use_deform: continue
        p = b.parent
        while p is not None and not p.use_deform: p = p.parent
        dp[b.name] = p.name if p else None
    roots = [n for n, p in dp.items() if p is None]
    out[label + ": deform-only hierarchy"] = dict(deform_roots=len(roots), max_children=max((sum(1 for q in dp.values() if q == n) for n in dp), default=0))
    print("   deform-only hierarchy: roots", len(roots), "of", len(dp))

    # ---- proxy: plain skeleton from the controls
    cs = [b for b in arm.data.bones if not b.use_deform]
    by = {c.name: c for c in cs}
    kids = {c.name: [k for k in cs if k.parent == c] for c in cs}
    bpy.context.view_layer.objects.active = arm
    parr = bpy.data.armatures.new("proxy"); pob = bpy.data.objects.new("proxy", parr); bpy.context.scene.collection.objects.link(pob)
    bpy.context.view_layer.objects.active = pob
    bpy.ops.object.mode_set(mode='EDIT')
    made = {}
    # one proxy bone per bendy unit: from its head control head to its tail control head; parent: the proxy bone of the unit that ends at its head, else of the nearest proxy ancestor
    units = [b for b in arm.data.bones if b.use_deform and b.bbone_custom_handle_start and b.bbone_custom_handle_end]
    for u in units:
        eb = parr.edit_bones.new(u.name)
        eb.head = u.bbone_custom_handle_start.head_local; eb.tail = u.bbone_custom_handle_end.head_local
    tail_unit = {u.bbone_custom_handle_end.name: u.name for u in units}      # control -> the unit that ends on it
    head_unit = {}
    for u in units:
        head_unit.setdefault(u.bbone_custom_handle_start.name, []).append(u.name)
    ubyname = {u.name: u for u in units}

    def parent_of_ctrl(cname, me):
        """the unit a thing hanging on control `cname` belongs to: the unit that ends there, else (a sibling starts there) that sibling's parent, else walk up the control parents"""
        c = arm.data.bones.get(cname)
        guard = 0
        while c is not None and guard < 200:
            guard += 1
            if c.name in tail_unit and tail_unit[c.name] != me:
                return tail_unit[c.name]
            if c.name in head_unit and any(w != me for w in head_unit[c.name]) and c.name not in tail_unit:
                return [w for w in head_unit[c.name] if w != me][0]     # a sibling starts on the same control: both are carried by it, hang on that unit
            if c.parent is None:
                return None
            if c.parent.use_deform:      # hangs on a unit bone directly (a chain attached mid-unit)
                return c.parent.name if c.parent.name in ubyname else None
            c = c.parent
        return None
    for u in units:
        par = parent_of_ctrl(u.bbone_custom_handle_start.name, u.name)
        if par and par != u.name:
            parr.edit_bones[u.name].parent = parr.edit_bones[par]
    bpy.ops.object.mode_set(mode='OBJECT')
    # the mesh groups for the proxy are the unit names: copy mesh binding is not needed by auto_map except for size/ground: parent mesh to proxy
    for o in bpy.data.objects:
        if o.type == 'MESH':
            for mod in o.modifiers:
                if mod.type == 'ARMATURE': mod.object = pob
    out[label + " (proxy facts)"] = dict(proxy_bones=len(parr.bones), proxy_roots=len([b for b in parr.bones if b.parent is None]))
    run_map(pob, label + ": automap on a proxy made from the controls (units only: ordinary bones such as the root are not in it)")
base = set(out["plain biped (as the prototype expects)"]["joint_names"])
for k, v in list(out.items()):
    if isinstance(v, dict) and "joint_names" in v:
        v["same_joint_names_as_plain"] = (set(v["joint_names"]) == base)
        v["joints_only_here"] = sorted(set(v["joint_names"]) - base)[:8]; v["joints_missing_here"] = sorted(base - set(v["joint_names"]))[:8]
        print("##", k[:80], "same joints as plain:", v["same_joint_names_as_plain"], len(v["joint_names"]), "vs", len(base), v["joints_missing_here"][:4])
save_json("q1_puppet.json", out)
