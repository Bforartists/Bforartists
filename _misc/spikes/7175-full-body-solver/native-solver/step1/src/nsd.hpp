// SPDX-FileCopyrightText: 2026 Bforartists Authors
//
// SPDX-License-Identifier: GPL-2.0-or-later
// Reader of the neutral problem dump (.nsd), see scripts/nsd.py for the format.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

namespace nsd {

struct Arr {
  int dtype = 0;  // 0 f64, 1 i64, 2 u8
  std::vector<uint64_t> shape;
  std::vector<double> f;
  std::vector<int64_t> i;
  std::vector<uint8_t> u;
  size_t size() const { return dtype == 0 ? f.size() : dtype == 1 ? i.size() : u.size(); }
};

struct Rec {
  uint32_t kind = 0;
  std::map<std::string, Arr> a;
  bool has(const std::string &n) const { return a.count(n) != 0; }
  const Arr &get(const std::string &n) const {
    auto it = a.find(n);
    if (it == a.end()) throw std::runtime_error("missing array " + n);
    return it->second;
  }
  double f(const std::string &n, size_t k = 0) const { const Arr &x = get(n); if (k >= x.size()) throw std::runtime_error("bad array " + n); return x.dtype == 0 ? x.f[k] : x.dtype == 1 ? (double)x.i[k] : (double)x.u[k]; }
  int64_t i(const std::string &n, size_t k = 0) const { const Arr &x = get(n); if (k >= x.size()) throw std::runtime_error("bad array " + n); return x.dtype == 1 ? x.i[k] : x.dtype == 0 ? (int64_t)x.f[k] : (int64_t)x.u[k]; }
  bool b(const std::string &n) const {
    const Arr &x = get(n);
    if (x.size() < 1) throw std::runtime_error("empty bool array");
    return x.dtype == 2 ? x.u[0] != 0 : x.dtype == 1 ? x.i[0] != 0 : x.f[0] != 0.0;
  }
  const double *fp(const std::string &n) const { return get(n).f.data(); }
  size_t len(const std::string &n) const { return get(n).size(); }
};

inline std::vector<Rec> read_all(const std::string &path) {
  FILE *fp = fopen(path.c_str(), "rb");
  if (!fp) throw std::runtime_error("cannot open " + path);
  std::vector<Rec> out;
  auto rd = [&](void *p, size_t n) {
    if (fread(p, 1, n, fp) != n) throw std::runtime_error("short read");
  };
  for (;;) {
    uint32_t kind, na;
    if (fread(&kind, 4, 1, fp) != 1) break;
    rd(&na, 4);
    Rec r;
    r.kind = kind;
    for (uint32_t q = 0; q < na; q++) {
      uint32_t ln;
      rd(&ln, 4);
      std::string name(ln, '\0');
      rd(&name[0], ln);
      uint32_t code, nd;
      rd(&code, 4);
      rd(&nd, 4);
      Arr a;
      a.dtype = (int)code;
      a.shape.resize(nd);
      uint64_t cnt = 1;
      for (uint32_t k = 0; k < nd; k++) {
        rd(&a.shape[k], 8);
        cnt *= a.shape[k];
      }
      if (code == 0) { a.f.resize(cnt); rd(a.f.data(), cnt * 8); }
      else if (code == 1) { a.i.resize(cnt); rd(a.i.data(), cnt * 8); }
      else { a.u.resize(cnt); rd(a.u.data(), cnt); }
      r.a.emplace(std::move(name), std::move(a));
    }
    out.push_back(std::move(r));
  }
  fclose(fp);
  return out;
}

}  // namespace nsd
