#!/usr/bin/env python3
"""Check raw/scenarios.json against raw/{spec}/manifest.json and topics/topics.json (stdlib only).

Usage: python check_scenarios.py raw [--json out.json] [--taxonomy feature-taxonomy.md]
Exit 0 = no ERROR, 1 = ERROR, 2 = input error.
--json writes every scenario's resolved clause files per step (a reading map for wiki ingest).
"""
import argparse
import json
import os
import re
import sys

ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TAXONOMY = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "references", "feature-taxonomy.md")
LARGE = 600000


class Spec:
    def __init__(self, raw, code):
        d = os.path.join(raw, code)
        man = json.load(open(os.path.join(d, "manifest.json"), encoding="utf-8"))
        self.clauses = {c["clause"]: c for c in man["clauses"]}
        tp = os.path.join(d, "topics", "topics.json")
        self.topics = None
        if os.path.isfile(tp):
            self.topics = {t["id"]: t.get("clauses", [])
                           for t in json.load(open(tp, encoding="utf-8")).get("topics", [])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("--json")
    ap.add_argument("--taxonomy", default=TAXONOMY)
    a = ap.parse_args()
    path = os.path.join(a.raw, "scenarios.json")
    try:
        data = json.load(open(path, encoding="utf-8"))
        scenarios = data["scenarios"]
        assert isinstance(scenarios, list)
    except (OSError, ValueError, KeyError, AssertionError) as e:
        print(f"error: cannot read {path}: {e}", file=sys.stderr)
        sys.exit(2)

    known_areas = set()
    if os.path.isfile(a.taxonomy):
        known_areas = set(re.findall(r"`([a-z0-9]+(?:-[a-z0-9]+)*)`",
                                     open(a.taxonomy, encoding="utf-8").read()))
    specs, errors, warns = {}, [], []

    def spec(code):
        if code not in specs:
            specs[code] = (Spec(a.raw, code)
                           if os.path.isfile(os.path.join(a.raw, code, "manifest.json")) else None)
        return specs[code]

    ids = [s.get("id", "") for s in scenarios]
    for i in sorted({i for i in ids if ids.count(i) > 1}):
        errors.append(f"duplicate scenario id: {i}")
    out = []
    for s in scenarios:
        sid = s.get("id", "")
        where = f"scenario {sid or '?'}"
        if not ID_RE.match(sid):
            errors.append(f"{where}: invalid id (use kebab-case)")
        for k in ("title", "question"):
            if not s.get(k):
                errors.append(f"{where}: missing {k}")
        steps = s.get("steps") or []
        if not steps:
            errors.append(f"{where}: no steps")
        for r in s.get("related", []):
            if r not in ids:
                warns.append(f"{where}: related scenario not defined: {r}")
        for fa in s.get("feature_areas", []):
            if known_areas and fa not in known_areas and not any(
                    sp and sp.topics and fa in sp.topics for sp in specs.values()):
                warns.append(f"{where}: feature area not in taxonomy or any loaded topics.json: {fa}")
        seen, total, rsteps = set(), 0, []
        for n, st in enumerate(steps, 1):
            sw = f"{where} step {n}"
            if not st.get("step"):
                errors.append(f"{sw}: missing step name")
            refs = st.get("refs") or []
            if not refs:
                errors.append(f"{sw}: no refs")
            files = []
            for ref in refs:
                code = ref.get("spec", "")
                sp = spec(code)
                if sp is None:
                    errors.append(f"{sw}: no raw/{code}/manifest.json")
                    continue
                tids, cls = ref.get("topics", []), ref.get("clauses", [])
                if not tids and not cls:
                    errors.append(f"{sw}: {code} ref has neither topics nor clauses")
                picked, in_topics = [], set()
                for tid in tids:
                    if sp.topics is None or tid not in sp.topics:
                        errors.append(f"{sw}: topic {tid} not in raw/{code}/topics/topics.json")
                        continue
                    in_topics.update(sp.topics[tid])
                    picked += sp.topics[tid]
                for c in cls:
                    if c not in sp.clauses or not sp.clauses[c].get("file"):
                        errors.append(f"{sw}: clause {c} not in raw/{code}/manifest.json or has no file")
                        continue
                    if c in in_topics:
                        warns.append(f"{sw}: {code} clause {c} already in a listed topic")
                    picked.append(c)
                for c in picked:
                    e = sp.clauses.get(c)
                    if not e or not e.get("file"):
                        continue
                    files.append({"spec": code, "clause": c, "title": e["title"],
                                  "file": f"{code}/{e['file']}", "chars": int(e.get("chars", 0) or 0)})
                    if (code, c) not in seen:
                        seen.add((code, c))
                        total += int(e.get("chars", 0) or 0)
            rsteps.append({"step": st.get("step", ""), "files": files})
        nspec = len({c for c, _ in seen})
        flag = "  <-- large (read step by step)" if total > LARGE else ""
        print(f"  {sid}: steps={len(steps)} specs={nspec} clauses={len(seen)} chars={total}{flag}")
        out.append({"id": sid, "title": s.get("title", ""), "chars": total, "steps": rsteps})
    print(f"scenarios={len(scenarios)} errors={len(errors)} warnings={len(warns)}")
    for w in warns:
        print(f"WARN {w}")
    for e in errors:
        print(f"ERROR {e}")
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"scenarios": out, "errors": errors, "warnings": warns}, f,
                      ensure_ascii=False, indent=1)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
