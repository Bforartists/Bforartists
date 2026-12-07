# This script has all the features that are exclusive to Rain's rig.
# It is meant to be used in conjunction with cloudrig.py.

import bpy

# Render Settings required for Rain
bpy.context.scene.eevee.use_ssr = True
bpy.context.scene.eevee.use_ssr_refraction = True

def get_children_recursive(obj, ret=[]):
	# Return all the children and children of children of obj in a flat list.
	for c in obj.children:
		if(c not in ret):
			ret.append(c)
		ret = get_children_recursive(c, ret)
	
	return ret

def get_rigs():
	""" Find all Rain rigs in the current view layer. """
	ret = []
	armatures = [o for o in bpy.context.view_layer.objects if o.type=='ARMATURE']
	for o in armatures:
		if("cloudrig") in o.data and o.data['cloudrig']=='rain':
			ret.append(o)
	return ret

def get_char_bone(rig):
	for b in rig.pose.bones:
		if b.name.startswith("Properties_Character"):
			return b

def pre_depsgraph_update(scene, depsgraph=None):
	""" Runs before every depsgraph update. Is used to handle user input by detecting changes in the rig properties. """
	for rig in get_rigs():
		cloud_props = rig.cloud_rig
		char_bone = get_char_bone(rig)
		outfit_bone = rig.pose.bones.get("Properties_Outfit_"+cloud_props.outfit)
		
		if 'update' not in rig:
			rig['update'] = 0
		if 'prev_props' not in rig:
			rig['prev_props'] = ""
		
		# Saving those properties into a list of dictionaries. 
		current_props = [{}, {}, {}]
		
		saved_types = [int, float]	# Types of properties that we save for user input checks.
		def save_props(prop_owner, list_id):
			for p in prop_owner.keys():
				if(p=='_RNA_UI' or p=='prev_props'): continue	# TODO this check would be redundant if we didn't save strings, and the 2nd part is already redundant due to next line.
				if(type(prop_owner[p]) not in saved_types): continue
				if(p=="prop_hierarchy"): continue
				current_props[list_id][p] = prop_owner[p]
		
		if char_bone:
			save_props(char_bone, 0)
		if outfit_bone:
			save_props(outfit_bone, 1)
		save_props(rig, 2)
		
		# Retrieving the list of dictionaries from prev_props.
		prev_props = []
		if rig['prev_props'] != "":
			prev_props = [
				rig['prev_props'][0].to_dict(),
				rig['prev_props'][1].to_dict(),
				rig['prev_props'][2].to_dict(),
			]
		
		# Compare the current and previous properties.
		# If they do not match, that means there was user input, and it's time to update stuff.
		if current_props != prev_props:
			rig['prev_props'] = [current_props[0], current_props[1], current_props[2]]
			# However, updating meshes before depsgraph update will cause an infinite loop, so we use a flag to let post_depsgraph_update know that it should update meshes.
			rig['update'] = 1

def post_depsgraph_update(scene, depsgraph=None):
	"""Runs after every depsgraph update. If any user input to the rig properties was detected by pre_depsgraph_update(), this will call update_meshes(). """
	for rig in get_rigs():
		if rig['update'] == 1:
			char_bone = get_char_bone(rig)

			update_modifiers(rig, char_bone)
			rig['update'] = 0

def update_modifiers(rig, char_bone):
	if rig.proxy:
		rig = rig.proxy
	for o in rig.children:
		for m in o.modifiers:
			if m.name in char_bone:
				m.show_viewport = char_bone[m.name]

def register():
	bpy.app.handlers.depsgraph_update_pre.append(pre_depsgraph_update)
	bpy.app.handlers.depsgraph_update_post.append(post_depsgraph_update)

def unregister():
	bpy.app.handlers.depsgraph_update_post.remove(post_depsgraph_update)
	bpy.app.handlers.depsgraph_update_pre.remove(pre_depsgraph_update)

register()