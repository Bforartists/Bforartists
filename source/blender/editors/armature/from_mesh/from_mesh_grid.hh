/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373): the dense voxel grid and its neighbor loop, shared by the
 * blob center line (from_mesh_blob.cc) and the Blocks shape (from_mesh_blocks.cc).
 */

#pragma once

#include <cmath>

#include "BLI_math_vector.hh"
#include "BLI_math_vector_types.hh"

namespace blender::ed::armature::from_mesh {

/** Dense voxel grid with at least #PAD empty cells on every side. */
struct Grid {
  int3 dims = int3(0);
  double3 origin = double3(0.0);
  double h = 1.0;

  int64_t size() const
  {
    return int64_t(dims.x) * dims.y * dims.z;
  }
  int64_t index(const int3 &c) const
  {
    return (int64_t(c.x) * dims.y + c.y) * dims.z + c.z;
  }
  int3 cell(const int64_t i) const
  {
    return int3(int(i / (int64_t(dims.y) * dims.z)), int((i / dims.z) % dims.y), int(i % dims.z));
  }
  bool has(const int3 &c) const
  {
    return c.x >= 0 && c.y >= 0 && c.z >= 0 && c.x < dims.x && c.y < dims.y && c.z < dims.z;
  }
  float3 centre(const int64_t i) const
  {
    const int3 c = this->cell(i);
    return float3((double3(c.x, c.y, c.z) + 0.5) * h + origin);
  }
  int3 cell_at(const float3 &p) const
  {
    const double3 q = (double3(p) - origin) / h;
    return math::clamp(int3(int(std::floor(q.x)), int(std::floor(q.y)), int(std::floor(q.z))),
                       int3(0),
                       dims - int3(1));
  }
};

/** Call `fn` with every one of the 26 (or 6) neighbours of cell `i` and the length of the step. */
template<typename Fn>
void for_neighbours(const Grid &grid, const int64_t i, const bool faces_only, const Fn &fn)
{
  const int3 c = grid.cell(i);
  for (int x = -1; x <= 1; x++) {
    for (int y = -1; y <= 1; y++) {
      for (int z = -1; z <= 1; z++) {
        const int steps = std::abs(x) + std::abs(y) + std::abs(z);
        const int3 n = c + int3(x, y, z);
        if (steps == 0 || (faces_only && steps > 1) || !grid.has(n)) {
          continue;
        }
        fn(grid.index(n), std::sqrt(float(steps)));
      }
    }
  }
}

}  // namespace blender::ed::armature::from_mesh
