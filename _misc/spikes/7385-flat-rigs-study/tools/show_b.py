import json, sys
for f in sys.argv[1:]:
    for r in json.load(open(f)):
        s = r.get("state") or {}
        d = r.get("default_state") or {}
        print("==", r["file"], r["limb"], r["drop"], "| hits", r["hits"], "|", s.get("kind"), s.get("guess"), s.get("finder"), "len", s.get("length"), "targets", len(s.get("targets") or []))
        for tag, st in (("state", s), ("default", d)):
            if st.get("errors"):
                print("  ", tag, "errors mm", {k: v["mm"] for k, v in st["errors"].items()}, "pct", {k: v["pct"] for k, v in st["errors"].items()}, st.get("guess_text"))
        a = r.get("adjust")
        if a:
            print("   adjust targets", a["targets"], "parent_default", a["parent_default"], "skin", a["skin"].get("offered"), a["skin_default"], a["skin"].get("reasons"))
        b = r.get("build")
        if b:
            print("   build bones", b["bones"], "deform", b["deform"], "bind", b["bind"], "moved_mm", b["moved_by_build_mm"], "bound", b["bound"])
        if r.get("build_error") or r.get("state_error"):
            print("   ERROR", r.get("build_error") or r.get("state_error"))
