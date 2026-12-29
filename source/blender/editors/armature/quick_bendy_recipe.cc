/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Quick Bendy Bone (#7292), Bforartists only: the recipe, see `quick_bendy_recipe.hh`.
 */

#include <algorithm>
#include <cmath>
#include <cstdio>

#include "BLI_array.hh"
#include "BLI_math_vector.hh"
#include "BLI_string_utf8.hh"
#include "BLI_task.hh"

#include "DNA_armature_types.h"

#include "quick_bendy_recipe.hh"

namespace blender::ed::quick_bendy {

constexpr float EPS = 1e-9f;

/* -------------------------------------------------------------------- */
/** \name Names
 * \{ */

/** Length of a trailing `.NNN` (three or more digits), 0 without one. */
static int number_suffix_length(const StringRef name)
{
  int i = int(name.size());
  int digits = 0;
  while (i > 0 && name[i - 1] >= '0' && name[i - 1] <= '9') {
    i--;
    digits++;
  }
  return (digits >= 3 && i > 0 && name[i - 1] == '.') ? digits + 1 : 0;
}

void split_side(const StringRef name_full, std::string &r_base, std::string &r_side)
{
  StringRef name = name_full.drop_suffix(number_suffix_length(name_full));
  StringRef side;
  for (const char *token : {"L", "R", "l", "r", "left", "right", "Left", "Right"}) {
    const int64_t len = StringRef(token).size() + 1;
    if (name.size() >= len && name.endswith(token) && strchr("._-", name[name.size() - len])) {
      side = name.substr(name.size() - len);
      name = name.drop_suffix(len);
      break;
    }
  }
  name = name.drop_suffix(number_suffix_length(name));
  r_base = name;
  r_side = side;
}

/** Join, shortening `prefix` so the result fits a bone name. */
static std::string fit_name(const StringRef prefix, const StringRef tail)
{
  constexpr int max_len = MAXBONENAME - 1;
  int64_t keep = std::min<int64_t>(prefix.size(), max_len - tail.size());
  /* Do not cut inside a multi-byte UTF-8 character. */
  while (keep > 0 && keep < prefix.size() && (uchar(prefix[keep]) & 0xC0) == 0x80) {
    keep--;
  }
  return std::string(prefix.substr(0, std::max<int64_t>(keep, 0))) + std::string(tail);
}

std::string Namer::alloc(const StringRef base,
                         const StringRef kind,
                         const StringRef side,
                         const bool first_bare)
{
  if (first_bare) {
    const std::string name = fit_name(base, std::string(kind) + std::string(side));
    if (this->taken.add(name)) {
      return name;
    }
  }
  for (int i = 1;; i++) {
    char number[16];
    std::snprintf(number, sizeof(number), ".%03d", i);
    const std::string name = fit_name(base,
                                      std::string(kind) + std::string(number) + std::string(side));
    if (this->taken.add(name)) {
      return name;
    }
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Chains
 * \{ */

static float3 direction_of(const BoneSnap &bone)
{
  const float3 d = bone.tail - bone.head;
  const float len = math::length(d);
  return len > EPS ? d / len : float3(0.0f, 0.0f, 1.0f);
}

Vector<Chain> find_chains(const Span<BoneSnap> snaps, const Span<bool> selected)
{
  const auto chained = [&](const int i) {
    const int p = snaps[i].parent;
    return p != -1 && selected[p] && snaps[i].connected;
  };

  Array<Vector<int>> children(snaps.size());
  Vector<int> starts;
  for (const int i : snaps.index_range()) {
    if (!selected[i]) {
      continue;
    }
    if (chained(i)) {
      children[snaps[i].parent].append(i);
    }
    else {
      starts.append(i);
    }
  }
  /* A fixed order, by name, so the same input always gives the same names. */
  std::sort(starts.begin(), starts.end(), [&](const int a, const int b) {
    return snaps[a].name < snaps[b].name;
  });

  Vector<Chain> chains;
  Vector<int> queue = starts;
  Array<bool> seen(snaps.size(), false);
  for (int64_t read = 0; read < queue.size(); read++) {
    const int first = queue[read];
    if (seen[first]) {
      continue;
    }
    Chain chain;
    chain.attach = snaps[first].parent;
    chain.bones.append(first);
    seen[first] = true;
    int current = first;
    while (!children[current].is_empty()) {
      const float3 d = direction_of(snaps[current]);
      int next = -1;
      float best = 0.0f;
      for (const int c : children[current]) {
        const float dot = math::dot(direction_of(snaps[c]), d);
        if (next == -1 || dot > best || (dot == best && snaps[c].name > snaps[next].name)) {
          next = c;
          best = dot;
        }
      }
      for (const int c : children[current]) {
        if (c != next) {
          queue.append(c); /* Side branches become chains of their own. */
        }
      }
      if (seen[next]) {
        break;
      }
      chain.bones.append(next);
      seen[next] = true;
      current = next;
    }
    chains.append(std::move(chain));
  }

  /* A chain comes after the chain its first bone hangs from. */
  Array<int> owner(snaps.size(), -1);
  for (const int i : chains.index_range()) {
    for (const int b : chains[i].bones) {
      owner[b] = i;
    }
  }
  Vector<Chain> ordered;
  Array<bool> done(chains.size(), false);
  bool progressed = true;
  while (ordered.size() < chains.size() && progressed) {
    progressed = false;
    for (const int i : chains.index_range()) {
      if (done[i]) {
        continue;
      }
      /* The nearest ancestor that belongs to a chain: unselected bones in between count too. */
      int a = chains[i].attach;
      while (a != -1 && owner[a] == -1) {
        a = snaps[a].parent;
      }
      if (a == -1 || owner[a] == i || done[owner[a]]) {
        ordered.append(chains[i]);
        done[i] = true;
        progressed = true;
      }
    }
  }
  for (const int i : chains.index_range()) {
    if (!done[i]) {
      ordered.append(chains[i]);
    }
  }
  return ordered;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Segments and Rest Curve
 * \{ */

static float3 perpendicular(const float3 &z, const float3 &t)
{
  float3 r = z - t * math::dot(z, t);
  if (math::length(r) < 1e-6f) {
    r = math::cross(t, float3(1.0f, 0.0f, 0.0f));
    if (math::length(r) < 1e-6f) {
      r = math::cross(t, float3(0.0f, 1.0f, 0.0f));
    }
  }
  return math::normalize(r);
}

/**
 * Auto: one segment per `radius` of length, at least 8. Fewer show as a kink where one bendy bone
 * meets the next.
 */
static int segments_num(const Params &params, const float unit_length, const float radius)
{
  float n = DEFAULT_SEGMENTS;
  if (params.segments_mode == SegmentsMode::Number) {
    n = float(params.segments);
  }
  else if (params.segments_mode == SegmentsMode::Length) {
    n = std::nearbyint(unit_length / std::max(params.segment_length, 1e-6f));
  }
  else if (radius > 0.0f) {
    n = std::max(std::nearbyint(unit_length / radius), float(DEFAULT_SEGMENTS));
  }
  return int(std::clamp(n, float(MIN_SEGMENTS), float(MAX_SEGMENTS)));
}

/**
 * Handle length of a tangent handle bendy bone as a fraction of its chord at ease 1.0, as Blender
 * computes it (`BKE_pchan_bbone_handles_compute`): 1/3 for parallel end tangents, 2/3 for
 * opposite.
 */
static float handle_factor(const float3 &t0, const float3 &t1)
{
  const float d = std::clamp(math::dot(t0, t1), -1.0f, 1.0f);
  if (d > 1.0f - 1e-5f) {
    return 0.25f / 0.75f;
  }
  if (d < -1.0f + 1e-5f) {
    return 0.5f / 0.75f;
  }
  const float a = std::acos(d) / 2.0f;
  return ((1.0f - std::cos(a)) / (std::sin(a) * 2.0f)) / std::sin(a) / 0.75f;
}

static float distance_to_polyline(const float3 &point, const Span<float3> line)
{
  float best = 1e30f;
  for (const int i : line.index_range().drop_back(1)) {
    const float3 ab = line[i + 1] - line[i];
    const float len_sq = std::max(math::length_squared(ab), 1e-18f);
    const float t = std::clamp(math::dot(point - line[i], ab) / len_sq, 0.0f, 1.0f);
    best = std::min(best, math::length_squared(point - (line[i] + ab * t)));
  }
  return std::sqrt(best);
}

/* Fit only when ease 1.0 misses the old chain by more than this (both mean distances, in chords),
 * and only when the best ease pair brings the error under this fraction of that. */
constexpr float FIT_MIN_ERROR = 0.05f;
constexpr float FIT_MIN_GAIN = 0.6f;

float2 fit_ease(const Span<float3> samples,
                const float3 &p0,
                const float3 &t0,
                const float3 &p1,
                const float3 &t1)
{
  const float chord = math::distance(p0, p1);
  if (chord < EPS || samples.size() < 3) {
    return float2(1.0f);
  }
  constexpr int steps = 41; /* Ease 0 to 2 in steps of 0.05, index 20 is 1.0. */
  constexpr int points = 48;
  const auto ease_at = [](const int i) { return float(i) * 2.0f / float(steps - 1); };
  const float factor = handle_factor(math::normalize(t0), math::normalize(t1));

  struct Row {
    float score = 1e30f;
    float error = 1e30f;
    float ease_out = 1.0f;
    float error_default = 0.0f;
  };
  Array<Row> rows(steps);
  threading::parallel_for(IndexRange(steps), 1, [&](const IndexRange range) {
    for (const int i : range) {
      const float g0 = ease_at(i);
      const float3 h0 = p0 + t0 * (factor * chord * g0);
      Row &row = rows[i];
      for (const int j : IndexRange(steps)) {
        const float g1 = ease_at(j);
        const float3 h1 = p1 - t1 * (factor * chord * g1);
        float3 curve[points];
        for (const int k : IndexRange(points)) {
          const float t = float(k) / float(points - 1);
          const float u = 1.0f - t;
          curve[k] = p0 * (u * u * u) + h0 * (3.0f * u * u * t) + h1 * (3.0f * u * t * t) +
                     p1 * (t * t * t);
        }
        float old_to_curve = 0.0f;
        for (const float3 &s : samples) {
          old_to_curve += distance_to_polyline(s, Span<float3>(curve, points));
        }
        float curve_to_old = 0.0f;
        for (const float3 &c : Span<float3>(curve, points)) {
          curve_to_old += distance_to_polyline(c, samples);
        }
        const float error = (old_to_curve / float(samples.size()) + curve_to_old / float(points)) /
                            chord;
        if (i == 20 && j == 20) {
          row.error_default = error;
        }
        /* A small pull towards 1.0 decides ties (a straight chain). */
        const float score = error +
                            1e-3f * ((g0 - 1.0f) * (g0 - 1.0f) + (g1 - 1.0f) * (g1 - 1.0f));
        if (score < row.score) {
          row.score = score;
          row.error = error;
          row.ease_out = g1;
        }
      }
    }
  });

  int best = 0;
  for (const int i : IndexRange(1, steps - 1)) {
    if (rows[i].score < rows[best].score) {
      best = i;
    }
  }
  const float error_default = rows[20].error_default;
  if (error_default < FIT_MIN_ERROR || rows[best].error > FIT_MIN_GAIN * error_default) {
    return float2(1.0f);
  }
  const float2 ease(ease_at(best), rows[best].ease_out);
  /* An ease at the end of its range: one cubic cannot follow this chain (a coil), keep 1.0. */
  if (std::min(ease.x, ease.y) < 0.05f || std::max(ease.x, ease.y) > 1.95f) {
    return float2(1.0f);
  }
  return ease;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Plans
 * \{ */

ChainPlan plan_chain(const Span<BoneSnap> snaps,
                     const Chain &chain,
                     const Params &params,
                     const float radius,
                     Namer &namer)
{
  ChainPlan plan;
  plan.old_bones = chain.bones;
  plan.attach = chain.attach;

  const int bones_num = int(chain.bones.size());
  Array<float> lengths(bones_num);
  Array<float> cumulative(bones_num + 1, 0.0f);
  for (const int i : IndexRange(bones_num)) {
    const BoneSnap &b = snaps[chain.bones[i]];
    lengths[i] = std::max(math::distance(b.head, b.tail), EPS);
    cumulative[i + 1] = cumulative[i] + lengths[i];
  }
  const float total = cumulative[bones_num];
  plan.length = total;
  plan.old_starts.extend(cumulative.as_span());

  /* Unit borders as arc lengths along the old chain. */
  Vector<float> cuts;
  if (params.units == Units::PerBone) {
    cuts.extend(cumulative.as_span());
  }
  else {
    const int units_num = params.units == Units::One ? 1 : std::max(1, params.unit_count);
    for (const int i : IndexRange(units_num + 1)) {
      cuts.append(total * float(i) / float(units_num));
    }
  }
  cuts.first() = 0.0f;
  cuts.last() = total;
  /* A border within 5 % of a bone next to an old joint moves onto the joint: no sliver of weight
   * goes to the neighbouring unit and the control sits exactly on the joint. */
  for (const int i : IndexRange(1, std::max<int64_t>(cuts.size() - 2, 0))) {
    for (const int k : IndexRange(1, std::max(bones_num - 1, 0))) {
      if (std::abs(cuts[i] - cumulative[k]) < 0.05f * std::min(lengths[k - 1], lengths[k])) {
        cuts[i] = cumulative[k];
        break;
      }
    }
  }

  /* Position, tangent and Z reference at an arc length; joints take the average of both bones. */
  const auto locate = [&](const float s) {
    Boundary b;
    b.s = s;
    const float tolerance = 1e-6f * total;
    const BoneSnap &first = snaps[chain.bones.first()];
    const BoneSnap &last = snaps[chain.bones.last()];
    for (const int k : IndexRange(1, std::max(bones_num - 1, 0))) {
      if (std::abs(s - cumulative[k]) <= tolerance) {
        const BoneSnap &a = snaps[chain.bones[k - 1]];
        const BoneSnap &c = snaps[chain.bones[k]];
        float3 t = direction_of(a) + direction_of(c);
        t = math::length(t) > 1e-6f ? math::normalize(t) : direction_of(c);
        b.pos = c.head;
        b.tangent = t;
        b.zref = perpendicular(a.zaxis + c.zaxis, t);
        return b;
      }
    }
    if (s <= tolerance) {
      b.pos = first.head;
      b.tangent = direction_of(first);
      b.zref = perpendicular(first.zaxis, b.tangent);
      return b;
    }
    if (s >= total - tolerance) {
      b.pos = last.tail;
      b.tangent = direction_of(last);
      b.zref = perpendicular(last.zaxis, b.tangent);
      return b;
    }
    int k = 0;
    for (const int i : IndexRange(bones_num)) {
      if (cumulative[i] <= s) {
        k = i;
      }
    }
    const BoneSnap &bone = snaps[chain.bones[k]];
    b.pos = math::interpolate(bone.head, bone.tail, (s - cumulative[k]) / lengths[k]);
    b.tangent = direction_of(bone);
    b.zref = perpendicular(bone.zaxis, b.tangent);
    return b;
  };

  for (const float s : cuts) {
    plan.bounds.append(locate(s));
  }

  const int units_num = int(cuts.size()) - 1;
  for (const int i : IndexRange(units_num)) {
    Unit unit;
    unit.b0 = i;
    unit.b1 = i + 1;
    unit.length = math::distance(plan.bounds[i].pos, plan.bounds[i + 1].pos);
    unit.segments = segments_num(params, unit.length, radius);
    plan.units.append(unit);
  }

  /* Control length: a fraction of the shorter neighbouring unit (controls are shared). */
  for (const int j : plan.bounds.index_range()) {
    float shortest = 1e30f;
    if (j > 0) {
      shortest = std::min(shortest, plan.units[j - 1].length);
    }
    if (j < units_num) {
      shortest = std::min(shortest, plan.units[j].length);
    }
    plan.bounds[j].control_length = params.control_length * shortest;
  }

  /* Names. A single unit is `<base>.bendy`. */
  std::string base, side;
  split_side(snaps[chain.bones.first()].name, base, side);
  for (const int i : IndexRange(units_num)) {
    if (params.units == Units::PerBone) {
      std::string old_base, old_side;
      split_side(snaps[chain.bones[i]].name, old_base, old_side);
      plan.units[i].name = namer.alloc(old_base, ".bendy", old_side, true);
    }
    else {
      plan.units[i].name = namer.alloc(base, ".bendy", side, units_num == 1);
    }
  }
  if (params.controls) {
    for (Boundary &b : plan.bounds) {
      b.name = namer.alloc(base, ".ctrl", side, false);
    }
  }

  /* Share every old bone between the units its length overlaps. */
  plan.weights.resize(bones_num);
  for (const int k : IndexRange(bones_num)) {
    float sum = 0.0f;
    for (const int i : IndexRange(units_num)) {
      const float overlap = std::min(cumulative[k + 1], cuts[i + 1]) -
                            std::max(cumulative[k], cuts[i]);
      if (overlap > 1e-6f * total) {
        plan.weights[k].append({i, overlap / lengths[k]});
        sum += overlap / lengths[k];
      }
    }
    if (plan.weights[k].is_empty()) {
      /* A bone of almost no length can still carry weight: all of it goes to the unit it lies in.
       */
      int unit = 0;
      while (unit < units_num - 1 && cuts[unit + 1] <= cumulative[k]) {
        unit++;
      }
      plan.weights[k].append({unit, 1.0f});
      sum = 1.0f;
    }
    for (WeightShare &share : plan.weights[k]) {
      share.fraction /= sum;
    }
  }

  /* Ease: the user's value, or (Follow Chain Curve) the value that puts the rest curve on the old
   * chain, scaled by the user's value. Only for tangent handles on controls, and only for a unit
   * that covers two or more old bones: one straight old bone has no inner curve to follow. */
  for (const int i : IndexRange(units_num)) {
    Unit &unit = plan.units[i];
    unit.ease_in = params.ease_in;
    unit.ease_out = params.ease_out;
    int covered = 0;
    for (const Vector<WeightShare> &shares : plan.weights) {
      covered += std::any_of(
          shares.begin(), shares.end(), [&](const WeightShare &w) { return w.unit == i; });
    }
    if (params.fit_curve && params.controls && params.handle_type == HandleType::Tangent &&
        covered >= 2)
    {
      constexpr int samples_num = 48;
      Array<float3> samples(samples_num);
      for (const int k : IndexRange(samples_num)) {
        samples[k] =
            locate(cuts[i] + (cuts[i + 1] - cuts[i]) * float(k) / float(samples_num - 1)).pos;
      }
      const Boundary &b0 = plan.bounds[i];
      const Boundary &b1 = plan.bounds[i + 1];
      const float2 ease = fit_ease(samples, b0.pos, b0.tangent, b1.pos, b1.tangent);
      unit.ease_in = std::clamp(ease.x * params.ease_in, 0.0f, 2.0f);
      unit.ease_out = std::clamp(ease.y * params.ease_out, 0.0f, 2.0f);
    }
  }

  /* Keys can follow only when unit i IS old bone i. */
  plan.one_to_one = units_num == bones_num;
  if (plan.one_to_one) {
    for (const int i : IndexRange(units_num + 1)) {
      plan.one_to_one &= std::abs(cuts[i] - cumulative[i]) < 1e-5f * total;
    }
  }
  return plan;
}

ChainPlan plan_grow(const float3 &origin,
                    const float3 &direction,
                    const float3 &zref,
                    const float length,
                    const Params &params,
                    const StringRef base,
                    const StringRef side,
                    const StringRef reuse_control,
                    Namer &namer)
{
  ChainPlan plan;
  plan.length = length;
  const float3 t = math::normalize(direction);
  const float3 z = perpendicular(zref, t);
  for (const int i : IndexRange(2)) {
    Boundary b;
    b.s = i ? length : 0.0f;
    b.pos = origin + t * b.s;
    b.tangent = t;
    b.zref = z;
    b.control_length = params.control_length * length;
    plan.bounds.append(b);
  }
  Unit unit;
  unit.b0 = 0;
  unit.b1 = 1;
  unit.length = length;
  unit.segments = segments_num(params, length, 0.0f);
  unit.ease_in = params.ease_in; /* A grown unit has no old chain to follow. */
  unit.ease_out = params.ease_out;
  unit.name = namer.alloc(base, ".bendy", side, true);
  plan.units.append(unit);
  if (params.controls) {
    plan.bounds[0].name = reuse_control.is_empty() ? namer.alloc(base, ".ctrl", side, false) :
                                                     std::string(reuse_control);
    plan.bounds[1].name = namer.alloc(base, ".ctrl", side, false);
  }
  return plan;
}

/** \} */

}  // namespace blender::ed::quick_bendy
