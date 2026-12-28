/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): small helpers shared by the files of this folder only.
 */

#pragma once

#include <algorithm>
#include <cmath>

#include "BLI_math_vector_types.hh"
#include "BLI_span.hh"
#include "BLI_task.hh"
#include "BLI_time.hh"
#include "BLI_vector.hh"

namespace blender::ed::armature::from_mesh {

/** Seconds since some start, for the timing lists. */
inline double now_seconds()
{
  return BLI_time_now_seconds();
}

/**
 * Neighbour lists are sorted vectors ("small sets"): a loop over them has a fixed order, which
 * Python's `set` loops of the prototype did not guarantee. Sizes are small (a vertex has about
 * six neighbours), so the linear shifts cost nothing.
 */
namespace sorted_set {

inline bool contains(const Vector<int> &set, const int value)
{
  return std::binary_search(set.begin(), set.end(), value);
}

inline bool insert(Vector<int> &set, const int value)
{
  const auto it = std::lower_bound(set.begin(), set.end(), value);
  if (it != set.end() && *it == value) {
    return false;
  }
  set.insert(it - set.begin(), value);
  return true;
}

inline bool erase(Vector<int> &set, const int value)
{
  const auto it = std::lower_bound(set.begin(), set.end(), value);
  if (it == set.end() || *it != value) {
    return false;
  }
  set.remove(it - set.begin());
  return true;
}

/** True when the two sets share an element. */
inline bool intersects(const Vector<int> &a, const Vector<int> &b)
{
  int i = 0, j = 0;
  while (i < a.size() && j < b.size()) {
    if (a[i] == b[j]) {
      return true;
    }
    if (a[i] < b[j]) {
      i++;
    }
    else {
      j++;
    }
  }
  return false;
}

}  // namespace sorted_set

/**
 * Sum of `fn(i)` over `[0, size)` with a result that does not depend on the thread count: the
 * range is cut into fixed chunks, each chunk is summed in order, the chunk sums are added in
 * order.
 */
template<typename Fn> inline double ordered_sum(const int64_t size, const Fn &fn)
{
  constexpr int64_t chunk_size = 4096;
  const int64_t chunks = (size + chunk_size - 1) / chunk_size;
  Vector<double> partial(chunks, 0.0);
  threading::parallel_for(IndexRange(chunks), 4, [&](const IndexRange range) {
    for (const int64_t c : range) {
      double sum = 0.0;
      const int64_t end = std::min(size, (c + 1) * chunk_size);
      for (int64_t i = c * chunk_size; i < end; i++) {
        sum += fn(i);
      }
      partial[c] = sum;
    }
  });
  double total = 0.0;
  for (const double p : partial) {
    total += p;
  }
  return total;
}

}  // namespace blender::ed::armature::from_mesh
