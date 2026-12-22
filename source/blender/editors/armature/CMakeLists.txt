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
  pose_puppet.cc # BFA - native Puppet pose tool (#7367)
  puppet_highlight.cc # BFA - Puppet hover gizmo and highlight (#7368)
  puppet_hud.cc # BFA - Puppet "Building Puppet" panel and Level pop-up (#7368)
  puppet_level.cc # BFA - Puppet Level rule (#7368)
  puppet_pick.cc # BFA - Puppet skin table and pick (#7368)
  puppet_scan.cc # BFA - Puppet control scan and cache (#7368)
  pose_select.cc
  pose_slide.cc
  pose_transform.cc
  pose_utils.cc

  armature_intern.hh
  meshlaplacian.h
  puppet_hud.hh # BFA - Puppet (#7368)
  puppet_pick.hh # BFA - Puppet (#7368)
  puppet_scan.hh # BFA - Puppet (#7368)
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
