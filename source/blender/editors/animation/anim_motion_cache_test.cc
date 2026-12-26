/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: test and measurement operator of the motion cache. TEST BUILDS ONLY.
 *
 * It exists so headless test suites can drive the cache through the public API of
 * ED_anim_motion_cache.hh, and uses nothing else of the cache. It is compiled only with the CMake
 * option WITH_BFA_MOTION_VIEW_TESTS (see CMakeLists.txt), which must be off before the feature
 * goes to the main branch.
 */

#ifdef WITH_BFA_MOTION_VIEW_TESTS

#  include <cstdio>
#  include <cstdlib>
#  include <cstring>
#  include <string>

#  include "MEM_guardedalloc.h"

#  include "BLI_array.hh"
#  include "BLI_listbase.hh"
#  include "BLI_time.hh"
#  include "BLI_vector.hh"

#  include "DNA_modifier_types.h"
#  include "DNA_object_types.h"
#  include "DNA_scene_types.h"

#  include "BKE_context.hh"
#  include "BKE_main.hh"
#  include "BKE_report.hh"
#  include "BKE_scene.hh"

#  include "DEG_depsgraph.hh"
#  include "DEG_depsgraph_build.hh"
#  include "DEG_depsgraph_query.hh"

#  include "RNA_access.hh"
#  include "RNA_builder.hh"
#  include "RNA_define.hh"

#  include "WM_api.hh"
#  include "WM_types.hh"

#  include "ED_anim_motion_cache.hh"

#  include "anim_motion_cache_intern.hh"

namespace blender {
namespace {

using namespace ed::motion_cache;

static double now_ms()
{
  return BLI_time_now_seconds() * 1e3;
}

struct Json {
  std::string s;
  bool first = true;
  void sep()
  {
    if (!first) {
      s += ",";
    }
    first = false;
  }
  void raw(const char *key, const std::string &value)
  {
    sep();
    s += "\"" + std::string(key) + "\":" + value;
  }
  void num(const char *key, const double v)
  {
    char b[64];
    snprintf(b, sizeof(b), "%.4f", v);
    raw(key, b);
  }
  void integer(const char *key, const int64_t v)
  {
    raw(key, std::to_string(v));
  }
  void boolean(const char *key, const bool v)
  {
    raw(key, v ? "true" : "false");
  }
  void str(const char *key, const std::string &v)
  {
    std::string e;
    for (const char ch : v) {
      if (ch == '"' || ch == '\\') {
        e += '\\';
      }
      e += ch;
    }
    raw(key, "\"" + e + "\"");
  }
  std::string done() const
  {
    return "{" + s + "}";
  }
};

enum {
  ACT_BUILD = 0,
  ACT_FILL = 1,
  ACT_INVALIDATE = 2,
  ACT_STATS = 3,
  ACT_DUMP = 4,
  ACT_FREE = 5,
  ACT_SYNC = 6,
  ACT_FILL_ALL = 7,
  ACT_ADVANCE = 8,
  ACT_CHANGES = 9,
  ACT_SETUP = 10,
  ACT_HOLD = 11,
  ACT_MARK_OCEAN_BAKED = 12,
};

static const EnumPropertyItem action_items[] = {
    {ACT_BUILD, "BUILD", 0, "Build", "Create the cache and build the private graph of the level"},
    {ACT_FILL,
     "FILL",
     0,
     "Fill",
     "Fill missing frames, nearest to the center first, within the budget"},
    {ACT_FILL_ALL, "FILL_ALL", 0, "Fill All", "Fill every missing frame of the range (no budget)"},
    {ACT_INVALIDATE, "INVALIDATE", 0, "Invalidate", "Drop frames (range or all)"},
    {ACT_STATS, "STATS", 0, "Stats", "Report the state of the cache (runs a sync first)"},
    {ACT_DUMP, "DUMP", 0, "Dump", "Write one frame (bones, meshes) as binary files"},
    {ACT_FREE, "FREE", 0, "Free", "Free this cache, or all caches"},
    {ACT_SYNC, "SYNC", 0, "Sync", "Consume update tags and invalidate"},
    {ACT_ADVANCE, "ADVANCE", 0, "Advance", "advance_all() for the budget (all caches)"},
    {ACT_CHANGES, "CHANGES", 0, "Changes", "changes_since(since_revision)"},
    {ACT_SETUP, "SETUP", 0, "Setup", "Only apply the settings (range, wanted, budget, ...)"},
    {ACT_HOLD,
     "HOLD",
     0,
     "Hold",
     "Self test: keep a frame block, invalidate all and refill, check the held block is intact"},
    {ACT_MARK_OCEAN_BAKED,
     "MARK_OCEAN_BAKED",
     0,
     "Mark Ocean Baked",
     "Test setup: mark the ocean modifiers of the subject as baked, which in background mode the "
     "bake job never does"},
};

static const EnumPropertyItem level_items[] = {
    {int(Level::Poses), "POSES", 0, "Poses", "Armature only graph"},
    {int(Level::PosesAndMeshes),
     "MESHES",
     0,
     "Poses and Meshes",
     "Graph with the deformed meshes"},
};

static void write_json(const std::string &filepath, const std::string &text)
{
  if (filepath.empty()) {
    printf("MOTIONCACHE %s\n", text.c_str());
    fflush(stdout);
  }
  if (!filepath.empty()) {
    if (FILE *f = fopen(filepath.c_str(), "wb")) {
      fwrite(text.data(), 1, text.size(), f);
      fclose(f);
    }
  }
}

static std::string ranges_of(const Handle h, const Level level, const int a, const int b)
{
  std::string out = "[";
  int start = INT32_MIN;
  int prev = INT32_MIN;
  bool first = true;
  auto flush = [&]() {
    if (start == INT32_MIN) {
      return;
    }
    if (!first) {
      out += ",";
    }
    first = false;
    out += "[" + std::to_string(start) + "," + std::to_string(prev) + "]";
  };
  for (int f = a; f <= b; f++) {
    if (frame_ready(h, level, f)) {
      if (start == INT32_MIN) {
        start = f;
      }
      else if (f != prev + 1) {
        flush();
        start = f;
      }
      prev = f;
    }
  }
  flush();
  return out + "]";
}

static void sync_json(Json &j, const SyncReport &r)
{
  j.boolean("sync_dead", r.dead);
  j.boolean("sync_deferred", r.deferred);
  j.boolean("sync_rebuilt", r.rebuilt);
  j.boolean("sync_kept_after_rebuild", r.kept_after_rebuild);
  j.boolean("sync_all_frames", r.all_frames);
  j.boolean("sync_all_meshes", r.all_meshes);
  j.boolean("sync_inputs_unchanged", r.inputs_unchanged);
  j.integer("sync_ranged_frames", r.ranged_frames);
  j.str("sync_detail", r.detail);
}

static void stats_json(Json &j, const Handle h, const Level)
{
  const Stats st = stats(h);
  int a, b;
  get_range(h, a, b);
  j.integer("range_start", a);
  j.integer("range_end", b);
  j.integer("frames_cached", st.frames_cached);
  j.integer("pose_frames", st.pose_frames);
  j.integer("mesh_frames", st.mesh_frames);
  j.integer("cached_bytes", st.pose_bytes + st.mesh_bytes);
  j.integer("pose_bytes", st.pose_bytes);
  j.integer("mesh_bytes", st.mesh_bytes);
  j.integer("topology_bytes", st.topology_bytes);
  j.integer("topologies_alive", st.topologies_alive);
  j.integer("topologies_created", st.topologies_created);
  {
    std::string pl = "[", ml = "[";
    const Vector<int> pf = cached_frames(h, Level::Poses);
    const Vector<int> mf = cached_frames(h, Level::PosesAndMeshes);
    for (const int64_t i : pf.index_range()) {
      pl += (i ? "," : "") + std::to_string(pf[i]);
    }
    for (const int64_t i : mf.index_range()) {
      ml += (i ? "," : "") + std::to_string(mf[i]);
    }
    j.raw("pose_frame_list", pl + "]");
    j.raw("mesh_frame_list", ml + "]");
  }
  j.raw("valid_poses", ranges_of(h, Level::Poses, a, b));
  j.raw("valid_meshes", ranges_of(h, Level::PosesAndMeshes, a, b));
  j.integer("bones", st.bone_count);
  j.integer("mesh_targets", st.mesh_target_count);
  j.integer("caches_total", st.caches_total);
  j.integer("subdiv_cap", st.subdiv_cap);
  j.integer("revision", int64_t(st.revision));
  for (int i = 0; i < 2; i++) {
    const std::string p = "slot" + std::to_string(i) + "_";
    j.boolean((p + "alive").c_str(), st.slot_alive[i]);
    j.integer((p + "builds").c_str(), st.slot_builds[i]);
    j.integer((p + "rebuilds").c_str(), st.slot_rebuilds[i]);
    j.num((p + "last_build_ms").c_str(), st.slot_build_ms[i]);
    j.num((p + "ema_frame_ms").c_str(), st.ema_frame_ms[i]);
    if (st.slot_alive[i]) {
      j.boolean((p + "relations_need_update").c_str(), st.slot_relations_need_update[i]);
      j.integer((p + "update_count").c_str(), st.slot_update_count[i]);
      j.boolean((p + "active").c_str(), st.slot_active[i]);
    }
  }
  j.integer("syncs", st.syncs);
  j.integer("invalidations_all", st.invalidations_all);
  j.integer("invalidations_ranged", st.invalidations_ranged);
  j.integer("invalidations_meshes", st.invalidations_meshes);
  j.integer("cap_reapplied", st.cap_reapplied);
  j.integer("scene_frame_reevals", st.scene_frame_reevals);
  j.boolean("cacheable", is_cacheable(h));
  {
    static const char *reasons[] = {"cloth",
                                    "soft_body",
                                    "particles",
                                    "rigid_body",
                                    "fluid",
                                    "dynamic_paint",
                                    "ocean_cache",
                                    "point_cache",
                                    "build_modifier",
                                    "scene_time",
                                    "simulation_nodes",
                                    "ik_simulation"};
    std::string list = "[";
    const Vector<Exclusion> excluded = exclusions(h);
    for (const int64_t i : excluded.index_range()) {
      list += (i ? "," : "") + std::string("[\"") + excluded[i].object + "\",\"" +
              reasons[int(excluded[i].reason)] + "\",\"" + excluded[i].cause + "\"" +
              (excluded[i].through_scene ? ",\"through_scene\"]" : "]");
    }
    j.raw("exclusions", list + "]");
  }
  j.num("inspect_ms", st.inspect_ms);
  j.integer("inspections", st.inspections);
  j.integer("inputs_compares", st.inputs_compares);
  j.integer("inputs_unchanged", st.inputs_unchanged);
  j.integer("inputs_changed", st.inputs_changed);
  j.integer("rebuilds_kept", st.rebuilds_kept);
  j.integer("rebuilds_dropped", st.rebuilds_dropped);
  j.num("weight_capture_ms", st.weight_capture_ms);
  j.integer("weight_captures", st.weight_captures);
  j.boolean("graph_has_nla", st.graph_has_nla);
  j.integer("mesh_budget_bytes", st.mesh_budget_bytes);
  j.boolean("capture_weights", st.capture_weights);
  j.num("mem_in_use_mib", double(MEM_get_memory_in_use()) / (1024.0 * 1024.0));
}

static void dump_frame(const Handle h, const int frame, const std::string &prefix, Json &j)
{
  const FrameData fd = frame_data(h, frame);
  j.boolean("dump_has_frame", fd.poses != nullptr);
  j.boolean("dump_has_meshes", fd.meshes != nullptr);
  if (!fd.poses) {
    return;
  }
  auto write = [&](const std::string &suffix, const void *data, const size_t size) {
    if (FILE *f = fopen((prefix + suffix).c_str(), "wb")) {
      fwrite(data, 1, size, f);
      fclose(f);
    }
  };
  j.integer("dump_pose_version", int64_t(fd.poses->version));
  write(".object.bin", &fd.poses->object_to_world, sizeof(float4x4));
  if (!fd.poses->heads.is_empty()) {
    write(".heads.bin", fd.poses->heads.data(), fd.poses->heads.size() * sizeof(float3));
    write(".tails.bin", fd.poses->tails.data(), fd.poses->tails.size() * sizeof(float3));
    write(
        ".posemat.bin", fd.poses->pose_mats.data(), fd.poses->pose_mats.size() * sizeof(float4x4));
  }
  const Vector<std::string> names = bone_names(h);
  std::string bones = "[";
  for (const int64_t i : names.index_range()) {
    bones += (i ? ",\"" : "\"") + names[i] + "\"";
  }
  j.raw("bone_names", bones + "]");
  if (!fd.meshes) {
    return;
  }
  j.integer("dump_mesh_version", int64_t(fd.meshes->version));
  j.integer("dump_mesh_bytes", int64_t(fd.meshes->bytes));
  const Vector<std::string> tnames = mesh_target_names(h);
  std::string targets = "[", counts = "[", topo_ids = "[", bounds = "[", infl = "[";
  for (const int64_t i : fd.meshes->meshes.index_range()) {
    const MeshFrame &m = fd.meshes->meshes[i];
    write(".mesh" + std::to_string(i) + ".bin",
          m.positions.data(),
          m.positions.size() * sizeof(float3));
    write(".mesh" + std::to_string(i) + ".matrix.bin", &m.object_to_world, sizeof(float4x4));
    if (m.topology) {
      write(".mesh" + std::to_string(i) + ".tri.bin",
            m.topology->triangles.data(),
            m.topology->triangles.size() * sizeof(int3));
      if (!m.topology->influences.is_empty()) {
        /* Packed as 4 x uint16 then 4 x float per vertex. */
        Array<uint8_t> packed(m.topology->influences.size() * 24);
        for (const int64_t v : m.topology->influences.index_range()) {
          memcpy(packed.data() + v * 24, m.topology->influences[v].bone, 8);
          memcpy(packed.data() + v * 24 + 8, m.topology->influences[v].weight, 16);
        }
        write(".mesh" + std::to_string(i) + ".infl.bin", packed.data(), packed.size());
      }
    }
    const int sep = i ? 1 : 0;
    targets += (sep ? ",\"" : "\"") + tnames[i] + "\"";
    counts += (sep ? "," : "") + std::to_string(m.positions.size());
    topo_ids += (sep ? "," : "") + std::to_string(m.topology ? m.topology->id : 0);
    char bb[160];
    snprintf(bb,
             sizeof(bb),
             "%s[%.6f,%.6f,%.6f,%.6f,%.6f,%.6f]",
             sep ? "," : "",
             m.bounds_min.x,
             m.bounds_min.y,
             m.bounds_min.z,
             m.bounds_max.x,
             m.bounds_max.y,
             m.bounds_max.z);
    bounds += bb;
    infl += (sep ? "," : "") + std::to_string(m.topology ? m.topology->influences.size() : 0);
  }
  j.raw("mesh_targets_names", targets + "]");
  j.raw("mesh_vertex_counts", counts + "]");
  j.raw("mesh_topology_ids", topo_ids + "]");
  j.raw("mesh_bounds", bounds + "]");
  j.raw("mesh_influence_counts", infl + "]");
}

static bool parse_range(const std::string &text, int &r_a, int &r_b)
{
  if (text == "all" || text.empty()) {
    return false;
  }
  const char *p = text.c_str();
  char *end = nullptr;
  r_a = int(strtol(p, &end, 10));
  r_b = r_a;
  if (end && *end == '-') {
    r_b = int(strtol(end + 1, nullptr, 10));
  }
  return true;
}

static Vector<int> parse_list(const std::string &text)
{
  Vector<int> out;
  const char *p = text.c_str();
  while (*p) {
    char *end = nullptr;
    const long v = strtol(p, &end, 10);
    if (end == p) {
      p++;
      continue;
    }
    out.append(int(v));
    p = end;
  }
  return out;
}

static wmOperatorStatus test_exec(bContext *C, wmOperator *op)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  ViewLayer *view_layer = CTX_data_view_layer(C);
  const int action = RNA_enum_get(op->ptr, "action");
  const Level level = Level(RNA_enum_get(op->ptr, "level"));
  const std::string obname = RNA_string_get(op->ptr, "object");
  const std::string filepath = RNA_string_get(op->ptr, "filepath");
  const std::string frames_text = RNA_string_get(op->ptr, "frames");
  const std::string wanted_text = RNA_string_get(op->ptr, "wanted");
  const int start = RNA_int_get(op->ptr, "start");
  const int end = RNA_int_get(op->ptr, "end");
  const int center = RNA_int_get(op->ptr, "center");
  const int frame = RNA_int_get(op->ptr, "frame");
  const double budget = double(RNA_float_get(op->ptr, "budget_ms"));
  const int cap = RNA_int_get(op->ptr, "subdiv_cap");
  const int mesh_budget_kib = RNA_int_get(op->ptr, "mesh_budget_kib");
  const int capture_weights = RNA_int_get(op->ptr, "capture_weights");
  const int since_revision = RNA_int_get(op->ptr, "since_revision");
  const bool meshes_only = RNA_boolean_get(op->ptr, "meshes_only");
  const bool neighbors = RNA_boolean_get(op->ptr, "neighbors");
  const bool set_range_opt = RNA_boolean_get(op->ptr, "set_range");
  const int handle_id = RNA_int_get(op->ptr, "handle");

  Json j;
  if (handle_id != 0) {
    /* A handle held by a "reader": no lookup by subject, nothing is created. */
    const Handle hh{uint64_t(handle_id)};
    const bool alive = is_alive(hh);
    j.boolean("handle_alive", alive);
    j.integer("handle", handle_id);
    j.integer("revision", int64_t(revision(hh)));
    if (action == ACT_CHANGES) {
      ChangeSet cs;
      j.boolean("changes_alive", changes_since(hh, uint64_t(since_revision), cs));
      j.boolean("changes_everything", cs.everything);
    }
    const SyncReport r = sync(hh);
    j.boolean("sync_dead", r.dead);
    const FillResult fr = fill(hh, level, 0.0);
    j.integer("frames_filled", fr.frames_filled);
    j.boolean("frame_ready", frame_ready(hh, level, frame));
    j.boolean("frame_data_null", frame_data(hh, frame).poses == nullptr);
    j.integer("names", bone_names(hh).size());
    j.boolean("caches_total_ok", caches_num() >= 0);
    write_json(filepath, j.done());
    return OPERATOR_FINISHED;
  }
  Object *subject = nullptr;
  if (action == ACT_FREE && obname.empty()) {
    /* Free without a name frees every cache (the active object is not used here). */
  }
  else if (!obname.empty() && obname != "*") {
    for (Object &ob : bmain->objects) {
      if (obname == ob.id.name + 2) {
        subject = &ob;
      }
    }
  }
  else if (obname.empty()) {
    subject = CTX_data_active_object(C);
  }

  if (action == ACT_FREE) {
    const int64_t before = caches_num();
    if (subject) {
      free_cache(find(bmain, scene, view_layer, subject));
    }
    else {
      free_all();
    }
    j.integer("caches_before", before);
    j.integer("caches_after", caches_num());
    write_json(filepath, j.done());
    return OPERATOR_FINISHED;
  }
  if (action == ACT_ADVANCE) {
    const AdvanceResult r = advance_all(budget);
    j.num("used_ms", r.used_ms);
    j.integer("frames_filled", r.frames_filled);
    j.integer("caches_visited", r.caches_visited);
    j.integer("caches_purged", r.caches_purged);
    j.boolean("work_left", r.work_left);
    j.integer("caches_total", caches_num());
    write_json(filepath, j.done());
    return OPERATOR_FINISHED;
  }
  if (action == ACT_MARK_OCEAN_BAKED && subject) {
    for (ModifierData &md : subject->modifiers) {
      if (md.type == eModifierType_Ocean) {
        reinterpret_cast<OceanModifierData &>(md).cached = true;
        DEG_id_tag_update(&subject->id, ID_RECALC_GEOMETRY);
      }
    }
    write_json(filepath, j.done());
    return OPERATOR_FINISHED;
  }
  if (action == ACT_STATS && !subject) {
    j.integer("caches_total", caches_num());
    write_json(filepath, j.done());
    return OPERATOR_FINISHED;
  }
  if (!subject) {
    BKE_report(op->reports, RPT_ERROR, "Needs a subject object");
    return OPERATOR_CANCELLED;
  }

  Handle h = find(bmain, scene, view_layer, subject);
  if (h.is_null()) {
    h = ensure(bmain, scene, view_layer, subject);
  }
  if (set_range_opt) {
    set_range(h, start, end);
  }
  if (center != -100001) {
    set_center(h, center);
  }
  if (cap != -2) {
    set_mesh_subdiv_cap(h, cap);
  }
  if (mesh_budget_kib >= 0) {
    set_mesh_budget(h, int64_t(mesh_budget_kib) * 1024);
  }
  if (const int normals = RNA_int_get(op->ptr, "normals"); normals >= 0) {
    set_mesh_normals(h, normals != 0);
  }
  if (capture_weights >= 0) {
    set_capture_weights(h, capture_weights != 0);
  }
  if (!wanted_text.empty()) {
    if (wanted_text == "none") {
      clear_wanted_meshes(h);
    }
    else {
      set_wanted_meshes(h, parse_list(wanted_text), neighbors);
    }
  }

  /* Memory and main graph bookkeeping around the action, for the side-effect tests. */
  Depsgraph *main_graph = BKE_scene_get_depsgraph(scene, view_layer);
  const int64_t main_count0 = main_graph ? int64_t(DEG_get_update_count(main_graph)) : -1;
  const bool main_rel0 = main_graph ? DEG_relations_need_update(main_graph) : false;
  const int frame0 = scene->r.cfra;
  const size_t mem0 = MEM_get_memory_in_use();

  switch (action) {
    case ACT_BUILD: {
      const SyncReport r = sync(h);
      const double t0 = now_ms();
      const double ms = build(h, level);
      j.num("build_ms", ms);
      j.num("total_ms", now_ms() - t0);
      sync_json(j, r);
      break;
    }
    case ACT_FILL:
    case ACT_FILL_ALL: {
      const FillResult r = fill(h, level, action == ACT_FILL_ALL ? 0.0 : budget);
      j.integer("frames_filled", r.frames_filled);
      j.integer("frames_missing", r.frames_missing);
      j.boolean("rebuilt", r.rebuilt);
      j.num("total_ms", r.total_ms);
      j.num("build_ms", r.build_ms);
      j.num("worst_frame_ms", r.worst_frame_ms);
      j.num("sync_ms", r.sync_ms);
      j.num("eval_ms", r.eval_ms);
      j.num("extract_ms", r.extract_ms);
      j.num("store_ms", r.store_ms);
      j.integer("skipped_for_budget", r.skipped_for_budget);
      j.boolean("forced_progress", r.forced_progress);
      j.boolean("not_cacheable", r.not_cacheable);
      j.boolean("deferred", r.deferred);
      j.integer("mesh_frames_evicted", r.mesh_frames_evicted);
      j.integer("mesh_frames_refused", r.mesh_frames_refused);
      j.boolean("budget_too_small", r.budget_too_small);
      sync_json(j, r.sync);
      break;
    }
    case ACT_SYNC: {
      const double ts = now_ms();
      sync_json(j, sync(h));
      j.num("sync_ms", now_ms() - ts);
      break;
    }
    case ACT_INVALIDATE: {
      int a, b;
      if (parse_range(frames_text, a, b)) {
        invalidate_frames(h, a, b, meshes_only);
      }
      else {
        invalidate_all(h);
      }
      break;
    }
    case ACT_STATS: {
      sync_json(j, sync(h));
      break;
    }
    case ACT_DUMP: {
      dump_frame(h, frame, filepath, j);
      break;
    }
    case ACT_HOLD: {
      /* Immutable shared blocks: a reader's copy survives invalidation and refilling. */
      const FrameData held = frame_data(h, frame);
      j.boolean("hold_had_frame", held.poses != nullptr);
      if (held.poses) {
        const uint64_t version = held.poses->version;
        const int64_t uses = held.poses.use_count();
        const float4x4 mat0 = held.poses->object_to_world;
        const float3 head0 = held.poses->heads.is_empty() ? float3(0) : held.poses->heads[0];
        invalidate_all(h);
        j.boolean("hold_frame_gone_after_invalidate", !frame_ready(h, Level::Poses, frame));
        fill(h, Level::Poses, 0.0);
        const FrameData fresh = frame_data(h, frame);
        j.boolean("hold_block_intact",
                  held.poses->version == version && held.poses->object_to_world == mat0 &&
                      (held.poses->heads.is_empty() || held.poses->heads[0] == head0));
        j.boolean("hold_new_block_is_new", fresh.poses && fresh.poses.get() != held.poses.get());
        j.boolean("hold_new_version_differs", fresh.poses && fresh.poses->version != version);
        j.integer("hold_use_count_before", uses);
        j.integer("hold_use_count_after", held.poses.use_count());
      }
      break;
    }
    case ACT_CHANGES: {
      ChangeSet cs;
      const bool alive = changes_since(h, uint64_t(since_revision), cs);
      j.boolean("changes_alive", alive);
      j.integer("changes_revision", int64_t(cs.revision));
      j.boolean("changes_everything", cs.everything);
      j.boolean("changes_layout", cs.layout_changed);
      std::string spans = "[";
      for (const int64_t i : cs.spans.index_range()) {
        spans += (i ? "," : "") + std::string("[") + std::to_string(cs.spans[i].x) + "," +
                 std::to_string(cs.spans[i].y) + "]";
      }
      j.raw("changes_spans", spans + "]");
      break;
    }
    default:
      break;
  }
  stats_json(j, h, level);
  j.boolean("handle_alive", is_alive(h));
  j.integer("handle", int64_t(h.id));
  j.num("mem_delta_mib", (double(MEM_get_memory_in_use()) - double(mem0)) / (1024.0 * 1024.0));
  j.boolean("scene_frame_unchanged", scene->r.cfra == frame0);
  j.integer("main_update_count_delta",
            main_graph ? int64_t(DEG_get_update_count(main_graph)) - main_count0 : -1);
  j.boolean("main_relations_need_update_before", main_rel0);
  j.boolean("main_relations_need_update_after",
            main_graph ? DEG_relations_need_update(main_graph) : false);
  write_json(action == ACT_DUMP ? filepath + ".json" : filepath, j.done());
  return OPERATOR_FINISHED;
}

}  // namespace

void ANIM_OT_bfa_motion_cache_test(wmOperatorType *ot)
{
  ot->name = "Motion Cache Test";
  ot->idname = "ANIM_OT_bfa_motion_cache_test";
  ot->description =
      "Test builds only: build, fill, invalidate and measure the motion cache of a subject";
  ot->exec = test_exec;
  ot->flag = OPTYPE_INTERNAL;

  rna::StructBuilder srna = ot->srna;
  srna.add_enum("action").label("Action").items(action_items).default_value(ACT_STATS);
  srna.add_enum("level").label("Level").items(level_items).default_value(int(Level::Poses));
  srna.add_string("object")
      .label("Subject")
      .description("Object name (default: active object)")
      .maxlength(64);
  srna.add_string("filepath", PROP_FILEPATH)
      .label("Result File")
      .description("JSON result file")
      .maxlength(1024);
  srna.add_string("frames")
      .label("Frames")
      .description("INVALIDATE: 'a-b' or 'all'")
      .maxlength(64)
      .default_value("all");
  srna.add_string("wanted")
      .label("Wanted Mesh Frames")
      .description("Comma separated frames, 'none' to go back to the range, empty: leave as is")
      .maxlength(4096);
  srna.add_int("start")
      .label("Start")
      .description("Range start (with Set Range)")
      .range(-100000, 100000)
      .default_value(1);
  srna.add_int("end")
      .label("End")
      .description("Range end (with Set Range)")
      .range(-100000, 100000)
      .default_value(250);
  srna.add_bool("set_range")
      .label("Set Range")
      .description("Apply Start and End to the cache")
      .default_value(false);
  srna.add_int("center")
      .label("Center")
      .description("Fill nearest to this frame first (-100001: leave as is)")
      .range(-100001, 100000)
      .default_value(-100001);
  srna.add_int("frame")
      .label("Frame")
      .description("DUMP: the frame to write")
      .range(-100000, 100000)
      .default_value(1);
  srna.add_float("budget_ms")
      .label("Budget")
      .description("FILL, ADVANCE: time budget in ms")
      .range(0.0f, 1e6f)
      .default_value(0.0f);
  srna.add_int("subdiv_cap")
      .label("Subdivision Cap")
      .description("-1: none, -2: leave as is")
      .range(-2, 10)
      .default_value(-2);
  srna.add_int("mesh_budget_kib")
      .label("Mesh Budget")
      .description("Memory budget of the mesh frames in KiB (0: unlimited, -1: leave as is)")
      .range(-1, 100000000)
      .default_value(-1);
  srna.add_int("capture_weights")
      .label("Capture Weights")
      .description("-1: leave as is, 0: off, 1: on")
      .range(-1, 1)
      .default_value(-1);
  srna.add_int("since_revision")
      .label("Since Revision")
      .description("CHANGES: the revision the reader knows")
      .range(0, 2000000000)
      .default_value(0);
  srna.add_int("handle")
      .label("Handle")
      .description("Use this handle (a reader that kept it) instead of the subject, 0: by subject")
      .range(0, 2000000000)
      .default_value(0);
  srna.add_int("normals")
      .label("Normals")
      .description("0: cache meshes without normals, 1: with them, -1: leave as is")
      .range(-1, 1)
      .default_value(-1);
  srna.add_bool("meshes_only")
      .label("Meshes Only")
      .description("INVALIDATE: keep the poses")
      .default_value(false);
  srna.add_bool("neighbors")
      .label("Pose Neighbours")
      .description("With Wanted: also fill the pose frames f-1 and f+1")
      .default_value(false);
}

}  // namespace blender

#endif /* WITH_BFA_MOTION_VIEW_TESTS */
