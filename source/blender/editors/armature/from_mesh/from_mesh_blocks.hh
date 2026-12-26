/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), the Blocks shape: the cut of a mesh into box-like parts
 * (from_mesh_blocks.cc), read by the rules that make bones of them (from_mesh_blocks_rig.cc).
 */

#pragma once

#include "BLI_vector.hh"

#include "from_mesh_grid.hh"
#include "from_mesh_obb.hh"
#include "from_mesh_rig.hh"

namespace blender::ed::armature::from_mesh {

/** One box-like part of the mesh. */
struct BlockPart {
  /** The solid voxels of the part (grid indices, sorted): one face connected piece. */
  Vector<int64_t> cells;
  /** Smallest box around the voxels, axes longest first. */
  OrientedBox box;
  /** Volume of the voxels. */
  float volume = 0.0f;
  /** The shell the part was cut from (#BlockCut::shell_of_tri). */
  int shell = 0;
};

struct BlockCut {
  Grid grid;
  Vector<BlockPart> parts;
  /** Shell of every triangle of the mesh. */
  Vector<int> shell_of_tri;
  /** Shells with a volume (a single surface is judged more strictly). */
  int shells = 0;
  /** Volume of all parts over the volume of their boxes. */
  float fill = 0.0f;
  /** Set when the mesh is refused before or while it is cut. */
  BlocksRefusal refusal = BlocksRefusal::None;
  /** False when the progress callback stopped the run. */
  bool finished = true;
};

/**
 * BFA - Auto picks Blocks (#7373): the first, cheap test of #cut_into_blocks on its own, so that
 * Shape Auto does not pay for the mirror plane search on a mesh that is refused anyway.
 */
bool looks_boxy(const TriMeshRef &mesh);

/**
 * Cut the mesh into box-like parts: the voxel solid of every shell is split by the planes of its
 * inward creases, the smallest cut first. \a grid_x0 is the X of a voxel face (the mirror plane
 * of a symmetric shape, so both halves are cut alike). A mesh that is not made of boxes at all is
 * refused by a cheap test before the voxels are made.
 */
BlockCut cut_into_blocks(const TriMeshRef &mesh,
                         float grid_x0,
                         bool mirrored,
                         ProgressFn progress);

}  // namespace blender::ed::armature::from_mesh
