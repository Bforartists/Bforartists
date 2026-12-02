#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
BFA - Build the shared Bforartists icon library (Server 2.0, issue #6935).

Bforartists-only tool: it publishes the UI icons so the websites
(www.bforartists.co, trinumedia.com) can link to them directly instead of
hand-uploading copies into each site.

    python tools/utils/bforartists_icons_publish.py --out build_icons

writes:

    build_icons/icons/<name>.svg   every icon from release/datafiles/icons_svg,
                                   with Inkscape editor metadata removed
    build_icons/icons/index.json   machine-readable list of all icons
    build_icons/icons/index.html   searchable gallery with copy-link buttons

The GitHub Action `.github/workflows/icons.yml` runs this on every icon change
on master and uploads the result to https://assets.bforartists.co/icons/.
Only the standard library is used, so it runs anywhere Python 3.9+ runs.
"""

import argparse
import datetime
import html
import json
import re
import zipfile
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ICONS_SRC = REPO_ROOT / "release" / "datafiles" / "icons_svg"
BASE_URL = "https://assets.bforartists.co/icons"
ZIP_NAME = "bforartists-icons.zip"  # every icon in one download, next to index.json

# ---------------------------------------------------------------------------
# SVG clean-up
#
# Only editor data is removed (Inkscape/Sodipodi elements and attributes, RDF
# metadata, comments). Shapes, styles, ids, viewBox and size stay untouched, so
# the icons look exactly as in Bforartists.
# ---------------------------------------------------------------------------

RE_XML_DECL = re.compile(r"<\?xml[^>]*\?>\s*")
RE_COMMENT = re.compile(r"<!--.*?-->\s*", re.S)
RE_METADATA = re.compile(r"<metadata\b.*?</metadata>\s*|<metadata\b[^>]*/>\s*", re.S)
RE_EDITOR_ELEMENT = re.compile(
    r"<(sodipodi|inkscape):(\w[\w-]*)\b[^>]*?/>\s*"         # self-closing
    r"|<(sodipodi|inkscape):(\w[\w-]*)\b.*?</\3:\4>\s*",    # with children
    re.S)
RE_EDITOR_ATTR = re.compile(r"\s+(?:sodipodi|inkscape):[\w-]+=\"[^\"]*\"")
RE_UNUSED_NS = re.compile(r"\s+xmlns:(?:sodipodi|inkscape|rdf|cc|dc)=\"[^\"]*\"")
RE_EMPTY_DEFS = re.compile(r"<defs\b[^>]*/>\s*|<defs\b[^>]*>\s*</defs>\s*")
RE_BETWEEN_TAGS = re.compile(r">\s+<")


def clean_svg(text):
    text = RE_XML_DECL.sub("", text)
    text = RE_COMMENT.sub("", text)
    text = RE_METADATA.sub("", text)
    text = RE_EDITOR_ELEMENT.sub("", text)
    text = RE_EDITOR_ATTR.sub("", text)
    text = RE_UNUSED_NS.sub("", text)
    text = RE_EMPTY_DEFS.sub("", text)
    text = RE_BETWEEN_TAGS.sub("><", text)
    text = re.sub(r"\s*\n\s*", " ", text).strip()
    if not text.startswith("<svg") or "</svg>" not in text:
        raise ValueError("not a plain SVG after clean-up")
    return text + "\n"


# ---------------------------------------------------------------------------
# Gallery page: same look as downloads.bforartists.co and the website
# (tokens copied from www.bforartists.co, see /template there)
# ---------------------------------------------------------------------------

DOWNLOADS_URL = "https://downloads.bforartists.co"
DEVBUILDS_URL = "https://devbuilds.bforartists.co"
SITE_URL = "https://www.bforartists.co"

CSS = """
:root{--wall:#2e2e2e;--panel:#363636;--card:#404040;--raised:#4c4c4c;--hover:#555;--well:#292929;
--glass:#2a2a2af2;--hair:#ffffff12;--outline:#0000008c;--text:#ececec;--text-2:#cfcfcf;--muted:#9a9a9a;
--blue:#5cb4f0;--selected:#4f7fc0;--orange:#f2994a;--orange-edge:#b5631f;--orange-ink:#1f1206;
--bevel:.625rem;--bevel-tight:.2875rem}
*{box-sizing:border-box}html{color-scheme:dark}
body{margin:0;color:var(--text);font:16px/1.5 Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
background:radial-gradient(60rem 30rem at 20% -8rem,rgba(92,180,240,.09),transparent 70%),var(--wall);min-height:100vh}
a{color:var(--blue)}
.ic{width:20px;height:20px;flex:none;display:block}
.nav{position:sticky;top:0;z-index:5;background:var(--glass);border-bottom:1px solid var(--hair);backdrop-filter:blur(8px)}
.nav>div{max-width:1040px;margin:0 auto;padding:8px 16px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.logo{display:flex;margin-right:auto}.logo img{height:38px;width:auto;display:block}
.nav-link{display:flex;align-items:center;gap:.45em;padding:.45em .7em;border-radius:var(--bevel-tight);
color:var(--text-2);font-weight:600;font-size:15px;text-decoration:none;white-space:nowrap;transition:all .2s}
.nav-link:hover,.nav-link.on{color:var(--text);background:#ffffff0f}
.nav-link:focus-visible,.btn:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
.btn{display:inline-flex;align-items:center;gap:.5em;min-height:2.25em;padding:.45em 1.2em .45em .55em;
border:2px solid var(--outline);border-radius:var(--bevel-tight);background:var(--raised);color:var(--text);
font:600 15px/1.2 Inter,sans-serif;text-decoration:none;cursor:pointer;transition:all .2s}
.btn:hover{background:var(--hover);transform:translateY(-2px);box-shadow:0 2px 3px #0006,4px 10px 14px -6px #0009}
.btn.primary{background:var(--orange);border-color:var(--orange-edge);color:var(--orange-ink)}.btn.primary:hover{background:#f6ac66}
.btn.sm{font-size:13px;min-height:2em;padding:.3em .8em .3em .45em}
main{max-width:1040px;margin:0 auto;padding:56px 16px 72px}
.eyebrow{color:var(--blue);font-size:12px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;margin:0 0 10px}
h1,h2,h3{font-family:"Titillium Web",Verdana,sans-serif;line-height:1.1}
h1{font-size:52px;font-weight:700;margin:0 0 14px}h2{font-size:28px;font-weight:600;margin:52px 0 16px}
h3{font-size:19px;font-weight:600;margin:0}
.lead{color:var(--text-2);margin:0 0 28px;font-size:18px;max-width:42em}
.stats{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 28px}
.chip{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:600;padding:4px 10px;border-radius:999px;
background:var(--panel);border:1px solid var(--hair);color:var(--text-2)}
.banner{display:flex;gap:12px;align-items:flex-start;background:var(--panel);border:1px solid var(--hair);
border-left:3px solid var(--blue);border-radius:var(--bevel);padding:14px 16px;color:var(--text-2)}
.banner .ic{margin-top:2px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px}
.card{display:flex;flex-direction:column;gap:12px;padding:20px;border-radius:var(--bevel);border:1px solid var(--hair);
background:radial-gradient(40rem 18rem at 30% -6rem,#ffffff0d,transparent 60%),var(--card);box-shadow:0 2px 3px #00000059,0 18px 26px -14px #0009}
.card-h{display:flex;align-items:center;gap:10px}.card-h .ic{width:24px;height:24px}.card-h .btn{margin-left:auto}
.card p{margin:0;color:var(--text-2);font-size:14px}
.demo{display:flex;align-items:center;gap:14px;padding:12px 14px;border-radius:var(--bevel-tight);background:var(--well);border:1px solid var(--hair)}
.demo img{width:28px;height:28px}
.tint{display:inline-block;width:28px;height:28px;-webkit-mask:var(--i) center/contain no-repeat;mask:var(--i) center/contain no-repeat}
pre{margin:0;font:12.5px/1.55 ui-monospace,Consolas,monospace;color:var(--text-2);background:var(--well);border:1px solid var(--hair);
border-radius:var(--bevel-tight);padding:10px 12px;overflow:auto;white-space:pre}
.tools{position:sticky;top:55px;z-index:4;display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:12px 0;
background:linear-gradient(var(--wall) 80%,transparent)}
.search{position:relative;flex:1;min-width:220px}.search .ic{position:absolute;left:12px;top:50%;margin-top:-10px;opacity:.8}
input{width:100%;padding:12px 14px 12px 42px;border-radius:var(--bevel-tight);border:2px solid var(--outline);
background:var(--well);color:var(--text);font:inherit}
input:focus{outline:none;border-color:var(--selected);box-shadow:0 0 0 3px #4f7fc040}
.seg{display:flex;border:2px solid var(--outline);border-radius:var(--bevel-tight);overflow:hidden}
.seg button{border:0;background:var(--raised);color:var(--text-2);font:600 13px Inter,sans-serif;padding:9px 12px;cursor:pointer}
.seg button+button{border-left:1px solid var(--outline)}.seg button.on{background:var(--selected);color:#fff}
#count{color:var(--muted);font-size:14px;white-space:nowrap}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(118px,1fr));gap:10px}
.icon{display:flex;flex-direction:column;align-items:center;gap:10px;padding:16px 8px 10px;border-radius:var(--bevel);
border:1px solid var(--hair);background:var(--card);color:var(--text-2);cursor:pointer;font:12px/1.3 Inter,sans-serif;
text-align:center;transition:all .2s;box-shadow:0 2px 3px #00000040}
.icon:hover{background:var(--raised);transform:translateY(-2px);border-color:#5cb4f066;box-shadow:0 2px 3px #0006,4px 10px 14px -6px #0009}
.icon[hidden]{display:none}
.icon{position:relative}
.pick{all:unset;box-sizing:border-box;display:flex;flex-direction:column;align-items:center;gap:10px;width:100%;cursor:pointer}
.pick:focus-visible{outline:2px solid var(--selected);outline-offset:6px;border-radius:4px}
.dl{position:absolute;top:6px;right:6px;width:28px;height:28px;padding:4px;border-radius:var(--bevel-tight);border:1px solid var(--hair);
background:var(--raised);cursor:pointer;opacity:0;transition:opacity .15s,background .15s}
.icon .dl img{width:18px;height:18px;display:block;margin:0}.dl:hover{background:var(--hover)}
.icon:hover .dl,.dl:focus-visible{opacity:1}
@media (hover:none){.dl{opacity:0;pointer-events:none}.icon.active .dl{opacity:1;pointer-events:auto}.icon.active{border-color:#5cb4f066}}
.icon.saved{border-color:#7bd88f}.icon.saved span{color:#7bd88f}
.hero-actions{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 28px}
.icon img{width:32px;height:32px;display:block}
.icon span{display:block;overflow-wrap:anywhere}
.icon.copied{border-color:var(--orange)}.icon.copied span{color:var(--orange)}
.grid.light .icon{background:#d8d8d8;color:#333}.grid.light .icon:hover{background:#e6e6e6}
.grid.big{grid-template-columns:repeat(auto-fill,minmax(150px,1fr))}.grid.big .pick img{width:64px;height:64px}
.empty{display:none;color:var(--muted);padding:32px;text-align:center;background:var(--panel);border-radius:var(--bevel)}
footer{margin-top:64px;padding-top:18px;border-top:1px solid var(--hair);color:var(--muted);font-size:13px}
@media (max-width:700px){h1{font-size:36px}h2{font-size:24px;margin-top:40px}main{padding:32px 16px 56px}
.nav>div{flex-wrap:nowrap;gap:2px;padding:8px 12px}.logo img{height:30px}
.nav-link span,.nav .btn.primary span{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}.nav-link{padding:.45em}.nav .btn.primary{padding:.4em;min-height:0}
.lead{font-size:16px}.hero-actions .btn{flex:1;justify-content:center}
.tools{position:static;gap:8px}.search{flex:1 1 100%;min-width:0}.seg button{padding:8px 10px}#count{margin-left:auto}
pre{font-size:11.5px}
.grid{grid-template-columns:repeat(auto-fill,minmax(96px,1fr));gap:8px}.icon{padding:14px 6px 8px;font-size:11px}
.grid.big{grid-template-columns:repeat(auto-fill,minmax(132px,1fr))}.grid.big .pick img{width:56px;height:56px}
.dl{top:4px;right:4px;width:26px;height:26px;padding:3px}}
@media (max-width:360px){.logo img{height:26px}.nav-link{padding:.35em}}
"""

JS = """
const q=document.getElementById('q'),grid=document.getElementById('grid'),items=[...grid.querySelectorAll('.icon')],
count=document.getElementById('count'),empty=document.getElementById('empty');
function filter(){const t=q.value.trim().toLowerCase().replace(/\\s+/g,'_');let n=0;
items.forEach(b=>{const hit=!t||b.dataset.n.includes(t);b.hidden=!hit;if(hit)n++});
count.textContent=n.toLocaleString()+' icons';empty.style.display=n?'none':'block';
history.replaceState(null,'',t?'#'+encodeURIComponent(q.value.trim()):location.pathname)}
if(location.hash)q.value=decodeURIComponent(location.hash.slice(1));
q.addEventListener('input',filter);filter();
document.addEventListener('keydown',e=>{if(e.key==='/'&&document.activeElement!==q){e.preventDefault();q.focus()}});
function copy(text,el,label){const s=el.querySelector('span'),o=s.textContent;const done=()=>{el.classList.add('copied');s.textContent=label;
setTimeout(()=>{el.classList.remove('copied');s.textContent=o},1200)};
navigator.clipboard?navigator.clipboard.writeText(text).then(done,()=>prompt('Copy:',text)):prompt('Copy:',text)}
grid.addEventListener('click',e=>{const b=e.target.closest('.icon');if(!b)return;const n=b.dataset.n;
if(e.target.closest('.dl')){save(n,b)}else{items.forEach(x=>x!==b&&x.classList.remove('active'));b.classList.add('active');copy(BASE+'/'+n+'.svg',b,'Link copied')}});
document.addEventListener('click',e=>{if(!e.target.closest('.icon'))items.forEach(x=>x.classList.remove('active'))});
function save(n,el){fetch(BASE+'/'+n+'.svg').then(r=>r.blob()).then(blob=>{const a=document.createElement('a');a.href=URL.createObjectURL(blob);
a.download=n+'.svg';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),4000);
const s=el.querySelector('span'),o=s.textContent;el.classList.add('saved');s.textContent='Downloaded';setTimeout(()=>{el.classList.remove('saved');s.textContent=o},1200)},
()=>window.open(BASE+'/'+n+'.svg','_blank'))}
document.querySelectorAll('[data-copy]').forEach(b=>b.addEventListener('click',()=>copy(document.getElementById(b.dataset.copy).textContent,b,'Copied')));
document.querySelectorAll('.seg button').forEach(b=>b.addEventListener('click',()=>{
b.parentNode.querySelectorAll('button').forEach(x=>x.classList.toggle('on',x===b));
grid.classList.toggle(b.parentNode.dataset.k,b.dataset.v==='1')}));
"""


def gallery(names, zip_bytes=0):
    base = BASE_URL
    e = html.escape

    def ic(name):
        return f'<img class="ic" src="{base}/{name}.svg" alt="" width="20" height="20">'

    def nav(href, icon_name, label, on=False):
        cur = ' aria-current="page"' if on else ""
        return (f'<a class="nav-link{" on" if on else ""}" href="{href}" title="{label}"{cur}>'
                f'{ic(icon_name)}<span>{label}</span></a>')

    items = "\n".join(
        f'<div class="icon" data-n="{e(n)}"><button class="pick" title="Copy the link to {e(n)}.svg">'
        f'<img src="{base}/{e(n)}.svg" alt="" loading="lazy" width="32" height="32"><span>{e(n)}</span></button>'
        f'<button class="dl" title="Download {e(n)}.svg" aria-label="Download {e(n)}.svg">'
        f'<img src="{base}/import.svg" alt="" width="18" height="18"></button></div>'
        for n in names)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    snippet_img = e(f'<img src="{base}/particles.svg" alt="" width="20" height="20">')
    snippet_tint = e(
        ".bfa-icon{width:20px;height:20px;background:currentColor;\n"
        "  -webkit-mask:var(--i) center/contain no-repeat;\n"
        "  mask:var(--i) center/contain no-repeat}\n"
        f'<span class="bfa-icon" style="--i:url({base}/particles.svg)"></span>')
    snippet_json = e(f"fetch('{base}/index.json')\n  .then(r => r.json())\n  .then(d => d.icons)  // [{{name, url, bytes}}]")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Bforartists Icons</title>
<meta name="description" content="All {len(names)} interface icons of Bforartists, free to link from any website.">
<link rel="icon" type="image/png" href="{DOWNLOADS_URL}/_site/favicon.png">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&family=Titillium+Web:wght@600;700&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>
<header class="nav"><div role="navigation" aria-label="Bforartists"><a class="logo" href="{SITE_URL}/"><img src="{DOWNLOADS_URL}/_site/logo.png" alt="Bforartists" width="202" height="38"></a>
{nav(SITE_URL + "/", "world", "Website")}
{nav(DOWNLOADS_URL + "/", "package", "All releases")}
{nav(DEVBUILDS_URL + "/", "script", "Developer builds")}
{nav(base + "/", "image_data", "Icons", on=True)}
{nav("https://github.com/Bforartists/Bforartists", "url", "GitHub")}
<a class="btn primary" href="{SITE_URL}/download">{ic("import")}<span>Download</span></a></div></header><main>
<p class="eyebrow">Shared library</p><h1>Bforartists Icons</h1>
<p class="lead">Every interface icon of Bforartists, straight from the code. Link them from any website: names never change, so links never break.</p>
<div class="stats"><span class="chip">{len(names):,} icons</span><span class="chip">SVG</span><span class="chip">Free to link (CORS open)</span><span class="chip">Updated {stamp}</span></div>
<div class="hero-actions"><a class="btn primary" href="{base}/{ZIP_NAME}" download>{ic("import")}<span>Download all icons</span></a>
<a class="btn" href="{base}/index.json">{ic("script")}<span>index.json</span></a><span class="chip">ZIP · {zip_bytes / 1e6:.1f} MB · SVG</span></div>
<div class="banner">{ic("info")}<div>Click an icon to copy its link, or use its download button to save the SVG. Press <b>/</b> to search. A search can be shared: the address keeps it.</div></div>

<h2>How to use</h2>
<div class="cards">
<div class="card"><div class="card-h">{ic("file_image")}<h3>Full colour</h3><button class="btn sm" data-copy="s1">{ic("copydown")}<span>Copy</span></button></div>
<p>As Bforartists shows it. Works in any page or Webflow embed.</p>
<div class="demo"><img src="{base}/particles.svg" alt=""><img src="{base}/mesh_cube.svg" alt=""><img src="{base}/viewzoom.svg" alt=""></div>
<pre id="s1">{snippet_img}</pre></div>
<div class="card"><div class="card-h">{ic("palette")}<h3>One colour</h3><button class="btn sm" data-copy="s2">{ic("copydown")}<span>Copy</span></button></div>
<p>A CSS mask keeps the shape and paints it in the text colour, for buttons and hovers.</p>
<div class="demo"><span class="tint" style="--i:url({base}/particles.svg);background:var(--blue)"></span><span class="tint" style="--i:url({base}/mesh_cube.svg);background:var(--orange)"></span><span class="tint" style="--i:url({base}/viewzoom.svg);background:var(--text)"></span></div>
<pre id="s2">{snippet_tint}</pre></div>
<div class="card"><div class="card-h">{ic("script")}<h3>The full list</h3><button class="btn sm" data-copy="s3">{ic("copydown")}<span>Copy</span></button></div>
<p>Every name, link and size as JSON, for tools, pickers and docs.</p>
<div class="demo"><a class="btn sm" href="{base}/index.json">{ic("url")}<span>index.json</span></a></div>
<pre id="s3">{snippet_json}</pre></div>
</div>

<h2>All icons</h2>
<div class="tools"><div class="search">{ic("viewzoom")}<input id="q" placeholder="Search icons, e.g. mesh, view, modifier" autocomplete="off"></div>
<div class="seg" data-k="light"><button class="on" data-v="0">Dark</button><button data-v="1">Light</button></div>
<div class="seg" data-k="big"><button class="on" data-v="0">32 px</button><button data-v="1">64 px</button></div>
<span id="count"></span></div>
<div class="grid" id="grid">
{items}
</div><p class="empty" id="empty">No icon matches. Try a shorter word.</p>
<footer>Updated {stamp} from <a href="https://github.com/Bforartists/Bforartists/tree/master/release/datafiles/icons_svg">release/datafiles/icons_svg</a> ·
<a href="{base}/index.json">index.json</a> · <a href="https://github.com/Bforartists/Bforartists">Bforartists on GitHub</a> · GPL v2 or later</footer>
</main><script>const BASE={json.dumps(base)};{JS}</script></body></html>
"""


# ---------------------------------------------------------------------------

def build(src, out):
    dest = out / "icons"
    dest.mkdir(parents=True, exist_ok=True)
    entries, before, after, failed = [], 0, 0, []
    for f in sorted(src.glob("*.svg"), key=lambda p: p.name.lower()):
        raw = f.read_text(encoding="utf-8")
        try:
            svg = clean_svg(raw)
        except ValueError as e:
            failed.append(f"{f.name}: {e}")
            svg = raw  # publish untouched rather than drop it
        (dest / f.name).write_text(svg, encoding="utf-8")
        before += len(raw.encode())
        after += len(svg.encode())
        entries.append({"name": f.stem, "url": f"{BASE_URL}/{f.name}", "bytes": len(svg.encode())})

    (dest / "index.json").write_text(json.dumps({
        "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "source": "https://github.com/Bforartists/Bforartists/tree/master/release/datafiles/icons_svg",
        "count": len(entries),
        "zip": f"{BASE_URL}/{ZIP_NAME}",
        "icons": entries,
    }, indent=1) + "\n", encoding="utf-8")
    zip_path = dest / ZIP_NAME
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for entry in entries:
            z.write(dest / f"{entry['name']}.svg", f"bforartists-icons/{entry['name']}.svg")
    (dest / "index.html").write_text(gallery([e["name"] for e in entries], zip_path.stat().st_size), encoding="utf-8")

    print(f"  ✓ {len(entries)} icons → {dest}")
    print(f"  ✓ size {before / 1e6:.1f} MB → {after / 1e6:.1f} MB")
    for msg in failed:
        print(f"  ! kept as-is: {msg}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", type=Path, default=ICONS_SRC, help="Folder with the icon SVGs")
    ap.add_argument("--out", type=Path, required=True, help="Output folder (icons/ is created inside)")
    args = ap.parse_args(argv)
    if not args.src.is_dir():
        sys.exit(f"Icon folder not found: {args.src}")
    return build(args.src, args.out)


if __name__ == "__main__":
    sys.exit(main())
