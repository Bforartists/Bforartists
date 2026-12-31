# SPDX-FileCopyrightText: 2023 Blender Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

set(INC
  ../asset
  ../include
  ../space_graph
  ../../asset_system
  ../../makesrna
  # BFA - Motion View: node declarations for the exclusion check.
  ../../nodes
  # RNA_prototypes.hh
  ${CMAKE_BINARY_DIR}/source/blender/makesrna
)

set(INC_SYS
)

set(SRC
  anim_asset_ops.cc
  anim_channels_defines.cc
  anim_channels_edit.cc
  anim_convert.cc
  anim_deps.cc
  anim_draw.cc
  anim_filter.cc
  anim_filter_channel.cc
  anim_filter_collect.cc
  anim_filter_debug.cc
  anim_filter_draw.cc
  anim_filter_fake_context.cc
  anim_filter_grouping.cc
  anim_filter_iter.cc
  anim_filter_read_write.cc
  anim_filter_space_runtime.cc
  anim_filter_tree_view.cc
  anim_ipo_utils.cc
  anim_markers.cc
  # BFA - Motion View: cache of poses and meshes for a frame range.
  anim_motion_cache.cc
  anim_motion_cache_exclude.cc
  anim_motion_cache_inputs.cc
  anim_motion_cache_intern.hh
  anim_motion_cache_test.cc
  anim_motion_paths.cc
  # BFA - Motion View: runtime of the live motion paths and their editing.
  anim_motion_path_edit.cc
  anim_motion_path_intern.hh
  anim_motion_path_nla.cc
  anim_motion_path_ops.cc
  anim_motion_view.cc
  anim_motion_view_settings.cc
  anim_ops.cc
  drivers.cc
  fmodifier_ui.cc
  keyframes_draw.cc
  keyframes_edit.cc
  keyframes_general.cc
  keyframes_keylist.cc
  keyframing.cc
  keyingsets.cc
  time_scrub_ui.cc
  transformable.cc
  world_space_copy.cc

  anim_filter_collect_intern.hh
  anim_intern.hh
  keyframes_general_intern.hh
)

set(LIB
  PRIVATE bf::blenkernel
  PRIVATE bf::animrig
  PRIVATE bf::blenlib
  PRIVATE bf::blenloader
  PRIVATE bf::blentranslation
  PRIVATE bf::depsgraph
  PRIVATE bf::dna
  PRIVATE bf::extern::xxhash
  PRIVATE bf::gpu
  PRIVATE bf::intern::clog
  PRIVATE bf::intern::guardedalloc
  PRIVATE bf::nodes
  PRIVATE bf::sequencer
  PRIVATE bf::windowmanager
)

if(WITH_PYTHON)
  add_definitions(-DWITH_PYTHON)
endif()

# BFA - Motion View: the development-only test operator and the BFA_MC_* environment switches
# (which turn safeties off for negative controls). Off by default, switch on to run the tests.
option(WITH_BFA_MOTION_VIEW_TESTS "Motion View test operator and test switches (test builds only)" OFF)
mark_as_advanced(WITH_BFA_MOTION_VIEW_TESTS)
if(WITH_BFA_MOTION_VIEW_TESTS)
  add_definitions(-DWITH_BFA_MOTION_VIEW_TESTS)
endif()

blender_add_lib(bf_editor_animation "${SRC}" "${INC}" "${INC_SYS}" "${LIB}")

# RNA_prototypes.hh
add_dependencies(bf_editor_animation bf_rna)

if(WITH_GTESTS)
  set(TEST_SRC
    anim_draw_test.cc
    anim_filter_test.cc
    keyframes_general_test.cc
    keyframes_keylist_test.cc
    transformable_test.cc
  )
  set(TEST_INC
  )
  set(TEST_LIB
  )
  blender_add_test_suite_lib(editor_animation "${TEST_SRC}" "${INC};${TEST_INC}" "${INC_SYS}" "${LIB};${TEST_LIB}")
endif()
