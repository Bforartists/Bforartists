# SPDX-FileCopyrightText: 2023 Blender Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

set(INC
  ../include
  ../../makesrna
  ../../../../intern/eigen
  # RNA_prototypes.hh
  ${CMAKE_BINARY_DIR}/source/blender/makesrna
)

set(INC_SYS
)

set(SRC
  armature_add.cc
  armature_edit.cc
  armature_naming.cc
  armature_ops.cc
  armature_relations.cc
  armature_select.cc
  armature_skinning.cc
  armature_utils.cc
  bone_collections.cc
  editarmature_undo.cc
  meshlaplacian.cc
  pose_edit.cc
  pose_lib_2.cc
  pose_select.cc
  pose_slide.cc
  pose_transform.cc
  pose_utils.cc

  # BFA - Armature from Mesh (#7301), Bforartists only.
  from_mesh/armature_from_mesh.cc
  from_mesh/from_mesh_air.cc
  from_mesh/from_mesh_air.hh
  from_mesh/from_mesh_apply.cc
  from_mesh/from_mesh_apply.hh
  from_mesh/from_mesh.hh
  # BFA - large to small Blob (#7373): the centre line of blobby shapes.
  from_mesh/from_mesh_animal.cc
  from_mesh/from_mesh_auto.cc
  from_mesh/from_mesh_blob.cc
  from_mesh/from_mesh_blocks.cc
  from_mesh/from_mesh_blocks.hh
  from_mesh/from_mesh_blocks_rig.cc
  from_mesh/from_mesh_build.cc
  from_mesh/from_mesh_bvh.cc
  from_mesh/from_mesh_contract.cc
  from_mesh/from_mesh_gather.cc
  from_mesh/from_mesh_chains.cc
  from_mesh/from_mesh_face.cc
  from_mesh/from_mesh_face.hh
  from_mesh/from_mesh_feet.cc
  # BFA - clothes and props (#7373): what the other selected objects do on the rigged mesh.
  from_mesh/from_mesh_follow.cc
  from_mesh/from_mesh_follow.hh
  # BFA - heads (#7373): neck, head, jaw and ears of a standing body.
  from_mesh/from_mesh_head.cc
  from_mesh/from_mesh_graph.cc
  from_mesh/from_mesh_grid.hh
  from_mesh/from_mesh_intern.hh
  from_mesh/from_mesh_limbs.cc
  # BFA - pieces and presets (#7373): joints of recognized parts pulled inside the mesh.
  from_mesh/from_mesh_inside.cc
  from_mesh/from_mesh_jaw.cc
  from_mesh/from_mesh_jaw.hh
  # BFA - models made of many objects (#7373): which meshes are parts of one model.
  from_mesh/from_mesh_figure.cc
  from_mesh/from_mesh_figure.hh
  from_mesh/from_mesh_join.cc
  from_mesh/from_mesh_join.hh
  # BFA - puppet jaws (#7373): an open mouth gets a lower and an upper jaw bone.
  from_mesh/from_mesh_mouth.cc
  from_mesh/from_mesh_mouth.hh
  # BFA - separate pieces (#7373): the oriented box of a part, so its bone follows the part.
  from_mesh/from_mesh_obb.cc
  from_mesh/from_mesh_obb.hh
  # BFA - models made of many objects (#7373): bones fitted to the objects.
  from_mesh/from_mesh_part_bones.cc
  from_mesh/from_mesh_part_bones.hh
  # BFA - smart parts (#7373): hands, feet and knees recognized and built from templates.
  from_mesh/from_mesh_parts.cc
  from_mesh/from_mesh_parts.hh
  from_mesh/from_mesh_parent.hh
  from_mesh/from_mesh_patch.cc
  from_mesh/from_mesh_patch.hh
  from_mesh/from_mesh_pieces.cc
  from_mesh/from_mesh_pipeline.cc
  from_mesh/from_mesh_progress_panel.cc
  from_mesh/from_mesh_progress_panel.hh
  from_mesh/from_mesh_prop.cc
  from_mesh/from_mesh_prop.hh
  from_mesh/from_mesh_rig.hh
  # BFA - shoulders (#7373): the shoulder joint found on cross sections of the arm.
  from_mesh/from_mesh_section.cc
  from_mesh/from_mesh_section.hh
  from_mesh/from_mesh_shoulders.cc
  from_mesh/from_mesh_squash.cc
  from_mesh/from_mesh_squash.hh
  from_mesh/from_mesh_split.cc
  from_mesh/from_mesh_symmetry.cc
  from_mesh/from_mesh_tree.cc
  from_mesh/from_mesh_voxel.cc
  from_mesh/from_mesh_weights.cc

  # BFA - Armature from Selection (#7381), Bforartists only.
  from_selection/armature_from_selection.cc
  from_selection/from_selection.hh
  from_selection/from_selection_plan.cc
  from_selection/from_selection_scene.cc

  armature_intern.hh
  meshlaplacian.h
)

set(LIB
  PRIVATE bf::animrig
  PRIVATE bf::asset_system
  PRIVATE bf::blenfont
  PRIVATE bf::blenkernel
  PRIVATE bf::blenlib
  PRIVATE bf::blenloader
  PRIVATE bf::blentranslation
  PRIVATE bf::depsgraph
  PRIVATE bf::dna
  PRIVATE bf::gpu
  PRIVATE bf::intern::clog
  PRIVATE bf::intern::guardedalloc
  PRIVATE bf::windowmanager
)


blender_add_lib(bf_editor_armature "${SRC}" "${INC}" "${INC_SYS}" "${LIB}")

# RNA_prototypes.hh
add_dependencies(bf_editor_armature bf_rna)
