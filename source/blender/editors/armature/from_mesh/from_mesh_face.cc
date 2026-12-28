/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, face extras (#7373): at Detail High a recognized human head with a jaw
 * also gets `nose`, `brow.L/R` and `eye.L/R`, all children of the head. The maintainer asked for
 * them; study 10 had advised to leave brows and eyes out, so every feature has to be found in the
 * mesh and is left out when it is not clearly there. No bone is placed by proportion alone.
 *
 * Everything is measured in the frame of the face: `s` to the object's left (+X, the `.L` side),
 * `f` forward, `h` up, zero at the corner of the mouth in the mirror plane. Lengths are shares of
 * `H`, the height from there to the top of the head.
 *
 * - Nose: the front-most point of the profile above the mouth, with a hollow below it, the bridge
 *   behind it above, and the face well behind it to both sides.
 * - Eyes: a mirrored pair of round shells (of the mesh or of the other selected objects) behind
 *   the face at eye height. Without them the sockets: a mirrored pair of openings between lids, or
 *   of hollows as deep. Shallow hollows are not guessed at.
 * - Brows: only above found eyes, from their inner to their outer end on the skin.
 *
 * Invariants: the bones of one side are the mirror image of the other; a face bone takes no part
 * in any other weighting (#BoneSpec::face), so the weights of all other bones are those of a rig
 * without it, but for the share it takes from the head bone near it (#apply_face_weights). A bone
 * is only made when it moves some vertices (#moves_enough).
 */

#include <algorithm>
#include <array>
#include <cmath>
#include <optional>

#include "BKE_deform.hh"
#include "BKE_mesh.hh"
#include "BKE_object_deform.h"

#include "BLI_array.hh"
#include "BLI_map.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"
#include "BLI_set.hh"

#include "DEG_depsgraph.hh"

#include "DNA_mesh_types.h"
#include "DNA_meshdata_types.h"
#include "DNA_object_types.h"

#include "from_mesh.hh"
#include "from_mesh_face.hh"
#include "from_mesh_parts.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** Own values, all shares of `H` (mouth to top of the head), measured on the MakeHuman heads of
 * the test set and on the generated heads with eyeballs. */
/** The nose is looked for in this range above the mouth. */
constexpr float NOSE_LOW = 0.05f, NOSE_HIGH = 0.45f;
/** It stands out by this much over the hollow below and the bridge above ... */
constexpr float NOSE_PROFILE = 0.025f;
/** ... and over the face this far to both sides of it: a faceted round head has a little of all
 * of this somewhere on its front and no nose. */
constexpr float NOSE_SIDE = 0.14f, NOSE_SIDE_OUT = 0.05f;
/** An eyeball: its size, the least second and third side of its box to the longest one, the
 * place. A cartoon animal head carries big eyes far out, facing sideways. */
constexpr float EYE_SIZE_MIN = 0.05f, EYE_SIZE_MAX = 0.55f, EYE_ROUND = 0.45f, EYE_DEEP = 0.15f;
constexpr float EYE_SIDE_MIN = 0.07f, EYE_SIDE_MAX = 1.0f, EYE_HIGH = 0.75f;
/** BFA - an eye sits on the front of the face, not at its outline: its middle lies within this
 * share of the half width of the skin at its height, measured up to #EYE_BAND above and below
 * (#7373). The round ear shells of low poly heads are at 0.93 to 0.95 and were taken for
 * eyeballs, the big eyes of cartoon heads reach 0.61. */
constexpr float EYE_EDGE_MAX = 0.8f, EYE_BAND = 0.1f;
/** Eyes without an eyeball: an opening or socket this deep against what surrounds it, with that
 * within this reach on all four sides. */
constexpr float SOCKET_DEPTH = 0.07f, SOCKET_REACH = 0.2f;
/** A nose or brow holds at least this many vertices of the skin by half or more, an eye without a
 * ball has as many lid vertices in its reach: a coarse cartoon face has none on its brow and the
 * bone would do nothing. */
constexpr int VERTS_MIN = 4;
constexpr int SAMPLES = 60;

float ramp(const float x)
{
  const float t = std::clamp(x, 0.0f, 1.0f);
  return t * t * (3.0f - 2.0f * t);
}

float dist_to_segment(const float3 &p, const float3 &a, const float3 &b)
{
  const float3 ab = b - a;
  const float t = std::clamp(
      math::dot(p - a, ab) / std::max(math::length_squared(ab), 1e-20f), 0.0f, 1.0f);
  return math::distance(p, a + ab * t);
}

/** The frame of one face and the skin it is measured on. */
struct Face {
  float3 origin, side, front, up = float3(0.0f, 0.0f, 1.0f);
  float height = 0.0f;
  const SurfaceBVH *skin = nullptr;

  float3 at(const float s, const float f, const float h) const
  {
    return origin + side * s + front * f + up * h;
  }
  float3 local(const float3 &p) const
  {
    const float3 q = p - origin;
    return float3(math::dot(q, side), math::dot(q, front), math::dot(q, up));
  }
  /** How far forward the skin reaches at (s, h): the first hit from the front. */
  std::optional<float> depth(const float s, const float h) const
  {
    const float far = 3.0f * height;
    const SurfaceBVH::Hit hit = skin->ray_cast(at(s, far, h), -front, 2.0f * far);
    return hit.tri < 0 ? std::nullopt : std::optional<float>(far - hit.distance);
  }
  /** Inside the skin, by the number of surfaces above. */
  bool inside(float3 p) const
  {
    int hits = 0;
    for (; hits < 64; hits++) {
      const SurfaceBVH::Hit hit = skin->ray_cast(p, up, 4.0f * height);
      if (hit.tri < 0) {
        break;
      }
      p = hit.point + up * (1e-4f * height);
    }
    return hits % 2 == 1;
  }
};

/** The tip of the nose in `(f, h)`, see the top of this file. */
std::optional<float2> find_nose(const Face &face)
{
  const float H = face.height;
  std::array<std::optional<float>, SAMPLES + 1> profile;
  auto h_of = [&](const int i) {
    return math::interpolate(NOSE_LOW, NOSE_HIGH + 0.25f, float(i) / SAMPLES) * H;
  };
  int tip = -1;
  for (const int i : IndexRange(SAMPLES + 1)) {
    profile[i] = face.depth(0.0f, h_of(i));
    if (!profile[i]) {
      return std::nullopt;
    }
    if (h_of(i) <= NOSE_HIGH * H && (tip < 0 || *profile[i] > *profile[tip])) {
      tip = i;
    }
  }
  if (tip <= 0 || h_of(tip) >= (NOSE_HIGH - 0.02f) * H) {
    return std::nullopt;
  }
  float below = *profile[tip], above = *profile[tip];
  for (const int i : IndexRange(SAMPLES + 1)) {
    if (i < tip) {
      below = std::min(below, *profile[i]);
    }
    else if (h_of(i) <= h_of(tip) + 0.25f * H) {
      above = std::min(above, *profile[i]);
    }
  }
  const float f = *profile[tip];
  if (f - below < NOSE_PROFILE * H || f - above < NOSE_PROFILE * H) {
    return std::nullopt;
  }
  for (const float s : {-NOSE_SIDE * H, NOSE_SIDE * H}) {
    const std::optional<float> beside = face.depth(s, h_of(tip));
    if (beside && *beside > f - NOSE_SIDE_OUT * H) {
      return std::nullopt; /* A muzzle, a mask or a brim, not a nose. */
    }
  }
  return float2(f, h_of(tip));
}

/** Is there enough skin under a nose, a brow or an eye without a ball, on both sides? */
bool moves_enough(const Face &face,
                  const Span<float3> positions,
                  const Span<int> skin_verts,
                  const FaceFeature &feature,
                  const float reach)
{
  int count[2] = {0, 0};
  for (const int v : skin_verts) {
    const float3 mirrored = positions[v] - face.side * (2.0f * face.local(positions[v]).x);
    count[0] += dist_to_segment(positions[v], feature.from, feature.to) < reach;
    count[1] += dist_to_segment(mirrored, feature.from, feature.to) < reach;
  }
  return std::min(count[0], count[1]) >= VERTS_MIN;
}

/** A shell in the frame of a face. */
struct Shell {
  float3 lo = float3(std::numeric_limits<float>::max());
  float3 hi = float3(std::numeric_limits<float>::lowest());
  float3 centre() const
  {
    return 0.5f * (lo + hi);
  }
  /** The longest side of the box. */
  float size() const
  {
    return math::reduce_max(hi - lo);
  }
};

void add_shells(const Face &face, const TriMeshRef &mesh, Vector<Shell> &shells)
{
  if (mesh.tris.is_empty()) {
    return;
  }
  const Vector<int> shell_of = vertex_shells(mesh);
  Map<int, Shell> found;
  for (const int3 &t : mesh.tris) {
    Shell &shell = found.lookup_or_add_default(shell_of[t.x]);
    for (const int k : IndexRange(3)) {
      const float3 p = face.local(mesh.positions[t[k]]);
      shell.lo = math::min(shell.lo, p);
      shell.hi = math::max(shell.hi, p);
    }
  }
  /* In the order of the vertices: the choice between equal shells must not depend on a hash. */
  Set<int> added;
  for (const int3 &t : mesh.tris) {
    if (added.add(shell_of[t.x])) {
      shells.append(found.lookup(shell_of[t.x]));
    }
  }
}

/** One eye in `(s, f, h)`, the left one (`s > 0`), and the radius of its eyeball (0: none). */
struct Eye {
  float3 centre;
  float radius = 0.0f;
};

/** The largest mirrored pair of round shells at eye height: the eyeballs. Iris and cornea shells
 * inside them are smaller and follow them by #apply_face_weights. */
std::optional<Eye> find_eyeballs(const Face &face,
                                 Span<Shell> shells,
                                 Span<float3> skin_points,
                                 const std::optional<float2> &nose)
{
  const float H = face.height;
  const float low = nose ? nose->y - 0.02f * H : 0.2f * H;
  /* In front of the mouth corner by no more than the nose: glasses are flat and stand further. */
  const float front_most = nose ? nose->x : 0.1f * H;
  /* Half the width of the skin at height `h`, 0 when there is no skin there. */
  auto half_width = [&](const float h) {
    float wide = 0.0f;
    for (const float3 &p : skin_points) {
      const float3 q = face.local(p);
      if (std::abs(q.z - h) <= EYE_BAND * H) {
        wide = std::max(wide, std::abs(q.x));
      }
    }
    return wide;
  };
  auto is_eye = [&](const Shell &shell) {
    const float size = shell.size();
    const float3 c = shell.centre();
    float3 d = shell.hi - shell.lo;
    std::sort(&d.x, &d.x + 3);
    return size >= EYE_SIZE_MIN * H && size <= EYE_SIZE_MAX * H && d.y >= EYE_ROUND * size &&
           d.x >= EYE_DEEP * size && c.z >= low && c.z <= EYE_HIGH * H &&
           std::abs(c.x) >= EYE_SIDE_MIN * H && std::abs(c.x) <= EYE_SIDE_MAX * H &&
           c.y >= -0.45f * H && c.y <= front_most && shell.lo.x * shell.hi.x > 0.0f &&
           std::abs(c.x) <= EYE_EDGE_MAX * half_width(c.z);
  };
  std::optional<Eye> best;
  const Shell *largest = nullptr;
  for (const Shell &left : shells) {
    if (!is_eye(left) || left.centre().x <= 0.0f) {
      continue;
    }
    for (const Shell &right : shells) {
      const float size = left.size();
      float3 mirrored = right.centre();
      mirrored.x = -mirrored.x;
      if (!is_eye(right) || math::distance(mirrored, left.centre()) > 0.25f * size ||
          right.size() < 0.75f * size || right.size() > 1.33f * size)
      {
        continue;
      }
      const float radius = 0.25f * (size + right.size());
      if (!best || radius > best->radius) {
        best = Eye{0.5f * (left.centre() + mirrored), radius};
        largest = &left;
      }
    }
  }
  if (best) {
    /* An eyeball of several shells (rings, a cap, an iris): the ball is what the shells that
     * touch each other cover. It never grows much beyond the largest of them, so that lids or a
     * face of loose pieces are not taken with it. */
    Shell ball = *largest;
    const float most = 1.6f * largest->size();
    for (bool grown = true; grown;) {
      grown = false;
      for (const Shell &part : shells) {
        const bool touches = part.lo.x <= ball.hi.x && part.hi.x >= ball.lo.x &&
                             part.lo.y <= ball.hi.y && part.hi.y >= ball.lo.y &&
                             part.lo.z <= ball.hi.z && part.hi.z >= ball.lo.z;
        Shell with = ball;
        with.lo = math::min(with.lo, part.lo);
        with.hi = math::max(with.hi, part.hi);
        if (touches && with.size() <= most && with.lo.x > 0.0f &&
            (with.lo != ball.lo || with.hi != ball.hi))
        {
          ball = with;
          grown = true;
        }
      }
    }
    best = Eye{ball.centre(), 0.5f * ball.size()};
  }
  return best;
}

/** The eyes without an eyeball: a mirrored pair of openings between lids, or of sockets as deep as
 * one, see the top of this file. A shallow hollow is not taken: brow, temple and cheek make many
 * of them and a bone placed by one of those sits beside the eye. The centre is at the depth of the
 * rim, both sides alike. */
std::optional<Eye> find_sockets(const Face &face, const float2 &nose)
{
  const float H = face.height;
  constexpr float STEP = 0.0125f, FROM = 0.03f;
  constexpr int NS = 45, NH = 46;
  const int reach = int(SOCKET_REACH / STEP);
  auto s_of = [&](const int i) { return STEP * i * H; };
  auto h_of = [&](const int j) { return nose.y + (FROM + STEP * j) * H; };
  /* Depth of both sides; a ray through the head is as deep as can be. */
  Array<float> depth(2 * NS * NH);
  for (const int side : IndexRange(2)) {
    for (const int j : IndexRange(NH)) {
      for (const int i : IndexRange(NS)) {
        depth[(side * NH + j) * NS + i] =
            face.depth(side == 0 ? s_of(i) : -s_of(i), h_of(j)).value_or(-3.0f * H);
      }
    }
  }
  /* A pit: something stands well in front of it above, below, inward and outward. */
  auto pit = [&](const int side, const int i, const int j) {
    const float deep = depth[(side * NH + j) * NS + i] + SOCKET_DEPTH * H;
    for (const int2 &step : {int2(1, 0), int2(-1, 0), int2(0, 1), int2(0, -1)}) {
      bool walled = false;
      for (int k = 1; k <= reach && !walled; k++) {
        const int a = i + step.x * k, b = j + step.y * k;
        if (a < 0 || a >= NS || b < 0 || b >= NH) {
          break;
        }
        walled = depth[(side * NH + b) * NS + a] > deep;
      }
      if (!walled) {
        return false;
      }
    }
    return true;
  };
  Array<bool> open(NS * NH);
  for (const int j : IndexRange(NH)) {
    for (const int i : IndexRange(NS)) {
      open[j * NS + i] = pit(0, i, j) && pit(1, i, j);
    }
  }

  /* The largest patch of pits that has the shape and the place of an eye. */
  std::optional<Eye> best;
  int best_cells = 0;
  Array<bool> seen(NS * NH, false);
  for (const int first : open.index_range()) {
    if (!open[first] || seen[first]) {
      continue;
    }
    Vector<int> patch = {first};
    seen[first] = true;
    int2 lo(NS, NH), hi(0, 0);
    float2 sum(0.0f);
    float rim = 0.0f;
    int rim_count = 0;
    for (int n = 0; n < patch.size(); n++) {
      const int2 c(patch[n] % NS, patch[n] / NS);
      lo = math::min(lo, c);
      hi = math::max(hi, c);
      sum += float2(c);
      for (const int2 &step : {int2(1, 0), int2(-1, 0), int2(0, 1), int2(0, -1)}) {
        const int2 d = c + step;
        if (d.x < 0 || d.x >= NS || d.y < 0 || d.y >= NH) {
          continue;
        }
        const int cell = d.y * NS + d.x;
        if (!open[cell]) {
          rim += 0.5f * (depth[cell] + depth[NH * NS + cell]);
          rim_count++;
        }
        else if (!seen[cell]) {
          seen[cell] = true;
          patch.append(cell);
        }
      }
    }
    const float width = (hi.x - lo.x + 1) * STEP, height = (hi.y - lo.y + 1) * STEP;
    const float2 mean = sum / float(patch.size());
    const float s = STEP * mean.x;
    if (patch.size() > best_cells && rim_count > 0 && width >= 0.06f && width <= 0.32f &&
        height >= 0.025f && height <= 0.25f && width >= 0.7f * height && s >= 0.08f && s <= 0.4f)
    {
      best_cells = int(patch.size());
      best = Eye{float3(s * H, rim / rim_count, h_of(0) + STEP * H * mean.y), 0.0f};
    }
  }
  return best;
}

}  // namespace

void add_face_bones(RigResult &R, const AnalysisInput &in, const RigOptions &opts)
{
  if (opts.detail < HAND_DEPTH_HIGH_FROM || !opts.recognize_parts || R.method == "PIECES" ||
      R.method == "BLOCKS" || in.mesh.tris.is_empty())
  {
    return;
  }
  for (RecognizedHead &head : R.heads) {
    if (head.animal || !head.has_mouth) {
      continue;
    }
    auto bone_of = [&](const char *name) {
      for (const int k : R.bones.index_range()) {
        if (R.bones[k].name == head.prefix + name) {
          return int(k);
        }
      }
      return -1;
    };
    const int skull = bone_of("head");
    if (skull < 0 || bone_of("jaw") < 0) {
      continue; /* Max Bones took them away. */
    }

    Face face;
    face.side = R.symmetric ? R.plane_normal :
                              math::cross(face.up, head.mouth_corner - head.mouth_hinge);
    face.side.z = 0.0f;
    face.side = math::normalize(face.side);
    if (math::dot(face.side, in.local_x) < 0.0f) {
      face.side = -face.side;
    }
    face.front = head.mouth_corner - head.mouth_hinge;
    face.front.z = 0.0f;
    face.front = math::normalize(face.front - face.side * math::dot(face.front, face.side));
    face.origin = head.mouth_corner;
    if (R.symmetric) {
      const float3 n = math::normalize(R.plane_normal);
      face.origin -= n * (math::dot(n, face.origin) - R.plane_d);
    }
    face.height = R.bones[skull].tail.z - face.origin.z;
    if (!(face.height > 0.0f) || math::length_squared(face.front) < 0.5f) {
      continue;
    }

    /* The skin: the shell the chin is on. Hair, glasses and eyes are shells of their own and must
     * not be taken for the face. */
    const Vector<int> shell_of = vertex_shells(in.mesh);
    const SurfaceBVH whole(in.mesh.positions, in.mesh.tris);
    const SurfaceBVH::Hit chin = whole.ray_cast(
        face.at(0.0f, 3.0f * face.height, -0.15f * face.height), -face.front);
    if (chin.tri < 0) {
      continue;
    }
    Vector<int> skin_tris;
    for (const int t : in.mesh.tris.index_range()) {
      if (shell_of[in.mesh.tris[t].x] == shell_of[in.mesh.tris[chin.tri].x]) {
        skin_tris.append(t);
      }
    }
    const SurfaceBVH skin(in.mesh.positions, in.mesh.tris, skin_tris);
    Set<int> seen;
    Vector<int> skin_verts;
    for (const int t : skin_tris) {
      for (const int k : IndexRange(3)) {
        if (seen.add(in.mesh.tris[t][k])) {
          skin_verts.append(in.mesh.tris[t][k]);
        }
      }
    }
    face.skin = &skin;
    const float H = face.height;

    /* A bone of the head that is there already (the lids of big cartoon eyes are made like ears)
     * holds the skin around it, a second one beside it would get nothing. */
    auto is_free = [&](const FaceFeature &feature, const float reach) {
      for (const BoneSpec &b : R.bones) {
        for (const float t : {0.0f, 0.5f, 1.0f}) {
          if (b.parent == skull && b.name != head.prefix + "jaw" &&
              dist_to_segment(math::interpolate(b.head, b.tail, t), feature.from, feature.to) <
                  2.0f * feature.outer)
          {
            return false;
          }
        }
      }
      return moves_enough(face, in.mesh.positions, skin_verts, feature, reach);
    };

    Vector<FaceFeature> features;
    const std::optional<float2> nose = find_nose(face);
    if (nose) {
      FaceFeature feature;
      feature.name = "nose";
      feature.head = face.at(0.0f, nose->x - 0.15f * H, nose->y + 0.06f * H);
      feature.tail = face.at(0.0f, nose->x - 0.015f * H, nose->y);
      feature.from = face.at(0.0f, nose->x - 0.06f * H, nose->y + 0.03f * H);
      feature.to = face.at(0.0f, nose->x, nose->y);
      feature.inner = 0.05f * H;
      feature.outer = 0.16f * H;
      feature.strength = 0.85f;
      if (face.inside(feature.head) && face.inside(feature.tail) && is_free(feature, 0.1f * H)) {
        features.append(feature);
      }
    }

    Vector<Shell> shells;
    add_shells(face, in.mesh, shells);
    add_shells(face, in.others, shells);
    Vector<float3> skin_points;
    for (const int v : skin_verts) {
      skin_points.append(in.mesh.positions[v]);
    }
    std::optional<Eye> eye = find_eyeballs(face, shells, skin_points, nose);
    if (!eye && nose) {
      eye = find_sockets(face, *nose);
    }
    if (eye) {
      const float3 c = eye->centre;
      FaceFeature feature;
      feature.name = "eye.L";
      if (eye->radius > 0.0f) {
        feature.head = face.at(c.x, c.y, c.z);
        feature.tail = face.at(c.x, c.y + std::max(eye->radius, 0.04f * H), c.z);
        feature.from = feature.to = feature.head;
        feature.eyeball = 1.25f * eye->radius;
      }
      else {
        /* From where the eyeball would be to the opening: inside the socket, so no test against
         * the skin, which an opening lets into the head. */
        feature.head = face.at(c.x, c.y - 0.08f * H, c.z);
        feature.tail = face.at(c.x, c.y - 0.005f * H, c.z);
        feature.from = feature.to = face.at(c.x, c.y, c.z);
        feature.inner = 0.03f * H;
        feature.outer = 0.09f * H;
        feature.strength = 0.6f;
      }
      if (eye->radius > 0.0f || is_free(feature, feature.outer)) {
        features.append(feature);
        /* The brow: the ridge above the eye, or the skin a little above it. */
        const float top = c.z + (eye->radius > 0.0f ? eye->radius : 0.07f * H);
        float brow_h = 0.0f, brow_f = std::numeric_limits<float>::lowest();
        for (int i = 0; i <= 12; i++) {
          const float h = top + (0.03f + 0.01f * i) * H;
          const std::optional<float> f = face.depth(c.x, h);
          if (f && *f > brow_f) {
            brow_f = *f;
            brow_h = h;
          }
        }
        const float inner_s = std::max(c.x - 0.11f * H, 0.05f * H), outer_s = c.x + 0.12f * H;
        const std::optional<float> inner_f = face.depth(inner_s, brow_h),
                                   outer_f = face.depth(outer_s, brow_h);
        /* Both ends on the face: not past its edge, not into a hole. */
        if (inner_f && outer_f && brow_h < 0.85f * H && brow_f > c.y &&
            std::abs(*inner_f - brow_f) < 0.18f * H && std::abs(*outer_f - brow_f) < 0.18f * H)
        {
          FaceFeature brow;
          brow.name = "brow.L";
          brow.head = face.at(inner_s, *inner_f - 0.012f * H, brow_h);
          brow.tail = face.at(outer_s, *outer_f - 0.012f * H, brow_h);
          brow.from = brow.head;
          brow.to = brow.tail;
          brow.inner = 0.025f * H;
          /* Wide enough that a raised brow pushes the forehead and does not fold over it. */
          brow.outer = 0.13f * H;
          brow.strength = 0.75f;
          if (face.inside(brow.head) && face.inside(brow.tail) && is_free(brow, 0.08f * H)) {
            features.append(brow);
          }
        }
      }
    }

    /* The bones, the right side as the mirror image of the left one. Max Bones: the nose first,
     * then the eyes, then the brows, each pair only whole. */
    auto mirror = [&](const float3 &p) {
      return p - face.side * (2.0f * math::dot(p - face.origin, face.side));
    };
    for (FaceFeature &feature : features) {
      const bool paired = feature.name.back() == 'L';
      if (R.bones.size() + (paired ? 2 : 1) > opts.max_bones) {
        break;
      }
      feature.name = head.prefix + feature.name;
      for (const int side : IndexRange(paired ? 2 : 1)) {
        FaceFeature f = feature;
        if (side == 1) {
          f.name.back() = 'R';
          f.head = mirror(f.head);
          f.tail = mirror(f.tail);
          f.from = mirror(f.from);
          f.to = mirror(f.to);
        }
        BoneSpec bone;
        bone.name = f.name;
        bone.head = f.head;
        bone.tail = f.tail;
        bone.radius_head = bone.radius_tail = bone.weight_radius_head = 0.02f * H;
        bone.parent = skull;
        bone.group = paired && R.symmetric ? (side == 0 ? BoneGroup::Left : BoneGroup::Right) :
                                             R.bones[skull].group;
        bone.face = true;
        R.bones.append(std::move(bone));
        head.face.append(std::move(f));
      }
    }
  }
}

void apply_face_weights(Object &ob,
                        const RigResult &rig,
                        const Span<int> vertex_shell,
                        const bool falloff)
{
  Mesh &mesh = *id_cast<Mesh *>(ob.data);
  const float4x4 object_to_world = ob.object_to_world();
  const Span<float3> positions = mesh.vert_positions();
  if (vertex_shell.size() != positions.size()) {
    return;
  }
  Array<float3> world(positions.size());
  for (const int i : positions.index_range()) {
    world[i] = math::transform_point(object_to_world, positions[i]);
  }
  /* The groups of deform bones of the rig: an eyeball leaves all of them for its eye bone. */
  Set<int> bone_groups;
  for (const BoneSpec &b : rig.bones) {
    if (!b.no_deform) {
      bone_groups.add(BKE_object_defgroup_name_index(&ob, b.name));
    }
  }
  bone_groups.remove(-1);
  auto group_of = [&](const std::string &name) {
    int group = BKE_object_defgroup_name_index(&ob, name);
    if (group < 0) {
      BKE_object_defgroup_add_name(&ob, name.c_str());
      group = BKE_object_defgroup_name_index(&ob, name);
    }
    bone_groups.add(group);
    return group;
  };

  bool changed = false;
  for (const RecognizedHead &head : rig.heads) {
    if (head.face.is_empty()) {
      continue;
    }
    Array<bool> eyeball(positions.size(), false);
    /* The eyeballs: whole shells inside the sphere. */
    for (const FaceFeature &feature : head.face) {
      if (!(feature.eyeball > 0.0f)) {
        continue;
      }
      Set<int> out, shells;
      for (const int i : positions.index_range()) {
        (math::distance(world[i], feature.from) <= feature.eyeball ? shells : out)
            .add(vertex_shell[i]);
      }
      shells.remove_if([&](const int s) { return out.contains(s); });
      if (shells.is_empty()) {
        continue;
      }
      const int group = group_of(feature.name);
      MutableSpan<MDeformVert> dverts = mesh.deform_verts_for_write();
      for (const int i : positions.index_range()) {
        if (!shells.contains(vertex_shell[i])) {
          continue;
        }
        MDeformVert &dvert = dverts[i];
        for (int k = dvert.totweight - 1; k >= 0; k--) {
          if (bone_groups.contains(dvert.dw[k].def_nr)) {
            BKE_defvert_remove_group(&dvert, &dvert.dw[k]);
          }
        }
        BKE_defvert_ensure_index(&dvert, group)->weight = 1.0f;
        eyeball[i] = true;
        changed = true;
      }
    }
    if (!falloff) {
      continue;
    }

    /* The nose, the brows and the eyes without a ball share the weight of the head bone near them.
     * The share is continuous over the surface and the sum of the weights stays: nothing tears. */
    const int skull = BKE_object_defgroup_name_index(&ob, head.prefix + "head");
    if (skull < 0) {
      continue;
    }
    Vector<const FaceFeature *> soft;
    for (const FaceFeature &feature : head.face) {
      if (feature.strength > 0.0f) {
        soft.append(&feature);
      }
    }
    if (soft.is_empty()) {
      continue;
    }
    /* Only the skin (the shell next to the mouth) and small shells that lie wholly near a feature
     * (eyebrows and lashes of their own) move: not glasses, hair or a hat. */
    int near_mouth = 0;
    for (const int i : positions.index_range()) {
      if (math::distance_squared(world[i], head.mouth_corner) <
          math::distance_squared(world[near_mouth], head.mouth_corner))
      {
        near_mouth = i;
      }
    }
    Set<int> far_shells;
    for (const int i : positions.index_range()) {
      const bool near = std::any_of(soft.begin(), soft.end(), [&](const FaceFeature *f) {
        return dist_to_segment(world[i], f->from, f->to) < 1.5f * f->outer;
      });
      if (!near) {
        far_shells.add(vertex_shell[i]);
      }
    }
    Vector<int> groups;
    for (const FaceFeature *feature : soft) {
      groups.append(group_of(feature->name));
    }
    MutableSpan<MDeformVert> dverts = mesh.deform_verts_for_write();
    Array<float> shares(soft.size());
    for (const int i : dverts.index_range()) {
      if (eyeball[i] ||
          (vertex_shell[i] != vertex_shell[near_mouth] && far_shells.contains(vertex_shell[i])))
      {
        continue;
      }
      float sum = 0.0f, most = 0.0f;
      for (const int k : soft.index_range()) {
        const FaceFeature &f = *soft[k];
        const float d = dist_to_segment(world[i], f.from, f.to);
        shares[k] = f.strength * (1.0f - ramp((d - f.inner) / (f.outer - f.inner)));
        sum += shares[k];
        most = std::max(most, shares[k]);
      }
      if (!(sum > 0.0f)) {
        continue;
      }
      MDeformVert &dvert = dverts[i];
      const MDeformWeight *held = BKE_defvert_find_index(&dvert, skull);
      const float total = held ? held->weight : 0.0f;
      if (!(total > 1e-4f)) {
        continue;
      }
      /* Where two features meet they divide, together never more than the strongest. No other bone
       * is taken away for them, also where the vertex then has more than four: the neck lost its
       * share beside the nose while the next vertex kept it, a crease when the head turned. */
      const float scale = most / sum;
      for (const int k : soft.index_range()) {
        const float w = total * shares[k] * scale;
        if (w > 1e-4f) {
          BKE_defvert_ensure_index(&dvert, groups[k])->weight = w;
        }
      }
      BKE_defvert_ensure_index(&dvert, skull)->weight = total * (1.0f - most);
      changed = true;
    }
  }
  if (changed) {
    DEG_id_tag_update(&mesh.id, ID_RECALC_GEOMETRY);
  }
}

int eyes_holding(const RigResult &rig, const Span<float3> points, std::string &r_bone)
{
  Set<std::string> bones;
  for (const float3 &p : points) {
    bool held = false;
    for (const RecognizedHead &head : rig.heads) {
      for (const FaceFeature &feature : head.face) {
        if (!held && feature.eyeball > 0.0f && math::distance(p, feature.from) <= feature.eyeball)
        {
          held = true;
          bones.add(feature.name);
          r_bone = feature.name;
        }
      }
    }
    if (!held) {
      return 0;
    }
  }
  return int(bones.size());
}

}  // namespace blender::ed::armature::from_mesh
