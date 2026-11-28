"""raw topics + scenarios + wiki (+ linked clauses) -> static HTML viewer (works from file://)."""
import html
import json
import os
import re
from urllib.parse import urlsplit, urlunsplit

from markdown_it import MarkdownIt
from mdit_py_plugins.dollarmath import dollarmath_plugin

# 브라우저가 못 그리는 그림 형식
_KATEX = "https://cdnjs.cloudflare.com/ajax/libs/KaTeX/0.16.9"
_NO_BROWSER = {".emf", ".wmf"}
_IMG = re.compile(r'<img[^>]*?src="([^"]*)"[^>]*>')
_HREF = re.compile(r'href="([^"]*)"')
_SOURCE = re.compile(r"<!-- source: (\S+) -->")

CSS = """\
:root{--bg:#fff;--fg:#1f2328;--mute:#656d76;--line:#d0d7de;--accent:#0969da;--soft:#f6f8fa}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--fg:#e6edf3;--mute:#8b949e;--line:#30363d;--accent:#58a6ff;--soft:#161b22}}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.6 system-ui,"Segoe UI",sans-serif}
a{color:var(--accent)}
header.top{position:sticky;top:0;z-index:5;display:flex;gap:16px;align-items:center;padding:8px 16px;background:var(--soft);border-bottom:1px solid var(--line)}
header.top a.home{font-weight:600;text-decoration:none}
#q{flex:1;max-width:420px;padding:5px 8px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--fg)}
#hits{position:absolute;top:44px;left:120px;width:min(640px,90vw);max-height:60vh;overflow:auto;background:var(--bg);border:1px solid var(--line);border-radius:6px;display:none}
#hits a{display:block;padding:6px 10px;text-decoration:none;color:var(--fg);border-bottom:1px solid var(--line)}
#hits a:hover{background:var(--soft)}
#hits small,.kind{color:var(--mute)}
main{max-width:980px;margin:0 auto;padding:16px}
.meta{color:var(--mute);font-size:13px;margin-bottom:12px}
nav.toc{background:var(--soft);border:1px solid var(--line);border-radius:6px;padding:8px 14px;margin:12px 0;max-height:240px;overflow:auto;font-size:13px}
nav.toc a{display:block;text-decoration:none}
nav.toc a.l2{padding-left:16px}
.scroll{overflow-x:auto}
table{border-collapse:collapse;margin:12px auto}
img{display:block;margin:8px auto;max-width:100%}
th,td{border:1px solid var(--line);padding:4px 8px;vertical-align:top}
th{background:var(--soft)}
pre{background:var(--soft);padding:10px;overflow:auto;border-radius:6px}
code{font-family:ui-monospace,Consolas,monospace;font-size:13px}
p.src{font-size:12px;color:var(--mute);margin:24px 0 0;border-top:1px dashed var(--line);padding-top:6px}
span.fig{color:var(--mute);font-style:italic}
details{margin:8px 0}summary{cursor:pointer;font-weight:600}
li small{color:var(--mute)}
"""

JS = """\
(function(){
var q=document.getElementById('q'),h=document.getElementById('hits');
if(!q||!window.SEARCH_INDEX)return;
var base=document.body.getAttribute('data-root')||'';
q.addEventListener('input',function(){
  var w=q.value.toLowerCase().split(/\\s+/).filter(Boolean);
  if(!w.length){h.style.display='none';return}
  var out=[];
  for(var i=0;i<SEARCH_INDEX.length&&out.length<30;i++){
    var e=SEARCH_INDEX[i],t=(e.t+' '+e.s+' '+e.x).toLowerCase();
    if(w.every(function(k){return t.indexOf(k)>=0}))out.push(e);
  }
  h.innerHTML='';
  out.forEach(function(e){
    var a=document.createElement('a');a.href=base+e.u;
    a.textContent=e.t;var s=document.createElement('small');
    s.textContent='  '+e.k+(e.s?' · '+e.s:'');a.appendChild(s);h.appendChild(a);
  });
  h.style.display=out.length?'block':'none';
});
})();
"""


def _front_matter(text):
    """-> (dict, body). Values are JSON when they parse, else the raw string."""
    meta = {}
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end >= 0:
            for line in text[3:end].splitlines():
                k, sep, v = line.partition(":")
                if not sep:
                    continue
                v = v.strip()
                try:
                    meta[k.strip()] = json.loads(v)
                except ValueError:
                    meta[k.strip()] = v
            return meta, text[end + 4:].lstrip("\n")
    return meta, text


def _md():
    md = MarkdownIt("commonmark", {"html": True}).enable("table")
    # $...$ / $$...$$ must skip Markdown escape/emphasis rules (\{ would lose its backslash).
    # Keep the delimiters: KaTeX auto-render also has to find math inside raw-HTML tables.
    dollarmath_plugin(md, renderer=lambda c, o: (f"$${html.escape(c)}$$" if o.get("display_mode")
                                                  else f"${html.escape(c)}$"))

    def table_open(tokens, idx, options, env, self=None):
        return '<div class="scroll"><table>'

    def table_close(tokens, idx, options, env, self=None):
        return "</table></div>"

    md.add_render_rule("table_open", table_open)
    md.add_render_rule("table_close", table_close)
    return md


class Site:
    def __init__(self, out, workdir):
        self.out = os.path.abspath(out)
        self.work = os.path.abspath(workdir)
        self.md = _md()
        self.index = []  # search entries

    # --- paths -----------------------------------------------------------
    def out_path(self, src_abs):
        rel = os.path.relpath(src_abs, self.work)
        return os.path.join(self.out, os.path.splitext(rel)[0] + ".html")

    def rel(self, target_abs, from_file):
        p = os.path.relpath(target_abs, os.path.dirname(from_file)).replace(os.sep, "/")
        return p

    # --- markdown -> body ------------------------------------------------
    def render_body(self, body, src_abs, out_file, idp=""):
        """-> (html, toc[(level, id, text)])"""
        tokens = self.md.parse(body)
        toc = []
        n = 0
        for i, t in enumerate(tokens):
            if t.type == "heading_open":
                n += 1
                hid = t.attrGet("id") or f"{idp}h{n}"
                t.attrSet("id", hid)
                level = int(t.tag[1])
                if level <= 2 and len(toc) < 300:
                    toc.append((level, hid, tokens[i + 1].content))
        body_html = self.md.renderer.render(tokens, self.md.options, {})
        return self._fix_links(self._fix_images(body_html, src_abs, out_file), src_abs, out_file), toc

    def _fix_links(self, body_html, src_abs, out_file):
        """Relative .md links -> the .html of the same file, as seen from out_file.
        Reference links open in a new window; same-page #anchors stay put.
        On the rendered HTML, so links inside raw-HTML tables are covered too."""
        blank = ' target="_blank" rel="noopener"'
        def href(m):
            u = urlsplit(html.unescape(m.group(1)))
            if u.scheme or u.netloc:
                return m.group(0) + blank
            if not u.path.endswith(".md"):
                return m.group(0) + blank if u.path else m.group(0)
            target = os.path.normpath(os.path.join(os.path.dirname(src_abs), u.path))
            new = urlunsplit(("", "", self.rel(self.out_path(target), out_file), u.query, u.fragment))
            return f'href="{html.escape(new)}"{blank}'
        return _HREF.sub(href, body_html)

    def _fix_images(self, body_html, src_abs, out_file):
        """<img> from Markdown images and from the raw-HTML tables alike."""
        def img(m):
            src = html.unescape(m.group(1))
            if urlsplit(src).scheme:
                return m.group(0)
            target = os.path.normpath(os.path.join(os.path.dirname(src_abs), src))
            if os.path.splitext(src)[1].lower() in _NO_BROWSER or not os.path.exists(target):
                name = html.escape(os.path.basename(src))
                return f'<span class="fig">[Figure: {name} — not viewable in a browser]</span>'
            return m.group(0).replace(m.group(1), html.escape(self.rel(target, out_file)))
        return _IMG.sub(img, body_html)

    # --- page shell ------------------------------------------------------
    def write_page(self, out_file, title, body_html, meta_html="", toc=()):
        os.makedirs(os.path.dirname(out_file), exist_ok=True)
        root = self.rel(self.out, out_file)
        root = "" if root == "." else root + "/"
        toc_html = ""
        if len(toc) > 3:
            toc_html = '<nav class="toc">' + "".join(
                f'<a class="l{lv}" href="#{i}">{html.escape(tx)}</a>' for lv, i, tx in toc) + "</nav>"
        math = ""
        if "$" in body_html:  # LaTeX from OLE equations; KaTeX comes from a CDN, so this needs internet
            math = (f'<link rel="stylesheet" href="{_KATEX}/katex.min.css">'
                    f'<script defer src="{_KATEX}/katex.min.js"></script>'
                    f'<script defer src="{_KATEX}/contrib/auto-render.min.js" onload="renderMathInElement('
                    "document.body,{delimiters:[{left:'$$',right:'$$',display:true},"
                    "{left:'$',right:'$',display:false}],throwOnError:false})\"></script>")
        page = (
            "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{html.escape(title)}</title>"
            f"<link rel=\"stylesheet\" href=\"{root}assets/style.css\">{math}</head>"
            f"<body data-root=\"{root}\"><header class=\"top\">"
            f"<a class=\"home\" href=\"{root}index.html\">spec2md</a>"
            "<input id=\"q\" type=\"search\" placeholder=\"Search topics, scenarios, wiki…\" autocomplete=\"off\">"
            "</header><div id=\"hits\"></div><main>"
            f"<h1 class=\"pt\" hidden>{html.escape(title)}</h1>"
            f"{meta_html}{toc_html}{body_html}</main>"
            f"<script src=\"{root}assets/search-index.js\"></script>"
            f"<script src=\"{root}assets/search.js\"></script></body></html>\n")
        with open(out_file, "w", encoding="utf-8", newline="\n") as f:
            f.write(page)

    def md_file(self, src_abs, title=None, kind=None, spec="", extra="", meta_html=""):
        text = open(src_abs, encoding="utf-8").read()
        meta, body = _front_matter(text)
        out_file = self.out_path(src_abs)
        html_body, toc = self.render_body(body, src_abs, out_file)
        title = title or meta.get("title") or os.path.splitext(os.path.basename(src_abs))[0]
        self.write_page(out_file, title, html_body, meta_html, toc)
        if kind:
            self.index.append({"t": title, "k": kind, "s": spec, "x": extra,
                               "u": os.path.relpath(out_file, self.out).replace(os.sep, "/")})
        return out_file, meta, title


def _topic_page(site, topic_md, linked_spec, title, meta_html):
    """Topic page built clause by clause. The topic file's `<!-- source: -->` markers name the clauses;
    the linked/ copy of each (cross-reference links, anchors) is used when it exists, else the raw text."""
    out_file = site.out_path(topic_md)
    sdir = os.path.dirname(os.path.dirname(topic_md))
    _, body = _front_matter(open(topic_md, encoding="utf-8").read())
    files = _SOURCE.findall(body)
    if not files:  # not a file `spec2md topics` wrote; show it as it is
        html_body, toc = site.render_body(body, topic_md, out_file)
    else:
        chunks, toc = [], []
        for k, f in enumerate(files):
            lk = os.path.join(linked_spec, f) if linked_spec else None
            src = lk if lk and os.path.isfile(lk) else os.path.join(sdir, f)
            _, cbody = _front_matter(open(src, encoding="utf-8").read())
            h, t = site.render_body(cbody, src, out_file, f"c{k}-")
            name = html.escape(f)
            link = f'<a href="{site.rel(site.out_path(src), out_file)}">{name}</a>' if src == lk else name
            chunks.append(f'<p class="src">source: {link}</p>' + h)
            toc += t
        html_body = "".join(chunks)
    site.write_page(out_file, title, html_body, meta_html, toc)


def _spec_dirs(raw):
    return sorted(d for d in os.listdir(raw)
                  if os.path.isfile(os.path.join(raw, d, "manifest.json")))


def build_html(out, workdir=".", raw="raw", linked="linked", wiki="wiki", with_linked=True):
    """Write the viewer to `out`. Returns a dict of counts."""
    site = Site(out, workdir)
    raw, linked, wiki = (os.path.join(site.work, p) for p in (raw, linked, wiki))
    if not os.path.isdir(raw):
        raise ValueError(f"raw directory not found: {raw}")
    counts = {"topics": 0, "scenarios": 0, "wiki": 0, "linked": 0}
    specs = []  # (code, label, [(topic id, title, summary)])
    manifests = {}

    for code in _spec_dirs(raw):
        sdir = os.path.join(raw, code)
        man = json.load(open(os.path.join(sdir, "manifest.json"), encoding="utf-8"))
        manifests[code] = {c["clause"]: c for c in man["clauses"] if c.get("file")}
        tj = os.path.join(sdir, "topics", "topics.json")
        if not os.path.isfile(tj):
            continue
        topics = json.load(open(tj, encoding="utf-8")).get("topics", [])
        label = f"{man['spec']} v{man['version']}"
        rows = []
        for t in topics:
            src = os.path.join(sdir, "topics", t["id"] + ".md")
            if not os.path.isfile(src):
                continue  # `spec2md topics` has not been run for it

            meta_html = (f'<div class="meta">{html.escape(label)} · {len(t.get("clauses", []))} clauses'
                         + (f' · {html.escape(t["summary"])}' if t.get("summary") else "") + "</div>")

            title = t.get("title", t["id"])
            _topic_page(site, src, os.path.join(linked, code) if with_linked else None, title, meta_html)
            site.index.append({"t": title, "k": "topic", "s": label,
                               "x": " ".join([t["id"], t.get("summary", "")] + t.get("clauses", [])),
                               "u": os.path.relpath(site.out_path(src), site.out).replace(os.sep, "/")})
            rows.append((t["id"], title, t.get("summary", "")))
            counts["topics"] += 1
        specs.append((code, label, rows))

    scen = _scenarios(site, raw, linked, wiki, manifests, with_linked)
    counts["scenarios"] = len(scen)

    if os.path.isdir(wiki):
        for d, _, files in os.walk(wiki):
            for fn in sorted(files):
                if not fn.endswith(".md"):
                    continue
                src = os.path.join(d, fn)
                kind = None if fn in ("index.md", "SCHEMA.md", "log.md") else "wiki"
                text_meta, _ = _front_matter(open(src, encoding="utf-8").read())
                meta_html = ""
                if text_meta.get("type"):
                    bits = [text_meta["type"]] + list(text_meta.get("specs", [])) + (
                        [f"updated {text_meta['updated']}"] if text_meta.get("updated") else [])
                    meta_html = f'<div class="meta">{html.escape(" · ".join(map(str, bits)))}</div>'
                site.md_file(src, kind=kind, spec=" ".join(map(str, text_meta.get("specs", []))),
                             extra=str(text_meta.get("type", "")), meta_html=meta_html)
                counts["wiki"] += 1

    if with_linked and os.path.isdir(linked):
        for code in sorted(os.listdir(linked)):
            cdir = os.path.join(linked, code, "clauses")
            if not os.path.isdir(cdir):
                continue
            for fn in sorted(os.listdir(cdir)):
                if fn.endswith(".md"):
                    meta, _ = _front_matter(open(os.path.join(cdir, fn), encoding="utf-8").read())
                    mh = ""
                    if meta.get("spec"):
                        mh = (f'<div class="meta">{html.escape(str(meta["spec"]))} v{html.escape(str(meta.get("version", "")))}'
                              f' · clause {html.escape(str(meta.get("clause", "")))}</div>')
                    site.md_file(os.path.join(cdir, fn), meta_html=mh)
                    counts["linked"] += 1

    _landing(site, specs, scen, os.path.isfile(os.path.join(wiki, "index.md")))
    assets = os.path.join(site.out, "assets")
    os.makedirs(assets, exist_ok=True)
    for name, content in (("style.css", CSS), ("search.js", JS)):
        with open(os.path.join(assets, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
    with open(os.path.join(assets, "search-index.js"), "w", encoding="utf-8", newline="\n") as f:
        f.write("window.SEARCH_INDEX=" + json.dumps(site.index, ensure_ascii=False, separators=(",", ":")) + ";\n")
    return counts


def _scenarios(site, raw, linked, wiki, manifests, with_linked):
    path = os.path.join(raw, "scenarios.json")
    if not os.path.isfile(path):
        return []
    items = json.load(open(path, encoding="utf-8")).get("scenarios", [])
    ids = {s["id"] for s in items}
    for s in items:
        out_file = os.path.join(site.out, "scenarios", s["id"] + ".html")
        e = html.escape
        parts = [f"<h1>{e(s['title'])}</h1>", f"<p><b>{e(s['question'])}</b></p>"]
        if s.get("summary"):
            parts.append(f"<p>{e(s['summary'])}</p>")
        ans = os.path.join(wiki, "answers", s["id"] + ".md")
        if os.path.isfile(ans):
            parts.append(f'<p>Wiki answer: <a href="{site.rel(site.out_path(ans), out_file)}">{e(s["id"])}</a></p>')
        parts.append("<ol>")
        for st in s["steps"]:
            parts.append(f"<li><b>{e(st['step'])}</b><ul>")
            for r in st["refs"]:
                code = r["spec"]
                sdir = os.path.join(raw, code)
                for tid in r.get("topics", []):
                    tp = os.path.join(sdir, "topics", tid + ".md")
                    if os.path.isfile(tp):
                        parts.append(f'<li><a href="{site.rel(site.out_path(tp), out_file)}">{e(tid)}</a> <small>{e(code)} topic</small></li>')
                    else:
                        parts.append(f"<li>{e(tid)} <small>{e(code)} topic (not built)</small></li>")
                for cl in r.get("clauses", []):
                    c = manifests.get(code, {}).get(cl)
                    target = os.path.join(linked, code, c["file"]) if c else None
                    if with_linked and target and os.path.isfile(target):
                        parts.append(f'<li><a href="{site.rel(site.out_path(target), out_file)}">{e(cl)}</a> '
                                     f'<small>{e(code)} clause</small></li>')
                    else:
                        parts.append(f"<li>{e(cl)} <small>{e(code)} clause</small></li>")
            parts.append("</ul></li>")
        parts.append("</ol>")
        rel = [x for x in s.get("related", []) if x in ids]
        if rel:
            parts.append("<p>Related: " + ", ".join(f'<a href="{e(x)}.html">{e(x)}</a>' for x in rel) + "</p>")
        site.write_page(out_file, s["title"], "".join(parts))
        site.index.append({"t": s["title"], "k": "scenario", "s": "", "u": f"scenarios/{s['id']}.html",
                           "x": " ".join([s["id"], s["question"], s.get("summary", "")]
                                         + [st["step"] for st in s["steps"]])})
    return items


def _landing(site, specs, scen, has_wiki):
    e = html.escape
    parts = ["<h1>3GPP spec viewer</h1>"]
    if has_wiki:
        parts.append('<p><a href="wiki/index.html">Wiki index →</a></p>')
    if scen:
        parts.append("<h2>Scenarios</h2><ul>")
        for s in scen:
            parts.append(f'<li><a href="scenarios/{e(s["id"])}.html">{e(s["title"])}</a><br><small>{e(s["question"])}</small></li>')
        parts.append("</ul>")
    parts.append("<h2>Topics by spec</h2>")
    for code, label, rows in specs:
        parts.append(f"<details><summary>{e(label)} <span class=\"kind\">({len(rows)} topics)</span></summary><ul>")
        for tid, title, summ in rows:
            parts.append(f'<li><a href="raw/{e(code)}/topics/{e(tid)}.html">{e(title)}</a>'
                         + (f"<br><small>{e(summ)}</small>" if summ else "") + "</li>")
        parts.append("</ul></details>")
    site.write_page(os.path.join(site.out, "index.html"), "spec2md", "".join(parts))
