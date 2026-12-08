import bpy, sys, json, re, collections
argv=sys.argv[sys.argv.index("--")+1:]
cfg=json.load(open(argv[0])); res_in=json.load(open(argv[1])); OUT=argv[2]
R=bpy.data.objects[cfg["armature"]]
out={"id":cfg["id"]}
def grp(n):
    for p in("DEF-","ORG-","MCH-","VIS_"):
        if n.startswith(p): return p.strip("-_")
    return "ctrl"
bones=collections.Counter(grp(b.name) for b in R.data.bones)
out["bones_by_group"]=dict(bones)
cons=collections.Counter(); 
for pb in R.pose.bones:
    for c in pb.constraints: cons[grp(pb.name)]+=1
out["constraints_by_owner_group"]=dict(cons)
drv=collections.Counter()
for fc in R.animation_data.drivers if R.animation_data else []:
    m=re.search(r'bones\["([^"]+)"\]',fc.data_path); drv["bone:"+grp(m.group(1)) if m else "object"]+=1
for fc in R.data.animation_data.drivers if R.data.animation_data else []:
    m=re.search(r'bones\["([^"]+)"\]',fc.data_path); drv["bonedata:"+grp(m.group(1)) if m else "armature"]+=1
out["drivers_by_target_group"]=dict(drv)
nm=[b.name for b in R.data.bones]
ctrl=[b for b in R.data.bones if grp(b.name)=="ctrl"]
out["control_bones"]=len(ctrl)
out["controls_in_collections"]=dict(collections.Counter(c.name for b in ctrl for c in b.collections))
out["tweak_bones"]=sum("tweak" in n for n in nm if grp(n)=="ctrl")
out["deform_twist_second_segments"]=sum(1 for n in nm if n.startswith("DEF-") and re.search(r"\.001$",n))
out["deform_names"]=[b.name for b in R.data.bones if b.use_deform]
out["bendy_deform"]=sum(1 for b in R.data.bones if b.use_deform and b.bbone_segments>1)
out["finger_deform"]=sum(1 for n in out["deform_names"] if re.search(r"f_|thumb",n))
out["toe_deform"]=sum(1 for n in out["deform_names"] if "toe" in n)
out["foot_roll_mch"]=sum(1 for n in nm if re.search(r"heel|roll|rock",n) and n.startswith("MCH"))
out["parent_switch_props"]=sorted({k for pb in R.pose.bones for k in pb.keys() if k in("IK_parent","pole_parent","torso_parent","IK_FK","pole_vector","IK_Stretch","FK_limb_follow","neck_follow","head_follow","tail_follow","rubber_tweak","finger_curve")})
out["ik_constraints"]=sum(1 for pb in R.pose.bones for c in pb.constraints if c.type=="IK")
out["bone_collections"]=[c.name for c in R.data.collections_all]
out["custom_shapes"]=len({pb.custom_shape.name for pb in R.pose.bones if pb.custom_shape})
# chain annotation
path=res_in["B_depth"]["levels_parents_free"]["longest_example"]["path"]
hops=[]
cur=path[0]
drv_by_owner=collections.defaultdict(list)
for ad in (R.animation_data,R.data.animation_data):
    if ad:
        for fc in ad.drivers:
            m=re.search(r'bones\["([^"]+)"\]',fc.data_path)
            if m:
                tg=[(v.name,t.id.name if t.id else None,t.bone_target or t.data_path) for v in fc.driver.variables for t in v.targets]
                drv_by_owner[m.group(1)].append((fc.data_path,fc.driver.type,fc.driver.expression if fc.driver.type=="SCRIPTED" else "",tg))
for step in path[1:]:
    m=re.match(r"-(\w+)-> (.+)$",step); kind,nxt=m.group(1),m.group(2)
    h={"from":cur,"kind":kind,"to":nxt}
    pb=R.pose.bones[cur]
    if kind=="constraint":
        h["constraints_targeting"]=[{"type":c.type,"name":c.name,"subtarget":getattr(c,"subtarget",None),"influence":round(c.influence,3),"mute":c.mute,
          "targets":[t.subtarget for t in getattr(c,"targets",[])] if c.type=="ARMATURE" else None} for c in pb.constraints if (getattr(c,"subtarget","")==nxt or getattr(c,"pole_subtarget","")==nxt or (c.type=="ARMATURE" and any(t.subtarget==nxt for t in c.targets)))]
        if not h["constraints_targeting"]:
            h["drivers_reading"]=[d for d in drv_by_owner.get(cur,[]) if any(nxt in str(t) for t in d[3])][:2]
        if not h["constraints_targeting"] and not h.get("drivers_reading"):
            h["note"]="link through driver on a constraint/property of "+cur+" reading "+nxt
    elif kind=="ik_chain":
        h["ik"]=[{"chain_count":c.chain_count,"target":c.subtarget,"pole":c.pole_subtarget,"use_stretch":c.use_stretch} for c in pb.constraints if c.type=="IK"]
    elif kind=="parent":
        h["parent_is"]=pb.bone.parent.name if pb.bone.parent else None
    hops.append(h); cur=nxt
out["chain"]=hops
json.dump(out,open(OUT,"w"),indent=1,default=str); print("CONTENT DONE")
