import json

from spec2md.html_view import build_html

CLAUSE_BODY = (
    "# 4.1 General\n\n"
    "![Figure](../media/a.emf)\n\n<table><tr><td><img src=\"../media/b.wmf\" alt=\"Figure\"></td></tr></table>\n\n"
    "| A | B |\n| --- | --- |\n| 1 | 2 |\n")


def _w(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def _workspace(tmp_path, linked_body=CLAUSE_BODY):
    fm = "---\nspec: \"TS 1.1\"\nversion: \"1.0\"\nclause: \"4.1\"\n---\n"
    _w(tmp_path / "raw/s1/manifest.json", json.dumps(
        {"spec": "TS 1.1", "version": "1.0",
         "clauses": [{"clause": "4.1", "file": "clauses/0001_4.1_general.md"}]}))
    _w(tmp_path / "raw/s1/clauses/0001_4.1_general.md", fm + CLAUSE_BODY)
    _w(tmp_path / "raw/s1/topics/topics.json", json.dumps(
        {"topics": [{"id": "gen", "title": "General", "summary": "Sum", "clauses": ["4.1"]}]}))
    _w(tmp_path / "raw/s1/topics/gen.md",
       "---\ntopic: \"gen\"\n---\n<!-- source: clauses/0001_4.1_general.md -->\n\n" + CLAUSE_BODY)
    _w(tmp_path / "linked/s1/clauses/0001_4.1_general.md", fm + linked_body)
    _w(tmp_path / "wiki/index.md", "# Wiki Index\n\n- [F](features/f.md)\n")
    _w(tmp_path / "wiki/features/f.md",
       "---\ntype: feature\ntitle: Feat\nspecs: [\"TS 1.1 1.0\"]\n---\n# Feat\n\n"
       "[src](../../linked/s1/clauses/0001_4.1_general.md#x)\n")
    _w(tmp_path / "raw/scenarios.json", json.dumps({"scenarios": [
        {"id": "sc", "title": "Scen", "question": "Q?",
         "steps": [{"step": "One", "refs": [{"spec": "s1", "topics": ["gen"], "clauses": ["4.1"]}]}]}]}))


def test_build_html(tmp_path):
    _workspace(tmp_path)
    out = tmp_path / "html"
    n = build_html(out, tmp_path)
    assert n == {"topics": 1, "scenarios": 1, "wiki": 2, "linked": 1}

    topic = (out / "raw/s1/topics/gen.html").read_text(encoding="utf-8")
    assert "<table>" in topic and "<td>1</td>" in topic
    assert "<img" not in topic and topic.count("not viewable in a browser") == 2
    assert 'href="../../../linked/s1/clauses/0001_4.1_general.html"' in topic

    wiki = (out / "wiki/features/f.html").read_text(encoding="utf-8")
    assert 'href="../../linked/s1/clauses/0001_4.1_general.html#x"' in wiki

    scen = (out / "scenarios/sc.html").read_text(encoding="utf-8")
    assert 'href="../raw/s1/topics/gen.html"' in scen
    assert 'href="../linked/s1/clauses/0001_4.1_general.html"' in scen

    index = (out / "index.html").read_text(encoding="utf-8")
    assert "raw/s1/topics/gen.html" in index and "scenarios/sc.html" in index and "wiki/index.html" in index
    entries = json.loads((out / "assets/search-index.js").read_text(encoding="utf-8")[len("window.SEARCH_INDEX="):-2])
    assert {e["k"] for e in entries} == {"topic", "scenario", "wiki"}


def test_build_html_without_linked(tmp_path):
    _workspace(tmp_path)
    n = build_html(tmp_path / "html", tmp_path, with_linked=False)
    assert n["linked"] == 0
    topic = (tmp_path / "html/raw/s1/topics/gen.html").read_text(encoding="utf-8")
    assert "linked/" not in topic and "<td>1</td>" in topic  # falls back to the raw clause


def test_math_survives_markdown(tmp_path):
    body = (r"# 4.1 General" "\n\n"
            r"Indexes $\left\{ 4,8 \right\}+28\cdot n$ and ${M}_{a} x_b$." "\n\n"
            "$$\na_{i} < b\n$$\n\n"
            "<table><tr><td>$L_{CRB}$</td></tr></table>\n")
    _workspace(tmp_path, body)
    build_html(tmp_path / "html", tmp_path)
    page = (tmp_path / "html/raw/s1/topics/gen.html").read_text(encoding="utf-8")
    assert r"$\left\{ 4,8 \right\}+28\cdot n$" in page and "${M}_{a} x_b$" in page and "<em>" not in page
    assert "$$a_{i} &lt; b$$" in page.replace("\n", "")
    assert "$L_{CRB}$" in page and "katex.min.js" in page


def test_topic_uses_linked_clause_links(tmp_path):
    _workspace(tmp_path, "# 4.1 General\n\nSee [clause 5](0002_5_other.md#x).\n")
    _w(tmp_path / "linked/s1/clauses/0002_5_other.md", "# 5 Other\n")
    build_html(tmp_path / "html", tmp_path)
    page = (tmp_path / "html/raw/s1/topics/gen.html").read_text(encoding="utf-8")
    assert 'href="../../../linked/s1/clauses/0002_5_other.html#x"' in page


def test_links_inside_raw_html_tables(tmp_path):
    _workspace(tmp_path, '<table><tr><td><a href="0002_5_other.md#x">c5</a></td></tr></table>\n')
    _w(tmp_path / "linked/s1/clauses/0002_5_other.md", "# 5 Other\n")
    build_html(tmp_path / "html", tmp_path)
    page = (tmp_path / "html/raw/s1/topics/gen.html").read_text(encoding="utf-8")
    assert 'href="../../../linked/s1/clauses/0002_5_other.html#x"' in page
