// Replays recorded solver instances (.nsd) through the C++ port; compares with the recorded Python result; times the solve.
// usage: replay <file.nsd> <out.csv> [passes=5] [float=0] [timing=1]
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <iostream>
#include <algorithm>
#include "nsd.hpp"
#include "puppet_solver_fastg.hpp"

using namespace puppet;

template <class T>
struct Loaded {
  Skel<T> S;
  Cfg<T> cfg;
  Call<T> call;
};

template <class T>
Skel<T> load_skel(const nsd::Rec &r, const nsd::Rec &c) {
  using V3 = typename Types<T>::V3; using M3 = typename Types<T>::M3;
  Skel<T> S;
  const int N = (int)r.i("N");
  S.N = N;
  S.parent.resize(N); S.Q.resize(N); S.off.resize(N); S.P0.resize(N); S.hax.resize(N); S.lo.resize(N); S.hi.resize(N); S.hlo.resize(N); S.hhi.resize(N); S.rest_len.resize(N);
  S.is_hinge.resize(N); S.kind_ball.resize(N); S.is_end.resize(N); S.dof_mask.resize(N);
  for (int i = 0; i < N; i++) {
    S.parent[i] = (int)r.get("parent").i[i];
    for (int a = 0; a < 3; a++) {
      S.P0[i][a] = (T)r.fp("P0")[3 * i + a]; S.hax[i][a] = (T)r.fp("hinge_axis_loc")[3 * i + a]; S.lo[i][a] = (T)r.fp("lo")[3 * i + a]; S.hi[i][a] = (T)r.fp("hi")[3 * i + a];
      S.off[i][a] = (T)c.fp("off")[3 * i + a];
      for (int b = 0; b < 3; b++) S.Q[i](a, b) = (T)r.fp("Q")[9 * i + 3 * a + b];
    }
    S.hlo[i] = (T)r.fp("hlo")[i]; S.hhi[i] = (T)r.fp("hhi")[i]; S.rest_len[i] = (T)c.fp("rest_len")[i];
    int k = (int)r.get("kind").i[i];
    S.kind_ball[i] = k == 0; S.is_hinge[i] = k == 1; S.is_end[i] = k == 3; S.dof_mask[i] = (k == 0 || k == 1);
    if (S.dof_mask[i]) S.dof_joints.push_back(i);
  }
  S.anc.assign((size_t)N * N, 0);
  for (size_t i = 0; i < (size_t)N * N; i++) S.anc[i] = r.get("anc").u[i];
  std::vector<int> depth(N, 0);
  int maxd = 0;
  for (int i = 1; i < N; i++) { depth[i] = depth[S.parent[i]] + 1; maxd = std::max(maxd, depth[i]); }
  S.levels.assign(maxd + 1, {});
  for (int i = 0; i < N; i++) S.levels[depth[i]].push_back(i);
  const int nr = (int)r.len("rules_j");
  S.rule_of.assign(N, -1);
  for (int q = 0; q < nr; q++) {
    Rule<T> ru; ru.j = (int)r.get("rules_j").i[q];
    for (int a = 0; a < 3; a++) {
      ru.lo[a] = (T)r.fp("rules_lo")[3 * q + a]; ru.hi[a] = (T)r.fp("rules_hi")[3 * q + a]; ru.act[a] = (T)r.get("rules_act").u[3 * q + a];
      for (int b = 0; b < 3; b++) ru.A(a, b) = (T)r.fp("rules_A")[9 * q + 3 * a + b];
    }
    S.rule_of[ru.j] = q;
    S.rules.push_back(ru);
  }
  return S;
}

template <class T>
void load_cfg(Cfg<T> &g, const nsd::Rec &c, int N) {
  auto f = [&](const char *n) { return (T)c.f(std::string("s.") + n); };
  auto b = [&](const char *n) { return c.b(std::string("s.") + n); };
  g.w_pin = f("w_pin"); g.w_drag = f("w_drag"); g.orient_w = f("orient_w"); g.mu = f("mu"); g.lam_min = f("lam_min"); g.lam_max = f("lam_max"); g.drag_clamp = f("drag_clamp");
  g.hold_w = f("hold_w"); g.share_w = f("share_w"); g.swivel_w = f("swivel_w"); g.root_w = f("root_w"); g.limit_w = f("limit_w"); g.limit_w_hinge = f("limit_w_hinge");
  g.max_iter = (int)c.f("s.max_iter");
  g.prior_press = b("prior_press"); g.orient_ref_press = b("orient_ref_press"); g.hinge_prior = b("hinge_prior"); g.use_rules = b("use_rules"); g.use_stiff = b("use_stiff");
  g.hold_dragged = b("hold_dragged"); g.hold_when_dragged = b("hold_when_dragged"); g.hold_when_pinned = b("hold_when_pinned"); g.use_share = b("use_share"); g.use_swivel = b("use_swivel");
  g.swivel_constrained_only = b("swivel_constrained_only"); g.soft = b("soft"); g.cost_clamped = b("cost_clamped");
  g.lim_mode = (int)c.f("s.lim_mode");
  g.has_pos_spring = b("has_pos_spring");
  g.pos_spring.resize(N); g.k_all.resize(N); g.kcol.resize(c.len("s.kcol")); g.twist_k.resize(N);
  for (int i = 0; i < N; i++) { g.pos_spring[i] = (T)c.fp("s.pos_spring")[i]; g.k_all[i] = (T)c.fp("s.k_all")[i]; g.twist_k[i] = (T)c.fp("s.twist_k")[i]; }
  for (size_t i = 0; i < c.len("s.kcol"); i++) g.kcol[i] = (T)c.fp("s.kcol")[i];
  g.orient_joints.clear(); g.hold_joints.clear(); g.tw_joints.clear(); g.share_groups.clear(); g.swivel_chains.clear();
  for (auto v : c.get("s.orient_joints").i) g.orient_joints.push_back((int)v);
  for (auto v : c.get("s.hold_joints").i) g.hold_joints.push_back((int)v);
  for (auto v : c.get("s.tw_joints").i) g.tw_joints.push_back((int)v);
  const auto &off = c.get("s.share_groups_off").i; const auto &flat = c.get("s.share_groups_flat").i;
  for (size_t k = 0; k + 1 < off.size(); k++) { std::vector<int> gg; for (int64_t q = off[k]; q < off[k + 1]; q++) gg.push_back((int)flat[q]); g.share_groups.push_back(gg); }
  const auto &sc = c.get("s.swivel_chains").i;
  for (size_t k = 0; k + 2 < sc.size() + 0; k += 3) g.swivel_chains.push_back({(int)sc[k], (int)sc[k + 1], (int)sc[k + 2]});
}

template <class T>
void load_call(Call<T> &k, const nsd::Rec &c, int N) {
  using V3 = typename Types<T>::V3; using M3 = typename Types<T>::M3;
  auto v3 = [&](const char *n, size_t i) { V3 v; for (int a = 0; a < 3; a++) v[a] = (T)c.fp(n)[3 * i + a]; return v; };
  auto m3 = [&](const char *n, size_t i) { M3 m; for (int a = 0; a < 3; a++) for (int b = 0; b < 3; b++) m(a, b) = (T)c.fp(n)[9 * i + 3 * a + b]; return m; };
  k.root = v3("root", 0);
  k.rv.resize(N); k.ref.rv.resize(N); k.ref.P.resize(N); k.ref.W.resize(N);
  for (int i = 0; i < N; i++) { k.rv[i] = v3("rv", i); k.ref.rv[i] = v3("ref_rv", i); k.ref.P[i] = v3("ref_P", i); k.ref.W[i] = m3("ref_W", i); }
  k.pins.clear();
  int np = (int)c.i("n_pins");
  for (int i = 0; i < np; i++) {
    typename Call<T>::Pin p; p.j = (int)c.get("pins_j").i[i]; p.xyz = v3("pins_xyz", i); p.hasc = c.get("pins_hasc").u[i] != 0; p.c = (int)c.fp("pins_c")[2 * i]; p.t = (T)c.fp("pins_c")[2 * i + 1];
    k.pins.push_back(p);
  }
  k.has_drag = c.b("has_drag");
  if (k.has_drag) { k.drag_j = (int)c.i("drag_j"); k.drag_xyz = v3("drag_xyz", 0); k.has_grab = c.b("has_grab"); if (k.has_grab) k.grab = v3("drag_grab", 0); }
  k.pin_rot.clear(); for (auto v : c.get("pin_rot").i) k.pin_rot.push_back((int)v);
  k.prw_j.clear(); k.prw_W.clear();
  for (size_t i = 0; i < c.len("prw_j"); i++) { k.prw_j.push_back((int)c.get("prw_j").i[i]); k.prw_W.push_back(m3("prw_W", i)); }
  k.frozen.clear(); for (auto v : c.get("frozen").i) k.frozen.push_back((int)v);
  k.frozen_root = c.b("frozen_root"); k.carry = c.b("carry");
  k.has_tol = c.b("has_tol"); k.tol = (T)c.f("tol"); k.has_lam0 = c.b("has_lam0"); k.lam0 = (T)c.f("lam0"); k.has_max_iter = c.b("has_max_iter"); k.max_iter_arg = (int)c.i("max_iter_arg");
  if (c.b("deadline_given") && c.b("o.deadline_hit")) { k.has_max_iter = true; k.max_iter_arg = (int)c.i("o.iters"); }
  k.has_stop_rel = c.b("has_stop_rel"); k.stop_rel = (T)c.f("stop_rel"); k.has_dcost = c.b("has_dcost"); k.dcost = (T)c.f("dcost");
  k.has_kscale = c.b("has_kscale"); k.kscale.resize(N); for (int i = 0; i < N; i++) k.kscale[i] = (T)c.fp("kscale")[i];
  k.root_k = (T)c.f("root_k"); k.no_share = c.b("no_share"); k.chest_free = c.b("chest_free");
  k.has_bend_k = c.b("has_bend_k"); k.bend_k.resize(N); for (int i = 0; i < N; i++) k.bend_k[i] = (T)c.fp("bend_k")[i];
  k.fc_j.clear(); k.fc_c.clear();
  for (size_t i = 0; i < c.len("fc_j"); i++) { k.fc_j.push_back((int)c.get("fc_j").i[i]); k.fc_c.push_back((int)c.get("fc_c").i[i]); }
  k.carry_mode = (int)c.i("carry_mode");
  k.arm_roots.clear(); for (auto v : c.get("arm_roots").i) k.arm_roots.push_back((int)v);
  k.soft_pins.clear();
  for (size_t i = 0; i < c.len("sp_j"); i++) {
    typename Call<T>::SPin p; p.j = (int)c.get("sp_j").i[i]; p.pt = v3("sp_pt", i); p.hasc = c.get("sp_hasc").u[i] != 0; p.c = (int)c.fp("sp_c")[2 * i]; p.t = (T)c.fp("sp_c")[2 * i + 1]; p.s = (T)c.fp("sp_s")[i];
    k.soft_pins.push_back(p);
  }
  k.soft_rot.clear();
  for (size_t i = 0; i < c.len("sr_j"); i++) { typename Call<T>::SRot p; p.j = (int)c.get("sr_j").i[i]; p.W = m3("sr_W", i); p.s = (T)c.fp("sr_s")[i]; k.soft_rot.push_back(p); }
}

template <class T>
void load_globals(Globals<T> &g, const nsd::Rec &h) {
  g.NPASS = (int)h.f("g.NPASS"); g.STOP_KEEP = h.b("g.STOP_KEEP"); g.STOP_ABS = h.f("g.STOP_ABS"); g.EXPAND = h.b("g.EXPAND"); g.STOP_ROW_W = h.f("g.STOP_ROW_W");
  g.HOLD_SKIP_SHARED = h.b("g.HOLD_SKIP_SHARED"); g.HOLD_DRAGGED_W = h.f("g.HOLD_DRAGGED_W"); g.SHARED_DRAG = (int)h.f("g.SHARED_DRAG"); g.CHEST_HOLD_W = h.f("g.CHEST_HOLD_W");
  g.CHEST_SHARE = h.b("g.CHEST_SHARE"); g.STOP_REL = h.f("g.STOP_REL"); g.DCOST_TOL = h.f("g.DCOST_TOL"); g.SW_SKIP_PINNED = (int)h.f("g.SW_SKIP_PINNED");
  if (g.EXPAND) throw std::runtime_error("unsupported: EXPAND");
}

static double now_us() { return std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

template <class T>
int run(const char *path, const char *outcsv, int passes, bool timing) {
  auto recs = nsd::read_all(path);
  Globals<T> glob;
  double K = 1.0;
  std::map<int, nsd::Rec *> skels;
  std::vector<nsd::Rec *> calls;
  for (auto &r : recs) {
    if (r.kind == 0) { load_globals(glob, r); K = r.f("K"); }
    else if (r.kind == 1) skels[(int)r.i("sid")] = &r;
    else calls.push_back(&r);
  }
  const size_t nc = calls.size();
  std::vector<std::vector<double>> tus(nc);
  FILE *fo = fopen(outcsv, "w");
  fprintf(fo, "idx,N,ndof,iters_py,iters_cpp,rej_py,rej_cpp,as_py,as_cpp,max_pos_mm,max_rot_deg,max_rv,d_root_mm,cost_py,cost_cpp,py_solve_us,cpp_us_median,cpp_us_min,status\n");
  int nbad = 0, nunsup = 0, nfail = 0;
  // load everything first (loading is not part of the timing)
  std::vector<std::unique_ptr<Loaded<T>>> L(nc);
  std::vector<std::string> status(nc, "ok");
  for (size_t q = 0; q < nc; q++) {
    const nsd::Rec &c = *calls[q];
    if (c.has("unsupported")) { status[q] = "unsupported"; nunsup++; continue; }
    try {
      auto ld = std::make_unique<Loaded<T>>();
      int sid = (int)c.i("sid"); const nsd::Rec &sk = *skels.at(sid);
      int N = (int)sk.i("N");
      ld->S = load_skel<T>(sk, c); load_cfg<T>(ld->cfg, c, N); load_call<T>(ld->call, c, N);
      L[q] = std::move(ld);
    } catch (std::exception &e) { status[q] = std::string("load: ") + e.what(); nunsup++; }
  }
  std::vector<Result<T>> res(nc);
  for (int pass = 0; pass < (timing ? passes : 1); pass++) {
    for (size_t q = 0; q < nc; q++) {
      if (!L[q]) continue;
      Solver<T> sv(L[q]->S, L[q]->cfg, glob);
      double t0 = now_us();
      try { res[q] = sv.solve(L[q]->call); }
      catch (std::exception &e) { status[q] = std::string("solve: ") + e.what(); L[q].reset(); nfail++; continue; }
      double t1 = now_us();
      tus[q].push_back(t1 - t0);
    }
  }
  std::vector<double> mp, mr;
  for (size_t q = 0; q < nc; q++) {
    const nsd::Rec &c = *calls[q];
    if (!L[q]) { fprintf(fo, "%zu,0,0,0,0,0,0,0,0,nan,nan,nan,nan,nan,nan,0,0,0,%s\n", q, status[q].c_str()); continue; }
    int N = L[q]->S.N; const auto &o = res[q];
    double maxpos = 0, maxrot = 0, maxrv = 0;
    for (int i = 0; i < N; i++) {
      for (int a = 0; a < 3; a++) {
        maxpos = std::max(maxpos, std::abs((double)o.P[i][a] - c.fp("o.P")[3 * i + a]));
        maxrv = std::max(maxrv, std::abs((double)o.rv[i][a] - c.fp("o.rv")[3 * i + a]));
      }
      Eigen::Matrix3d Wc, Wp;
      for (int a = 0; a < 3; a++) for (int b = 0; b < 3; b++) { Wc(a, b) = (double)o.W[i](a, b); Wp(a, b) = c.fp("o.W")[9 * i + 3 * a + b]; }
      Eigen::Matrix3d Rr = Wc.transpose() * Wp;
      Eigen::Vector3d w(Rr(2, 1) - Rr(1, 2), Rr(0, 2) - Rr(2, 0), Rr(1, 0) - Rr(0, 1));
      double ang = std::atan2(0.5 * w.norm(), 0.5 * (Rr.trace() - 1.0)) * 180.0 / 3.14159265358979323846;
      maxrot = std::max(maxrot, ang);
    }
    double droot = 0;
    for (int a = 0; a < 3; a++) droot = std::max(droot, std::abs((double)o.root[a] - c.fp("o.root")[a]));
    std::sort(tus[q].begin(), tus[q].end());
    double med = tus[q].empty() ? 0 : tus[q][tus[q].size() / 2], mn = tus[q].empty() ? 0 : tus[q][0];
    mp.push_back(maxpos / K * 1e3); mr.push_back(maxrot);
    fprintf(fo, "%zu,%d,%d,%lld,%d,%lld,%d,%lld,%d,%.6g,%.6g,%.6g,%.6g,%.12g,%.12g,%.3f,%.3f,%.3f,%s\n", q, N, (int)(3 + [&] { int s = 0; for (int j : L[q]->S.dof_joints) s += L[q]->S.is_hinge[j] ? 1 : 3; return s; }()),
            (long long)c.i("o.iters"), o.iters, (long long)c.i("o.rejected"), o.rejected, (long long)c.i("o.active_set_passes"), o.active_set_passes, maxpos / K * 1e3, maxrot, maxrv, droot / K * 1e3,
            c.f("o.cost"), (double)o.cost, c.f("py_solve_s") * 1e6, med, mn, status[q].c_str());
  }
  fclose(fo);
  std::sort(mp.begin(), mp.end()); std::sort(mr.begin(), mr.end());
  printf("calls %zu  unsupported/failed %d/%d  max pos diff %.3g mm (median %.3g)  max rot diff %.3g deg\n", nc, nunsup, nfail, mp.empty() ? 0 : mp.back(), mp.empty() ? 0 : mp[mp.size() / 2], mr.empty() ? 0 : mr.back());
  return 0;
}

int main(int argc, char **argv) {
  if (argc < 3) { fprintf(stderr, "usage: replay file.nsd out.csv [passes] [float] [timing]\n"); return 2; }
  int passes = argc > 3 ? atoi(argv[3]) : 5;
  bool flt = argc > 4 && atoi(argv[4]) != 0;
  bool timing = argc > 5 ? atoi(argv[5]) != 0 : true;
  try { return flt ? run<float>(argv[1], argv[2], passes, timing) : run<double>(argv[1], argv[2], passes, timing); }
  catch (std::exception &e) { fprintf(stderr, "error: %s\n", e.what()); return 1; }
}
