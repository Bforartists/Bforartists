import bpy
import blf

# Author: Reiner "Tiles" Prokein
# Homepage: https://www.bforartists.co
# Name: Important Hotkeys BFA

# This is the Bforartists version of the Important Hotkeys addon.
# This addon displays some important hotkeys in the upper left corner.
# Some of them are  mode dependant. So when you are for example in edit mode,
# then you get some edit mode hotkeys.

# This script is under Apache license

# ¸¸♫·¯·♪¸¸♩·¯·♬¸¸¸¸♫·¯·♪¸¸♩·¯·♬¸¸¸¸♫·¯·♪¸¸♩·¯·♬¸¸¸¸♫·¯·♪¸¸♩·¯·♬¸¸¸¸♫·¯·♪¸¸♩·¯·♬¸¸¸¸♫·¯·♪¸¸♩·¯·♬¸¸

bl_info = {
    "name": "Important Hotkeys Overlays",
    "author": "Reiner 'Tiles' Prokein",
    "version": (1, 4, 0),
    "blender": (3, 60, 0),
    "location": "3D View > Properties Sidebar > Important Hotkeys",
    "description": "This addon displays some important hotkeys in the upper left corner of the 3D View",
    "warning": "",
    "doc_url": "https://github.com/Bforartists/Manual",
    "tracker_url": "https://github.com/Bforartists/Bforartists",
    "support": "OFFICIAL",
    "category": "Bforartists",
}

# ---------------------- Some variables, needed to position the text

pos_x = 160 # Initial X position.
pos_y = 120 # Initial Y position. This value gets substracted from the screen height.
subpos_y = 0 # Needed to calculate the position of the array strings below the title.

NOT_FOUND_STRING = "Not Found"

# With this function we retreive the hotkey.
def handle_keys(km, keystring):

    if keystring == NOT_FOUND_STRING: # Let's make the string empty when text is "Not Found". We want to fill it with our hotkey now.
        keystring = ""
    else:     # if keystring has already a content.
        keystring += ("  |  ") # There might be more than one hotkey. So we separate them by a |
    if km.shift:
        keystring += "Shift " # has shift key?
    if km.ctrl:
        keystring += "Ctrl " # has control key?
    if km.alt:
        keystring += "Alt " # has alt key?
    if km.key_modifier != "NONE":
        keystring += km.key_modifier  + " " #key modifier when available. And a gap
    keystring += km.type # And finally the main key.

    return keystring # calculation done, send the result back

# the mode text. drawn when an object is selected. It appends to the first part. See below, def draw_maintext
def draw_modetext(self, context, obj):

    # ------------ Get the hotkeys -------------------------------------------------
    wm = context.window_manager # Blender window manager

    # -------------------------------------- 3D View Section
    keymaps_3DV = wm.keyconfigs.active.keymaps['3D View'] # Hotkeys in the '3D View' Section, 'Blender' for actual hotkeys

    if not self._flag: # self._flag is false
        # print(tuple(keymaps_3DV.keymap_items.keys()))      # debug. prints the tuple content for the 3D View keymaps.
        for item, km in keymaps_3DV.keymap_items.items(): # all the items in the tuple

            # ------------- Move object
            if item == 'transform.translate' and km.type != "EVT_TWEAK_S":
                self.move_obj_string = handle_keys(km, self.move_obj_string) # retreive the result and set the string

            # ------------- Rotate object
            elif item == 'transform.rotate':
                self.rotate_obj_string = handle_keys(km, self.rotate_obj_string)

            # ------------- Scale object
            elif item == 'transform.resize':
                self.scale_obj_string = handle_keys(km, self.scale_obj_string)

     # -------------------------------------- Object Mode Section
    keymaps_OBJECTMODE = wm.keyconfigs.active.keymaps['Object Mode']

    if not self._flag: # self._flag is false
        # print(tuple(keymaps_OBJECTMODE.keymap_items.keys()))      # debug. prints the tuple content for the 3D View keymaps.
        for item, km in keymaps_OBJECTMODE.keymap_items.items(): # all the items in the tuple

            # ------------- Make parent
            if item == 'object.parent_set':
                self.make_parent = handle_keys(km, self.make_parent) # retreive the result and set the string

            # ------------- Clear parent
            elif item == 'object.parent_clear':
                self.clear_parent = handle_keys(km, self.clear_parent)

            # ------------- Join meshes
            elif item == 'object.join':
                self.join_mesh = handle_keys(km, self.join_mesh)


    # ----------------------------------------- Mesh Section -------------------------------------
    keymaps_MESH = wm.keyconfigs.active.keymaps['Mesh']


    if not self._flag:
        #print(tuple(keymaps_MESH.keymap_items.keys()))      # debug. prints the tuple content for the 3D View keymaps.
        for item, km in keymaps_MESH.keymap_items.items(): # all the items in the tuple


            if item == 'mesh.select_mode':
                # ------------- Point Edit
                if km.properties.type == 'VERT':
                    self.mesh_select_verts = handle_keys(km, self.mesh_select_verts)

                # ------------- Edge Edit
                elif item == 'mesh.select_mode' and km.properties.type == 'EDGE':
                    self.mesh_select_edges = handle_keys(km, self.mesh_select_edges)

                # ------------- Face Edit
                elif item == 'mesh.select_mode' and km.properties.type == 'FACE':
                    self.mesh_select_faces = handle_keys(km, self.mesh_select_faces)

            # ------------- Pick shortest path
            elif item == 'mesh.shortest_path_pick':
                self.mesh_shortest_path = handle_keys(km, self.mesh_shortest_path)

            # ------------- extrude
            elif item == 'view3d.edit_mesh_extrude_move_normal':
                self.mesh_extrude = handle_keys(km, self.mesh_extrude)

            # ------------- Separate
            elif item == 'mesh.separate':
                self.mesh_separate = handle_keys(km, self.mesh_separate)

            elif item == 'mesh.mark_seam':
                # ------------- Mark Seam
                if km.properties.clear == False:
                    self.mesh_mark_seam = handle_keys(km, self.mesh_mark_seam)
                ## ------------- Clear Seam  - not longer valid, made new class for tooltip in bfa. See below
                #elif km.properties.clear == True:
                #    self.mesh_clear_seam = handle_keys(km, self.mesh_clear_seam)

            elif item == 'mesh.clear_seam':
                self.clear_seam = handle_keys(km, self.clear_seam)

            elif item == 'mesh.loop_select':
                # ------------- Loop select
                if km.properties.toggle == False:
                    self.mesh_loop_select = handle_keys(km, self.mesh_loop_select)
                # ------------- Loop select add
                elif km.properties.toggle == True:
                    self.mesh_loop_select_add = handle_keys(km, self.mesh_loop_select_add)

            elif item == 'mesh.edgering_select':
                # ------------- Edgering select
                if km.properties.toggle == False:
                    self.mesh_edgering_select = handle_keys(km, self.mesh_edgering_select)
                # ------------- Edgering select add
                elif km.properties.toggle == True:
                    self.mesh_edgering_select_add = handle_keys(km, self.mesh_edgering_select_add)

    # ----------------------------------------- Pose Section -------------------------------------
    keymaps_MESH = wm.keyconfigs.active.keymaps['Pose']

    if not self._flag:
        #print(tuple(keymaps_MESH.keymap_items.keys()))      # debug. prints the tuple content for the 3D View keymaps.
        for item, km in keymaps_MESH.keymap_items.items(): # all the items in the tuple

            # ------------- Make Parent
            if item == 'object.parent_set':
                self.pose_parent_set = handle_keys(km, self.pose_parent_set)

    # ----------------------------------------- Sculpt Section -------------------------------------
    keymaps_SCULPT = wm.keyconfigs.active.keymaps['Sculpt']

    if not self._flag:
        #print(tuple(keymaps_SCULPT.keymap_items.keys()))      # debug. prints the tuple content for the 3D View keymaps.
        for item, km in keymaps_SCULPT.keymap_items.items(): # all the items in the tuple

            if item == 'wm.radial_control':
                # ------------- Brush Size
                if km.properties.data_path_primary == "tool_settings.sculpt.brush.size" and km.properties.data_path_secondary == "tool_settings.unified_paint_settings.size" and km.properties.use_secondary == "tool_settings.unified_paint_settings.use_unified_size" and km.properties.rotation_path == "tool_settings.sculpt.brush.tip_settings.angle" and km.properties.color_path == "tool_settings.sculpt.brush.cursor_color_add" and km.properties.image_id == "tool_settings.sculpt.brush":  # BFA - Blender deprecated texture_slot.angle, the keymap uses tip_settings.angle now (texture and mask angle differ by secondary_tex)
                    self.sculpt_brush_size = handle_keys(km, self.sculpt_brush_size)

                # ------------- Brush Strength
                elif km.properties.data_path_primary == "tool_settings.sculpt.brush.strength" and km.properties.data_path_secondary == "tool_settings.unified_paint_settings.strength" and km.properties.use_secondary == "tool_settings.unified_paint_settings.use_unified_strength" and km.properties.rotation_path == "tool_settings.sculpt.brush.tip_settings.angle" and km.properties.color_path == "tool_settings.sculpt.brush.cursor_color_add" and km.properties.image_id == "tool_settings.sculpt.brush":  # BFA - Blender deprecated texture_slot.angle, the keymap uses tip_settings.angle now (texture and mask angle differ by secondary_tex)
                    self.sculpt_brush_strength = handle_keys(km, self.sculpt_brush_strength)

                # ------------- Brush Angle
                elif km.properties.data_path_primary == "tool_settings.sculpt.brush.tip_settings.angle" and km.properties.rotation_path == "tool_settings.sculpt.brush.tip_settings.angle" and km.properties.color_path == "tool_settings.sculpt.brush.cursor_color_add" and km.properties.image_id == "tool_settings.sculpt.brush":  # BFA - Blender deprecated texture_slot.angle, the keymap uses tip_settings.angle now (texture and mask angle differ by secondary_tex)
                    self.sculpt_brush_angle = handle_keys(km, self.sculpt_brush_angle)

            elif item == 'brush.stencil_control':
                 # ------------- Stencil Brush control Translation
                if km.properties.mode == 'TRANSLATION' and km.properties.texmode == 'PRIMARY':
                    self.stencil_control_translate = handle_keys(km, self.stencil_control_translate)

                # ------------- Stencil Brush control Translation Secondary
                elif item == 'brush.stencil_control' and km.properties.mode == 'TRANSLATION' and km.properties.texmode == 'SECONDARY':
                    self.stencil_control_translate_sec = handle_keys(km, self.stencil_control_translate_sec)

                # BFA - Scale, Rotate and their secondary variants (#5931): primary keys have no texmode set
                # ------------- Stencil Brush control Scale
                elif item == 'brush.stencil_control' and km.properties.mode == 'SCALE' and km.properties.texmode == 'PRIMARY':
                    self.stencil_control_scale = handle_keys(km, self.stencil_control_scale)

                # ------------- Stencil Brush control Rotate
                elif item == 'brush.stencil_control' and km.properties.mode == 'ROTATION' and km.properties.texmode == 'PRIMARY':
                    self.stencil_control_rotate = handle_keys(km, self.stencil_control_rotate)

                # ------------- Stencil Brush control Scale Secondary
                elif item == 'brush.stencil_control' and km.properties.mode == 'SCALE' and km.properties.texmode == 'SECONDARY':
                    self.stencil_control_scale_sec = handle_keys(km, self.stencil_control_scale_sec)

                # ------------- Stencil Brush control Rotate Secondary
                elif item == 'brush.stencil_control' and km.properties.mode == 'ROTATION' and km.properties.texmode == 'SECONDARY':
                    self.stencil_control_rotate_sec = handle_keys(km, self.stencil_control_rotate_sec)

    # ----------------------------------------- Vertex Paint Section -------------------------------------
    keymaps_VERTEXPAINT = wm.keyconfigs.active.keymaps['Vertex Paint']

    if not self._flag:
        #print(tuple(keymaps_VERTEXPAINT.keymap_items.keys()))      # debug. prints the tuple content for the 3D View keymaps.
        for item, km in keymaps_VERTEXPAINT.keymap_items.items(): # all the items in the tuple


            if item == 'wm.radial_control':
                # ------------- Brush Size
                if km.properties.data_path_primary == "tool_settings.vertex_paint.brush.size" and km.properties.data_path_secondary == "tool_settings.unified_paint_settings.size" and km.properties.use_secondary == "tool_settings.unified_paint_settings.use_unified_size" and km.properties.rotation_path == "tool_settings.vertex_paint.brush.tip_settings.angle" and km.properties.color_path == "tool_settings.vertex_paint.brush.cursor_color_add" and km.properties.fill_color_path == "tool_settings.vertex_paint.brush.color" and km.properties.image_id == "tool_settings.vertex_paint.brush":  # BFA - Blender deprecated texture_slot.angle, the keymap uses tip_settings.angle now (texture and mask angle differ by secondary_tex)
                    self.vertexpaint_brush_size = handle_keys(km, self.vertexpaint_brush_size)

                # ------------- Brush Strength
                elif km.properties.data_path_primary == "tool_settings.vertex_paint.brush.strength" and km.properties.data_path_secondary == "tool_settings.unified_paint_settings.strength" and km.properties.use_secondary == "tool_settings.unified_paint_settings.use_unified_strength" and km.properties.rotation_path == "tool_settings.vertex_paint.brush.tip_settings.angle" and km.properties.color_path == "tool_settings.vertex_paint.brush.cursor_color_add" and km.properties.fill_color_path == "tool_settings.vertex_paint.brush.color" and km.properties.image_id == "tool_settings.vertex_paint.brush":  # BFA - Blender deprecated texture_slot.angle, the keymap uses tip_settings.angle now (texture and mask angle differ by secondary_tex)
                    self.vertexpaint_brush_strength = handle_keys(km, self.vertexpaint_brush_strength)

                # ------------- Brush Angle
                elif km.properties.data_path_primary == "tool_settings.vertex_paint.brush.tip_settings.angle" and km.properties.data_path_secondary == "" and km.properties.use_secondary == "" and km.properties.rotation_path == "tool_settings.vertex_paint.brush.tip_settings.angle" and km.properties.color_path == "tool_settings.vertex_paint.brush.cursor_color_add" and km.properties.fill_color_path == "tool_settings.vertex_paint.brush.color" and km.properties.image_id == "tool_settings.vertex_paint.brush":  # BFA - Blender deprecated texture_slot.angle, the keymap uses tip_settings.angle now (texture and mask angle differ by secondary_tex)
                    self.vertexpaint_brush_angle = handle_keys(km, self.vertexpaint_brush_angle)


            elif item == 'brush.stencil_control':
                # ------------- Stencil Brush control Translation
                if km.properties.mode == 'TRANSLATION' and km.properties.texmode == 'PRIMARY':
                    self.vertexpaint_stencil_control_translate = handle_keys(km, self.vertexpaint_stencil_control_translate)

            # ------------- Stencil Brush control Scale
                elif km.properties.mode == 'SCALE' and km.properties.texmode == 'PRIMARY':
                    self.vertexpaint_stencil_control_scale = handle_keys(km, self.vertexpaint_stencil_control_scale)

            # ------------- Stencil Brush control Rotation
                elif km.properties.mode == 'ROTATION' and km.properties.texmode == 'PRIMARY':
                    self.vertexpaint_stencil_control_rotate = handle_keys(km, self.vertexpaint_stencil_control_rotate)

                # ------------- Stencil Brush control Translation Secondary
                elif km.properties.mode == 'TRANSLATION' and km.properties.texmode == 'SECONDARY':
                    self.vertexpaint_stencil_control_translate_sec = handle_keys(km, self.vertexpaint_stencil_control_translate_sec)

            # ------------- Stencil Brush control Scale Secondary
                elif km.properties.mode == 'SCALE' and km.properties.texmode == 'SECONDARY':
                    self.vertexpaint_stencil_control_scale_sec = handle_keys(km, self.vertexpaint_stencil_control_scale_sec)

            # ------------- Stencil Brush control Rotation Secondary
                elif km.properties.mode == 'ROTATION' and km.properties.texmode == 'SECONDARY':
                    self.vertexpaint_stencil_control_rotate_sec = handle_keys(km, self.vertexpaint_stencil_control_rotate_sec)

     # ----------------------------------------- Weight Paint Section -------------------------------------
    keymaps_WEIGHTPAINT = wm.keyconfigs.active.keymaps['Weight Paint']

    if not self._flag:
        #print(tuple(keymaps_WEIGHTPAINT.keymap_items.keys()))      # debug. prints the tuple content for the 3D View keymaps.
        for item, km in keymaps_WEIGHTPAINT.keymap_items.items(): # all the items in the tuple

            # ------------- Select bone
            if item == 'view3d.select':
                self.weightpaint_bone_select = handle_keys(km, self.weightpaint_bone_select)
            # ------------- Select bone
            if item == 'paint.weight_gradient':
                self.weightpaint_draw_gradient = handle_keys(km, self.weightpaint_draw_gradient)

            elif item == 'wm.radial_control':
                # ------------- Brush Size
                if km.properties.data_path_primary == "tool_settings.weight_paint.brush.size" and km.properties.data_path_secondary == "tool_settings.unified_paint_settings.size" and km.properties.use_secondary == "tool_settings.unified_paint_settings.use_unified_size" and km.properties.rotation_path == "tool_settings.weight_paint.brush.tip_settings.angle" and km.properties.color_path == "tool_settings.weight_paint.brush.cursor_color_add" and km.properties.image_id == "tool_settings.weight_paint.brush":  # BFA - Blender deprecated texture_slot.angle, the keymap uses tip_settings.angle now (texture and mask angle differ by secondary_tex)
                    self.weightpaint_brush_size = handle_keys(km, self.weightpaint_brush_size)

                # ------------- Brush Strength
                elif km.properties.data_path_primary == "tool_settings.weight_paint.brush.strength" and km.properties.data_path_secondary == "tool_settings.unified_paint_settings.strength" and km.properties.use_secondary == "tool_settings.unified_paint_settings.use_unified_strength" and km.properties.rotation_path == "tool_settings.weight_paint.brush.tip_settings.angle" and km.properties.color_path == "tool_settings.weight_paint.brush.cursor_color_add" and km.properties.image_id == "tool_settings.weight_paint.brush":  # BFA - Blender deprecated texture_slot.angle, the keymap uses tip_settings.angle now (texture and mask angle differ by secondary_tex)
                    self.weightpaint_brush_strength = handle_keys(km, self.weightpaint_brush_strength)

                # ------------- Brush wWeight
                elif km.properties.data_path_primary == "tool_settings.weight_paint.brush.weight" and km.properties.data_path_secondary == "tool_settings.unified_paint_settings.weight" and km.properties.use_secondary == "tool_settings.unified_paint_settings.use_unified_weight" and km.properties.rotation_path == "tool_settings.weight_paint.brush.tip_settings.angle" and km.properties.color_path == "tool_settings.weight_paint.brush.cursor_color_add" and km.properties.image_id == "tool_settings.weight_paint.brush":  # BFA - Blender deprecated texture_slot.angle, the keymap uses tip_settings.angle now (texture and mask angle differ by secondary_tex)
                    self.weightpaint_brush_weight = handle_keys(km, self.weightpaint_brush_weight)


      # ----------------------------------------- Paint Curve Section -------------------------------------
    keymaps_PAINTCURVE = wm.keyconfigs.active.keymaps['Paint Curve']

    if not self._flag:
        #print(tuple(keymaps_PAINTCURVE.keymap_items.keys()))      # debug. prints the tuple content for the 3D View keymaps.
        for item, km in keymaps_PAINTCURVE.keymap_items.items(): # all the items in the tuple

            # ------------- Select bone
            if item == 'paintcurve.add_point_slide':
                self.texturepaint_strokemethod_curve = handle_keys(km, self.texturepaint_strokemethod_curve)

 # ----------------------------------------- Texture Paint Section -------------------------------------
    keymaps_TEXTUREPAINT = wm.keyconfigs.active.keymaps['Image Paint']

    if not self._flag:
        #print(tuple(keymaps_TEXTUREPAINT.keymap_items.keys()))      # debug. prints the tuple content
        for item, km in keymaps_TEXTUREPAINT.keymap_items.items(): # all the items in the tuple


            if item == 'wm.radial_control':
                # ------------- Brush Size
                if km.properties.data_path_primary == "tool_settings.image_paint.brush.size" and km.properties.data_path_secondary == "tool_settings.unified_paint_settings.size" and km.properties.use_secondary == "tool_settings.unified_paint_settings.use_unified_size" and km.properties.rotation_path == "tool_settings.image_paint.brush.tip_settings.angle" and km.properties.color_path == "tool_settings.image_paint.brush.cursor_color_add" and km.properties.fill_color_path == "tool_settings.image_paint.brush.color" and km.properties.zoom_path == "space_data.zoom" and km.properties.image_id == "tool_settings.image_paint.brush" and km.properties.secondary_tex == True:  # BFA - Blender deprecated texture_slot.angle, the keymap uses tip_settings.angle now (texture and mask angle differ by secondary_tex)
                    self.texturepaint_brush_size = handle_keys(km, self.texturepaint_brush_size)

                # ------------- Brush Strength
                elif km.properties.data_path_primary == "tool_settings.image_paint.brush.strength" and km.properties.data_path_secondary == "tool_settings.unified_paint_settings.strength" and km.properties.use_secondary == "tool_settings.unified_paint_settings.use_unified_strength" and km.properties.rotation_path == "tool_settings.image_paint.brush.tip_settings.angle" and km.properties.color_path == "tool_settings.image_paint.brush.cursor_color_add" and km.properties.fill_color_path == "tool_settings.image_paint.brush.color" and km.properties.image_id == "tool_settings.image_paint.brush" and km.properties.secondary_tex == True:  # BFA - Blender deprecated texture_slot.angle, the keymap uses tip_settings.angle now (texture and mask angle differ by secondary_tex)
                    self.texturepaint_brush_strength = handle_keys(km, self.texturepaint_brush_strength)

                # ------------- Brush angle
                elif km.properties.data_path_primary == "tool_settings.image_paint.brush.tip_settings.angle" and km.properties.rotation_path == "tool_settings.image_paint.brush.tip_settings.angle" and km.properties.color_path == "tool_settings.image_paint.brush.cursor_color_add" and km.properties.fill_color_path == "tool_settings.image_paint.brush.color" and km.properties.image_id == "tool_settings.image_paint.brush" and km.properties.secondary_tex == False:  # BFA - Blender deprecated texture_slot.angle, the keymap uses tip_settings.angle now (texture and mask angle differ by secondary_tex)
                    self.texturepaint_brush_angle = handle_keys(km, self.texturepaint_brush_angle)

                # ------------- Mask angle
                elif km.properties.data_path_primary == "tool_settings.image_paint.brush.tip_settings.angle" and km.properties.rotation_path == "tool_settings.image_paint.brush.tip_settings.angle" and km.properties.color_path == "tool_settings.image_paint.brush.cursor_color_add" and km.properties.fill_color_path == "tool_settings.image_paint.brush.color" and km.properties.image_id == "tool_settings.image_paint.brush" and km.properties.secondary_tex == True:  # BFA - Blender deprecated texture_slot.angle, the keymap uses tip_settings.angle now (texture and mask angle differ by secondary_tex)
                    self.texturepaint_mask_angle = handle_keys(km, self.texturepaint_mask_angle)


            elif item == 'brush.stencil_control':
                # ------------- Stencil Brush control Translation
                if km.properties.mode == 'TRANSLATION' and km.properties.texmode == 'PRIMARY':
                    self.texturepaint_stencil_control_translate = handle_keys(km, self.texturepaint_stencil_control_translate)

                # ------------- Stencil Brush control Scale
                elif km.properties.mode == 'SCALE' and km.properties.texmode == 'PRIMARY':
                    self.texturepaint_stencil_control_scale = handle_keys(km, self.texturepaint_stencil_control_scale)

                # ------------- Stencil Brush control Rotation
                elif km.properties.mode == 'ROTATION' and km.properties.texmode == 'PRIMARY':
                    self.texturepaint_stencil_control_rotate = handle_keys(km, self.texturepaint_stencil_control_rotate)

                # ------------- Stencil Brush control Translation Secondary
                elif km.properties.mode == 'TRANSLATION' and km.properties.texmode == 'SECONDARY':
                    self.texturepaint_stencil_control_translate_sec = handle_keys(km, self.texturepaint_stencil_control_translate_sec)

                # ------------- Stencil Brush control Scale Secondary
                elif km.properties.mode == 'SCALE' and km.properties.texmode == 'SECONDARY':
                    self.texturepaint_stencil_control_scale_sec = handle_keys(km, self.texturepaint_stencil_control_scale_sec)

                # ------------- Stencil Brush control Rotation Secondary
                elif km.properties.mode == 'ROTATION' and km.properties.texmode == 'SECONDARY':
                    self.texturepaint_stencil_control_rotate_sec = handle_keys(km, self.texturepaint_stencil_control_rotate_sec)

 # ----------------------------------------- Particle Section -------------------------------------
    keymaps_PARTICLE = wm.keyconfigs.active.keymaps['Particle']

    if not self._flag:
        #print(tuple(keymaps_PARTICLE.keymap_items.keys()))      # debug. prints the tuple content
        for item, km in keymaps_PARTICLE.keymap_items.items(): # all the items in the tuple


            if item == 'wm.radial_control':
                # ------------- Brush Size
                if km.properties.data_path_primary == "tool_settings.particle_edit.brush.size":
                    self.particle_brush_size = handle_keys(km, self.particle_brush_size)

                # ------------- Brush Strength
                elif item == 'wm.radial_control' and km.properties.data_path_primary == "tool_settings.particle_edit.brush.strength":
                    self.particle_brush_strength = handle_keys(km, self.particle_brush_strength)

 # ----------------------------------------- Curve Section -------------------------------------
    keymaps_CURVE = wm.keyconfigs.active.keymaps['Curve']

    if not self._flag:
        #print(tuple(keymaps_CURVE.keymap_items.keys()))      # debug. prints the tuple content
        for item, km in keymaps_CURVE.keymap_items.items(): # all the items in the tuple

            # ------------- Extrude
            if item == 'curve.extrude_move':
                self.curve_extrude = handle_keys(km, self.curve_extrude)

            # ------------- add vertex
            elif item == 'curve.vertex_add':
                self.curve_vertex_add = handle_keys(km, self.curve_vertex_add)

 # ----------------------------------------- Armature Section -------------------------------------
    keymaps_ARMATURE = wm.keyconfigs.active.keymaps['Armature']

    if not self._flag:
        #print(tuple(keymaps_ARMATURE.keymap_items.keys()))      # debug. prints the tuple content
        for item, km in keymaps_ARMATURE.keymap_items.items(): # all the items in the tuple

            # ------------- Extrude
            if item == 'armature.extrude_move':
                self.armature_extrude = handle_keys(km, self.armature_extrude)

            # ------------- Extrude forked
            elif item == 'armature.extrude_forked':
                self.armature_extrude_forked = handle_keys(km, self.armature_extrude_forked)

             # ------------- Make parent
            elif item == 'armature.parent_set':
                self.armature_parent_set = handle_keys(km, self.armature_parent_set)

            # ------------- Clear parent
            elif item == 'armature.parent_clear':
                handle_keys(km, self.armature_parent_clear)
                self.armature_parent_clear = handle_keys(km, self.armature_parent_clear)

            # ------------- Separate bones
            elif item == 'armature.separate':
                self.armature_separate = handle_keys(km, self.armature_separate)

            elif item == 'sketch.draw_stroke':
                # ------------- Skeleton sketching draw stroke
                if km.properties.snap == False:
                    self.armature_sketching_draw = handle_keys(km, self.armature_sketching_draw)

                # ------------- Skeleton sketching draw stroke snap
                elif km.properties.snap == True:
                    self.armature_sketching_draw_snap = handle_keys(km, self.armature_sketching_draw_snap)

            elif item == 'sketch.draw_preview':
                # ------------- Skeleton sketching draw preview sketching
                if km.properties.snap == False:
                    self.armature_sketching_preview = handle_keys(km, self.armature_sketching_preview)

                # ------------- Skeleton sketching draw preview sketching snap
                elif km.properties.snap == True:
                    self.armature_sketching_preview_snap = handle_keys(km, self.armature_sketching_preview_snap)

            # ------------- Skeleton sketching finish stroke
            elif item == 'sketch.finish_stroke':
                self.armature_sketching_finish_stroke = handle_keys(km, self.armature_sketching_finish_stroke)


     # ----------------------------------------- Weight Paint Section Grease Pencil -------------------------------------
    # BFA - the legacy 'Grease Pencil Stroke Weight Mode' keymap no longer exists, it is 'Grease Pencil Weight Paint' now.
    # Use .get() so a missing keymap can't raise a KeyError in every mode.
    keymaps_WEIGHT_GPENCIL_LEGACY = wm.keyconfigs.active.keymaps.get('Grease Pencil Weight Paint') # Hotkeys in the 'Grease Pencil Weight Paint' Section,
    # keymaps_WEIGHT_GPENCIL_LEGACY is a variable name that we freely choose. I have chosen the blender internal variable name for Grease Pencil Stroke Weight Mode here.
    # The keymap categories in the blender keymap manager doesn't count. Important is just the name.
    # Have a look into the bfa or blender keymap to get the name of the keymap chapter that you want to retreive.
    # In this case it is the 'Grease Pencil Stroke Weight Mode' chapter

    # BFA - empty items if the keymap is missing, so self._flag below is still set
    keymap_items_WEIGHT_GPENCIL = keymaps_WEIGHT_GPENCIL_LEGACY.keymap_items if keymaps_WEIGHT_GPENCIL_LEGACY is not None else {}

    if not self._flag:
        print(tuple(keymap_items_WEIGHT_GPENCIL.keys()))     # debug. prints the tuple content for the grease pencil keymaps.
        for item, km in keymap_items_WEIGHT_GPENCIL.items(): # all the items in the tuple. Check them to know what key items are available.

            # ------------- Select bone
            if item == 'view3d.select': #key item view3d.select, this is what shows in the tuple and what we can access then
                self.gp_weightpaint_bone_select = handle_keys(km, self.gp_weightpaint_bone_select) # a free chosen variable that we use downwards the code to display the text.

            elif item == 'wm.radial_control':
                # ------------- Brush Size
                if km.properties.data_path_primary == "tool_settings.gpencil_weight_paint.brush.size":
                    self.gp_weightpaint_brush_size = handle_keys(km, self.gp_weightpaint_brush_size)

                # ------------- Brush Strength
                elif km.properties.data_path_primary == "tool_settings.gpencil_weight_paint.brush.strength":
                    self.gp_weightpaint_brush_strength = handle_keys(km, self.gp_weightpaint_brush_strength)

                # ------------- Brush weight
                elif km.properties.data_path_primary == "tool_settings.gpencil_weight_paint.brush.weight":
                    self.gp_weightpaint_brush_weight = handle_keys(km, self.gp_weightpaint_brush_weight)

        self._flag = True # One time goingh through the tuples and setting the strings is enough. THIS HAS TO BE AT THE END !

    # ----------------------------------------------------------------------------

    scene   = context.scene
    mode = obj.mode # The different modes

    texts = [] # Our text array

    if mode == 'OBJECT':
        if obj.type == 'MESH':
            texts.append(([
                "------",
                "Default tool (Tweak) - Not readable. Hotkey in the default Keymap: D",
                "Move - 1 x " + self.move_obj_string,
                "Rotate - 1 x " + self.rotate_obj_string,
                "Scale - 1 x " + self.scale_obj_string,
                "Trackball - 2 x " + self.rotate_obj_string,
                "------",
                "Set Parent - " + self.make_parent,
                "Clear Parent - " + self.clear_parent,
                "Join Mesh - " + self.join_mesh,
                ]))

        elif obj.type:
            texts.append(([
                "------",
                "Default tool (Tweak) - Not readable. Hotkey in the default Keymap: D",
                "Move - 1 x "+ self.move_obj_string,
                "Rotate - 1 x "+ self.rotate_obj_string,
                "Scale - 1 x " + self.scale_obj_string,
                "Trackball - 2 x "+ self.rotate_obj_string,
                "------",
                "Set Parent - "+ self.make_parent,
                "Clear Parent - "+ self.clear_parent,
                ]))
    elif mode == 'EDIT':
        if obj.type == 'MESH':
            texts.append(([
                "------",
                "Default tool (Tweak) - Not readable. Hotkey in the default Keymap: D",
                "Move - 1 x "+ self.move_obj_string,
                "Rotate - 1 x "+ self.rotate_obj_string,
                "Scale - 1 x "+ self.scale_obj_string,
                "Trackball - 2 x "+ self.rotate_obj_string,
                "Vertex Slide - 2 x "+ self.move_obj_string,
                "------",
                "Point Select Mode - " + self.mesh_select_verts,
                "Edge Select Mode - " + self.mesh_select_edges,
                "Face Select Mode - " + self.mesh_select_faces,
                "------",
                "Pick shortest path - " + self.mesh_shortest_path,
                "Extrude - " + self.mesh_extrude,
                "Separate - " + self.mesh_separate,
                "------",
                "Select Edgeloop - " + self.mesh_loop_select,
                "Add Edgeloop to selection - " + self.mesh_loop_select_add,
                "Select Edgering - " + self.mesh_edgering_select,
                "Add Edgering to selection - " + self.mesh_edgering_select_add,
                "Mark Seam - " + self.mesh_mark_seam,
                "Clear Seam - " + self.clear_seam,
                ]))
        elif obj.type == 'CURVE':
            texts.append(([
                "------",
                "Default tool (Tweak) - Not readable. Hotkey in the default Keymap: D",
                "Move - 1 x "+ self.move_obj_string,
                "Rotate - 1 x "+ self.rotate_obj_string,
                "Scale - 1 x "+ self.scale_obj_string,
                "Trackball - 2 x "+ self.rotate_obj_string,
                "------",
                "Extrude - " + self.curve_extrude,
                "Add Vertex - " + self.curve_vertex_add,
                ]))
        # Has Surface the same hotkey set than curve? Unsure
        elif obj.type == 'SURFACE':
            texts.append(([
                "------",
                "Default tool (Tweak) - Not readable. Hotkey in the default Keymap: D",
                "Move - 1 x "+ self.move_obj_string,
                "Rotate - 1 x "+ self.rotate_obj_string,
                "Scale - 1 x "+ self.scale_obj_string,
                "Trackball - 2 x "+ self.rotate_obj_string,
                "------",
                "Extrude - " + self.curve_extrude,
                "Add Vertex - " + self.curve_vertex_add,
                ]))
        elif obj.type == 'FONT':
            texts.append(([
                "------",
                "Move - 1 x "+ self.move_obj_string,
                "Rotate - 1 x "+ self.rotate_obj_string,
                "Scale - 1 x "+ self.scale_obj_string,
                "Trackball - 2 x "+ self.rotate_obj_string,
                "------",
                "Text object in edit mode works like in a text editor",
                "Note that some hotkeys don't work.",
                "Their keystrokes gets captured by the text object."
                ]))
        elif obj.type == 'MBALL':
            texts.append(([
                "------",
                "Default tool (Tweak) - Not readable. Hotkey in the default Keymap: D",
                "Move - 1 x "+ self.move_obj_string,
                "Rotate - 1 x "+ self.rotate_obj_string,
                "Scale - 1 x "+ self.scale_obj_string,
                "Trackball - 2 x "+ self.rotate_obj_string
                ]))
        elif obj.type == 'LATTICE':
            texts.append(([
                "------",
                "Default tool (Tweak) - Not readable. Hotkey in the default Keymap: D",
                "Move - 1 x "+ self.move_obj_string,
                "Rotate - 1 x "+ self.rotate_obj_string,
                "Scale - 1 x "+ self.scale_obj_string,
                "Trackball - 2 x "+ self.rotate_obj_string,
                ]))
        elif obj.type == 'ARMATURE':
            texts.append(([
                "------",
                "Default tool (Tweak) - Not readable. Hotkey in the default Keymap: D",
                "Move - 1 x "+ self.move_obj_string,
                "Rotate - 1 x "+ self.rotate_obj_string,
                "Scale - 1 x "+ self.scale_obj_string,
                "Trackball - 2 x "+ self.rotate_obj_string,
                "------",
                "Extrude - " + self.armature_extrude,
                "Extrude forked (2 or more joints) - " + self.armature_extrude_forked,
                "Make Parent - " + self.armature_parent_set,
                "Clear Parent - " + self.armature_parent_clear,
                "Separate Bones - " + self.armature_separate,
                "------",
                "For Skeleton Sketching:",
                "Draw Stroke - " + self.armature_sketching_draw,
                "Draw Stroke snap - " + self.armature_sketching_draw_snap,
                "Draw Preview - " + self.armature_sketching_preview,
                "Draw Preview snap - " + self.armature_sketching_preview_snap,
                "Finish stroke - " + self.armature_sketching_finish_stroke
                ]))

    elif mode == 'SCULPT':
        texts.append(([
            "------",
            "Radial Control Keys:",
            "Brush size - " + self.sculpt_brush_size,
            "Brush strength - " + self.sculpt_brush_strength,
            "Brush angle - " + self.sculpt_brush_angle,
            "------",
            "Texture, Brush Mapping in Stencil mode:",
            "Move - " + self.stencil_control_translate,
            "Rotate - " + self.stencil_control_rotate,
            "Scale - " + self.stencil_control_scale,
            "Move Secondary - " + self.stencil_control_translate_sec,
            "Rotate Secondary - " + self.stencil_control_rotate_sec,
            "Scale Secondary - " + self.stencil_control_scale_sec
            ]))
    elif mode == 'VERTEX_PAINT':
        texts.append(([
            "------",
            "Radial Control Keys:",
            "Radius - " + self.vertexpaint_brush_size,
            "Strength -  " + self.vertexpaint_brush_strength,
            "Angle - " + self.vertexpaint_brush_angle,
            "------",
            "Texture, Brush Mapping in Stencil mode:",
            "Move - " + self.vertexpaint_stencil_control_translate,
            "Rotate - " + self.vertexpaint_stencil_control_rotate,
            "Scale - " + self.vertexpaint_stencil_control_scale,
            "Move secondary - " + self.vertexpaint_stencil_control_translate_sec,
            "Rotate secondary - " + self.vertexpaint_stencil_control_rotate_sec,
            "Scale secondary - " + self.vertexpaint_stencil_control_scale_sec
            ]))
    elif mode == 'WEIGHT_PAINT':
        texts.append(([
            "------",
            "Select Bone for weightpainting - " + self.weightpaint_bone_select,
            "Draw Gradient - " + self.weightpaint_draw_gradient,
            "------",
            "Radial Control Keys:",
            "Radius - " + self.weightpaint_brush_size,
            "Strength -  " + self.weightpaint_brush_strength,
            "Weight - " + self.weightpaint_brush_weight
            ]))
    elif mode == 'WEIGHT_GPENCIL':
        texts.append(([
            "------",
            "Select Bone for weightpainting - " + self.gp_weightpaint_bone_select,
            "------",
            "Radial Control Keys:",
            "Radius - " + self.gp_weightpaint_brush_size,
            "Strength -  " + self.gp_weightpaint_brush_strength,
            "Weight - " + self.gp_weightpaint_brush_weight
            ]))
    elif mode == 'TEXTURE_PAINT':
        texts.append(([
            "------",
            "Radial Control Keys:",
            "Radius - " + self.texturepaint_brush_size,
            "Strength -  " + self.texturepaint_brush_strength,
            "Angle - " + self.texturepaint_brush_angle,
            "Mask Angle - " + self.texturepaint_mask_angle,
            "------",
            "Texture Paint, Brush Mapping in Stencil mode:",
            "Move - " + self.texturepaint_stencil_control_translate,
            "Rotate - " + self.texturepaint_stencil_control_rotate,
            "Scale - " + self.texturepaint_stencil_control_scale,
            "Move secondary - " + self.texturepaint_stencil_control_translate_sec,
            "Rotate secondary - " + self.texturepaint_stencil_control_rotate_sec,
            "Scale secondary - " + self.texturepaint_stencil_control_scale_sec,
            "------",
            "Texture Paint, Stroke, Stroke Method Curve:",
            "Add Curve Point - " + self.texturepaint_strokemethod_curve,
            ]))
    elif mode == 'PARTICLE_EDIT':
        texts.append(([
            "------",
            "Radial Control Keys (Brush is not None):",
            "Radius - " + self.particle_brush_size,
            "Strength -  " + self.particle_brush_strength,
            ]))
    elif mode == 'POSE':
        texts.append(([
            "------",
            "Make Parent - "+ self.pose_parent_set,
            ]))


    self.mod_Y = 8.2 * context.window_manager.important_hotkeys_text_size # our second text block needs a bit offset. Every new line adds 0.55. Plus a bit more because of the + 1 to have a spacing between the lines.

    # Draw the text
    for data in texts:
        subpos_y = context.region.height-pos_y-context.window_manager.important_hotkeys_text_size-self.mod_Y # initial texts position
        for d in data:
            blf.position(0, pos_x, subpos_y-self.mod_Y, 0)
            blf.draw(0, d)
            subpos_y -= context.window_manager.important_hotkeys_text_size + 1 # Our spacing between the lines is the font size plus 1 to have a gap between the lines.


# The main text. Always shown. Navigation is the same everywhere.
def draw_maintext(self, context):

    # ------------ Get the hotkeys -------------------------------------------------

    wm            = bpy.context.window_manager # Blender window manager
    keymaps_3DV   = wm.keyconfigs.active.keymaps['3D View'] # 3D View hotkeys

    # ------------------------ 3D View Section
    if self._flag2 == False:

        #self.select_with = bpy.context.user_preferences.inputs.select_mouse # Select with left or right

        for item, km in keymaps_3DV.keymap_items.items(): # all the items in the tuple

            # ------------- Add to selection
            if item == 'view3d.select':
                if km.properties.extend == False and km.properties.deselect == False and km.properties.toggle == True and km.properties.center == False and km.properties.enumerate == False and km.properties.object == False:
                    self.add_to_selection = handle_keys(km, self.add_to_selection)

            # ------------- Move viewport
            elif item == 'view3d.move':
                self.move_view_string = handle_keys(km, self.move_view_string)

            # ------------- Rotate viewport
            elif item == 'view3d.rotate':
                self.rotate_view_string = handle_keys(km, self.rotate_view_string)

            # ------------- Zoom viewport
            elif item == 'view3d.zoom':
                self.zoom_view_string = handle_keys(km, self.zoom_view_string)

            # Reset 3D View is a plugin, and might not be installed.
            elif item == 'view3d.reset_3d_view':
                self.resetview_string = handle_keys(km, self.resetview_string)

            # Switch to camera
            elif item == 'view3d.view_camera':
                self.switch_to_camera = handle_keys(km, self.switch_to_camera)

            # Set 3d cursor
            elif item == 'view3d.cursor3d':
                self.set_3d_cursor = handle_keys(km, self.set_3d_cursor)

    # -------------------- Screen Section
    keymaps_3DV   = wm.keyconfigs.active.keymaps['Screen']

    if self._flag2 == False:

        for item, km in keymaps_3DV.keymap_items.items(): # all the items in the tuple

            # Render image
            if item == 'render.render' and km.properties.animation == False:
                self.render_image = handle_keys(km, self.render_image)

            # Show/Hide Render View
            if item == 'render.view_show':
                self.render_view_show = handle_keys(km, self.render_view_show)

    # ---------------------- Window Section
    keymaps_WIN   = wm.keyconfigs.active.keymaps['Window']

    if self._flag2 == False:

        for item, km in keymaps_WIN.keymap_items.items(): # all the items in the tuple

            # Render image
            if item == 'wm.search_menu':
                self.search_menu = handle_keys(km, self.search_menu)


    self._flag2 = True # One time goingh through the tuple and set the strings is enough.

    # ------------------- Draw the text

    font_id = 0  # XXX, need to find out how best to get this.

    # color variables
    font_color_r, font_color_g, font_color_b, font_color_alpha = context.window_manager.important_hotkeys_text_color

    # Calculate the text
    blf.position(0, pos_x, context.region.height-pos_y, 0) #titleposition
    blf.size(font_id, context.window_manager.important_hotkeys_text_size) # bfa - dpi defaults to 72 when ommited
    blf.color(font_id,font_color_r, font_color_g, font_color_b, font_color_alpha * 0.8) # color variables


    texts = []
    texts.append(([
        "Important Hotkeys",
        " ",
        #"Select with - "+ self.select_with + " Mouse Button",
        "Add To / Subtract from Selection - "+ self.add_to_selection,
        " - (Circle, Border and Lasso Select can be negated by holding Shift key)",
        "Move View - "+ self.move_view_string,
        "Rotate View - "+ self.rotate_view_string,
        "Zoom View - " + self.zoom_view_string,
        "Reset 3D View - " + self.resetview_string,
        "Set 3D Cursor - " + self.set_3d_cursor,
        "Search Menu - " + self.search_menu,
        "------",
        "Switch To / From Camera View - " + self.switch_to_camera,
        "Render Image - " + self.render_image,
        "Show/Hide Render View - " + self.render_view_show,
        ]))

    # Draw the text
    for data in texts:
        subpos_y = context.region.height-pos_y-context.window_manager.important_hotkeys_text_size # initial texts position
        for d in data:
            blf.position(0, pos_x, subpos_y, 0)
            blf.draw(0, d)
            subpos_y -= context.window_manager.important_hotkeys_text_size + 1 # Our spacing between the lines is the font size plus 1 to have a gap between the lines.


    # the second part of the text. When an object is selected ...
    # This one goes to the def draw_modetext
    if context.active_object:
        draw_modetext(self, context, context.active_object)

# ----------------------- Mainclass. Here happens the work.

class IH_OT_DrawImportantHotkeysModal(bpy.types.Operator):
    """Shows a list with important hotkeys\nNote that the hotkeys from the tool shelf tools can't be read\nThis is a design mistake in the tool shelf which can't be bypassed by this addon"""
    bl_idname = "view3d.draw_important_hotkeys"
    bl_label = "Draw Important Hotkeys"

    # We need to limit the check loop so that it only runs once.
    # For that we need the involved variables to be accessible across the functions
    # And a flag so that the stuff runs just onc
    def __init__(self, *args, **kwargs): # must call the parent function, introduced in 1dbe94c8ac commit
        super().__init__(*args, **kwargs) # must call the parent function, introduced in 1dbe94c8ac commit
        self._flag = False # our run once flag for the modal text
        self._flag2 = False # our run once flag for the fixed text
        self.mod_Y = 0

        keymap_name = bpy.context.preferences.keymap.active_keyconfig

        #print(keymap_name) #debug test

        # ------------ Fixed Strings
        # 3D View
        #self.select_with = NOT_FOUND_STRING
        self.add_to_selection = NOT_FOUND_STRING
        self.move_view_string = NOT_FOUND_STRING
        self.rotate_view_string = NOT_FOUND_STRING
        self.zoom_view_string = NOT_FOUND_STRING
        self.resetview_string = NOT_FOUND_STRING # plugin reset 3D View
        self.set_3d_cursor = NOT_FOUND_STRING # plugin reset 3D View
        # Window
        self.search_menu = NOT_FOUND_STRING # plugin reset 3D View
        # Screen
        self.switch_to_camera = NOT_FOUND_STRING
        self.render_image = NOT_FOUND_STRING
        self.render_view_show = NOT_FOUND_STRING

        # ---------- Modal Strings
        # 3D View
        if keymap_name in {'bforartists', 'Bforartists-macOS'} :
            self.move_obj_string = "Not readable. Key in default keymap W"
            self.rotate_obj_string = "Not readable. Key in default keymap E"
            self.scale_obj_string = "Not readable. Key in default keymap R"
        else :
            self.move_obj_string = NOT_FOUND_STRING
            self.rotate_obj_string = NOT_FOUND_STRING
            self.scale_obj_string = NOT_FOUND_STRING

        # Object Mode
        self.make_parent = NOT_FOUND_STRING
        self.clear_parent = NOT_FOUND_STRING
        self.join_mesh = NOT_FOUND_STRING
        # Mesh
        self.mesh_select_verts = NOT_FOUND_STRING
        self.mesh_select_edges = NOT_FOUND_STRING
        self.mesh_select_faces = NOT_FOUND_STRING
        self.mesh_shortest_path = NOT_FOUND_STRING
        self.mesh_extrude = NOT_FOUND_STRING
        self.mesh_separate = NOT_FOUND_STRING
        self.mesh_loop_select = NOT_FOUND_STRING
        self.mesh_loop_select_add = NOT_FOUND_STRING
        self.mesh_edgering_select = NOT_FOUND_STRING
        self.mesh_edgering_select_add = NOT_FOUND_STRING
        self.mesh_mark_seam = NOT_FOUND_STRING
        self.clear_seam = NOT_FOUND_STRING
        # Pose
        self.pose_parent_set = NOT_FOUND_STRING
        # Sculpt
        self.sculpt_brush_size = NOT_FOUND_STRING
        self.sculpt_brush_strength = NOT_FOUND_STRING
        self.sculpt_brush_angle = NOT_FOUND_STRING
        self.stencil_control_translate = NOT_FOUND_STRING
        self.stencil_control_translate_sec = NOT_FOUND_STRING
        self.stencil_control_scale = NOT_FOUND_STRING
        self.stencil_control_rotate = NOT_FOUND_STRING
        self.stencil_control_scale_sec = NOT_FOUND_STRING
        self.stencil_control_rotate_sec = NOT_FOUND_STRING
        # Vertex Paint
        self.vertexpaint_brush_size = NOT_FOUND_STRING
        self.vertexpaint_brush_strength = NOT_FOUND_STRING
        self.vertexpaint_brush_angle = NOT_FOUND_STRING
        self.vertexpaint_stencil_control_translate = NOT_FOUND_STRING
        self.vertexpaint_stencil_control_rotate = NOT_FOUND_STRING
        self.vertexpaint_stencil_control_scale = NOT_FOUND_STRING
        self.vertexpaint_stencil_control_translate_sec = NOT_FOUND_STRING
        self.vertexpaint_stencil_control_rotate_sec = NOT_FOUND_STRING
        self.vertexpaint_stencil_control_scale_sec = NOT_FOUND_STRING
        # Weight Paint
        self.weightpaint_bone_select = NOT_FOUND_STRING
        self.weightpaint_draw_gradient = NOT_FOUND_STRING
        self.weightpaint_brush_size = NOT_FOUND_STRING
        self.weightpaint_brush_strength = NOT_FOUND_STRING
        self.weightpaint_brush_weight = NOT_FOUND_STRING
        # Grease Pencil Weight Paint
        self.gp_weightpaint_bone_select = NOT_FOUND_STRING
        self.gp_weightpaint_brush_size = NOT_FOUND_STRING
        self.gp_weightpaint_brush_strength = NOT_FOUND_STRING
        self.gp_weightpaint_brush_weight = NOT_FOUND_STRING
        # Texture Paint
        self.texturepaint_brush_size = NOT_FOUND_STRING
        self.texturepaint_brush_strength = NOT_FOUND_STRING
        self.texturepaint_brush_angle = NOT_FOUND_STRING
        self.texturepaint_mask_angle = NOT_FOUND_STRING
        self.texturepaint_stencil_control_translate = NOT_FOUND_STRING
        self.texturepaint_stencil_control_rotate = NOT_FOUND_STRING
        self.texturepaint_stencil_control_scale = NOT_FOUND_STRING
        self.texturepaint_stencil_control_translate_sec = NOT_FOUND_STRING
        self.texturepaint_stencil_control_rotate_sec = NOT_FOUND_STRING
        self.texturepaint_stencil_control_scale_sec = NOT_FOUND_STRING
        self.texturepaint_strokemethod_curve = NOT_FOUND_STRING
        # Particle Edit
        self.particle_brush_size = NOT_FOUND_STRING
        self.particle_brush_strength = NOT_FOUND_STRING
        # Curve
        self.curve_extrude = NOT_FOUND_STRING
        self.curve_vertex_add =NOT_FOUND_STRING
        # Armature
        self.armature_extrude = NOT_FOUND_STRING
        self.armature_extrude_forked = NOT_FOUND_STRING
        self.armature_parent_set = NOT_FOUND_STRING
        self.armature_parent_clear = NOT_FOUND_STRING
        self.armature_separate = NOT_FOUND_STRING
        self.armature_sketching_draw = NOT_FOUND_STRING
        self.armature_sketching_draw_snap = NOT_FOUND_STRING
        self.armature_sketching_preview = NOT_FOUND_STRING
        self.armature_sketching_preview_snap = NOT_FOUND_STRING
        self.armature_sketching_finish_stroke = NOT_FOUND_STRING


    # Our modal function. The text will display as long as it is not cancelled.
    def modal(self, context, event):
        if context.area:
            context.area.tag_redraw()

            if not context.window_manager.showhide_flag:
                # stop script
                bpy.types.SpaceView3D.draw_handler_remove(self._handle, 'WINDOW')
                return {'CANCELLED'}

        return {'PASS_THROUGH'}

    def invoke(self, context, event):
        if context.area.type == 'VIEW_3D':
            if context.window_manager.showhide_flag is False:
                context.window_manager.showhide_flag = True # operator is called for the first time, start everything

                # Add draw handler
                self._handle = bpy.types.SpaceView3D.draw_handler_add(draw_maintext, (self, context), 'WINDOW', 'POST_PIXEL')
                context.window_manager.modal_handler_add(self)

                return {'RUNNING_MODAL'}
            else:
                # operator is called again, stop displaying
                context.window_manager.showhide_flag = False
                self.key = []
                return {'CANCELLED'}
        else:
            self.report({'WARNING'}, "View3D not found, cannot run operator")
            return {'CANCELLED'}

#------------------------ Menu - a buttton in the 3D View in the Properties sidebar in the Show Text panel

class VIEW3D_PT_ShowtextPanel(bpy.types.Panel):
    bl_label = "Important Hotkeys"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "View"

    def draw(self, context):
        layout = self.layout
        wm = context.window_manager

        if not wm.showhide_flag:
            layout.operator("view3d.draw_important_hotkeys", text="Show Text")
        else:
            layout.operator("view3d.draw_important_hotkeys", text="Hide Text", depress=True)

        row = layout.row(align=True)
        split = row.split(factor=0.2)
        left_side = split.column(align=True)
        left_side.prop(wm, "important_hotkeys_text_color", text="")
        split = split.split()
        right_side = split.column()
        right_side.prop(wm, "important_hotkeys_text_size")


# properties used by the script
def init_properties():
    wm = bpy.types.WindowManager

    # Runstate initially always set to False
    # note: it is not stored in the Scene, but in window manager.
    # I guess we could also create and use a self.showhide_flag instead.
    wm.showhide_flag = bpy.props.BoolProperty(default=False)

    # the font size.
    wm.important_hotkeys_text_size = bpy.props.IntProperty(
        name="Text Size",
        description="Text size displayed on 3D View",
        default=11, min=8, max=150)

    # color variables
    wm.important_hotkeys_text_color = bpy.props.FloatVectorProperty(
        name="Text Color",
        description="Color for the text",
        default=(1.0, 1.0, 1.0, 1.0),
        min=0.1,
        max=1,
        subtype='COLOR',
        size=4)


# removal of properties when script is disabled
def clear_properties():
    props = (
        "showhide_flag",
        "important_hotkeys_text_size",
        "important_hotkeys_text_color", # color variables
    )

    for prop in props:
        delattr(bpy.types.WindowManager, prop)

# -------------------------- Register - Unregister

classes = (
    IH_OT_DrawImportantHotkeysModal,
    VIEW3D_PT_ShowtextPanel,
)

def register():
    init_properties()  # everything initialize.
    from bpy.utils import register_class
    for cls in classes:
       register_class(cls)

def unregister():
    from bpy.utils import unregister_class
    for cls in classes:
       unregister_class(cls)
    clear_properties() # cleaning up after the job is done

