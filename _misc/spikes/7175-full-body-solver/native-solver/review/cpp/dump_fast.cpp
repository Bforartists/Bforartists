// REVIEW driver (not the builder's): runs the builder's C++ port (puppet_solver.hpp) on recorded instances and writes the RAW result of every call
// (root, rv, P, W, iters, rejected, cost) to a binary file; no comparison is done here. Every recorded output array ("o.*", "py_solve_s") is
// ERASED from the record before the loaders see it, so the port cannot start from or read the Python result. The only output value kept is the
// iteration count of a call that the wall clock deadline cut (the C++ has no clock; it is given as max_iter, exactly as the Python replay does).
// usage: dump <in.nsd> <out.bin> [passes=1] [float=0]
// out.bin: per call: int64 idx, int64 status(0 ok,1 unsupported,2 load fail,3 solve fail), int64 N, int64 iters, int64 rejected, int64 n_as, double cost,
//          double t_med_us, double t_min_us, double root[3], rv[N*3], P[N*3], W[N*9]
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <iostream>
#include <algorithm>
#define main replay_main_unused
#include "replay_fast.cpp"
#undef main

template <class T>
int run_dump(const char *path, const char *outbin, int passes) {
  auto recs = nsd::read_all(path);
  Globals<T> glob;
  std::map<int, nsd::Rec *> skels;
  std::vector<nsd::Rec *> calls;
  for (auto &r : recs) {
    if (r.kind == 0) load_globals(glob, r);
    else if (r.kind == 1) skels[(int)r.i("sid")] = &r;
    else calls.push_back(&r);
  }
  const size_t nc = calls.size();
  std::vector<std::unique_ptr<Loaded<T>>> L(nc);
  std::vector<int> status(nc, 0);
  int nstrip = 0;
  for (size_t q = 0; q < nc; q++) {
    nsd::Rec &c = *calls[q];
    // keep the deadline information, then erase every recorded output
    bool cut = c.b("deadline_given") && c.b("o.deadline_hit");
    int64_t cut_iters = c.i("o.iters");
    for (auto it = c.a.begin(); it != c.a.end();) {
      if (it->first.rfind("o.", 0) == 0 || it->first == "py_solve_s") { it = c.a.erase(it); nstrip++; }
      else ++it;
    }
    // the loader reads o.deadline_hit / o.iters only for deadline-cut calls: give it exactly that, nothing else
    { nsd::Arr a; a.dtype = 2; a.u = {(uint8_t)(cut ? 1 : 0)}; c.a["o.deadline_hit"] = a; }
    { nsd::Arr a; a.dtype = 1; a.i = {cut ? cut_iters : -999999}; c.a["o.iters"] = a; }
    if (c.has("unsupported")) { status[q] = 1; continue; }
    try {
      auto ld = std::make_unique<Loaded<T>>();
      int sid = (int)c.i("sid"); const nsd::Rec &sk = *skels.at(sid);
      int N = (int)sk.i("N");
      ld->S = load_skel<T>(sk, c); load_cfg<T>(ld->cfg, c, N); load_call<T>(ld->call, c, N);
      L[q] = std::move(ld);
    } catch (std::exception &e) { status[q] = 2; fprintf(stderr, "load %zu: %s\n", q, e.what()); }
  }
  std::vector<Result<T>> res(nc);
  std::vector<std::vector<double>> tus(nc);
  for (int pass = 0; pass < passes; pass++)
    for (size_t q = 0; q < nc; q++) {
      if (!L[q] || status[q]) continue;
      Solver<T> sv(L[q]->S, L[q]->cfg, glob);
      auto t0 = std::chrono::steady_clock::now();
      try { res[q] = sv.solve(L[q]->call); }
      catch (std::exception &e) { status[q] = 3; fprintf(stderr, "solve %zu: %s\n", q, e.what()); continue; }
      auto t1 = std::chrono::steady_clock::now();
      tus[q].push_back(std::chrono::duration<double, std::micro>(t1 - t0).count());
    }
  FILE *fo = fopen(outbin, "wb");
  auto w64 = [&](int64_t v) { fwrite(&v, 8, 1, fo); };
  auto wd = [&](double v) { fwrite(&v, 8, 1, fo); };
  int nok = 0;
  for (size_t q = 0; q < nc; q++) {
    int N = L[q] ? L[q]->S.N : 0;
    if (status[q] != 0) N = 0;
    w64((int64_t)q); w64(status[q]); w64(N);
    if (N == 0) { w64(0); w64(0); w64(0); wd(0); wd(0); wd(0); continue; }
    const auto &o = res[q];
    std::sort(tus[q].begin(), tus[q].end());
    w64(o.iters); w64(o.rejected); w64(o.active_set_passes); wd((double)o.cost); wd(tus[q][tus[q].size() / 2]); wd(tus[q][0]);
    for (int a = 0; a < 3; a++) wd((double)o.root[a]);
    for (int i = 0; i < N; i++) for (int a = 0; a < 3; a++) wd((double)o.rv[i][a]);
    for (int i = 0; i < N; i++) for (int a = 0; a < 3; a++) wd((double)o.P[i][a]);
    for (int i = 0; i < N; i++) for (int a = 0; a < 3; a++) for (int b = 0; b < 3; b++) wd((double)o.W[i](a, b));
    nok++;
  }
  fclose(fo);
  printf("calls %zu solved %d stripped_output_arrays %d\n", nc, nok, nstrip);
  return 0;
}

int main(int argc, char **argv) {
  if (argc < 3) { fprintf(stderr, "usage: dump in.nsd out.bin [passes] [float]\n"); return 2; }
  int passes = argc > 3 ? atoi(argv[3]) : 1;
  bool flt = argc > 4 && atoi(argv[4]) != 0;
  try { return flt ? run_dump<float>(argv[1], argv[2], passes) : run_dump<double>(argv[1], argv[2], passes); }
  catch (std::exception &e) { fprintf(stderr, "error: %s\n", e.what()); return 1; }
}
