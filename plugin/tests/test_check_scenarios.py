"""check_scenarios.py(시나리오 검사기) 테스트: 임시 raw/에 규격 하나와 scenarios.json을 만들고 CLI를 서브프로세스로 실행."""
import json
import os
import subprocess
import sys

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "skills", "topic-grouping", "scripts", "check_scenarios.py")


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding="utf-8")


def build(tmp_path, scenarios):
    raw = tmp_path / "raw"
    write_json(raw / "38321-j40/manifest.json", {"clauses": [
        {"clause": "5.17", "title": "BFR", "file": "clauses/0001_5.17_bfr.md", "chars": 100},
        {"clause": "6.1.3.23", "title": "BFR MAC CE", "file": "clauses/0002_6.1.3.23_bfr.md", "chars": 50},
        {"clause": "6", "title": "Formats", "file": None, "chars": 0}]})
    write_json(raw / "38321-j40/topics/topics.json", {"topics": [
        {"id": "beam-failure-detection-and-recovery", "clauses": ["5.17"]}]})
    write_json(raw / "scenarios.json", {"scenarios": scenarios})
    return raw


def scenario(**over):
    s = {"id": "beam-failure", "title": "T", "question": "Q?", "feature_areas": [],
         "steps": [{"step": "Detect", "refs": [
             {"spec": "38321-j40", "topics": ["beam-failure-detection-and-recovery"], "clauses": ["6.1.3.23"]}]}]}
    s.update(over)
    return s


def run(raw, *extra):
    p = subprocess.run([sys.executable, SCRIPT, str(raw), *extra], capture_output=True,
                       text=True, encoding="utf-8")
    return p.returncode, p.stdout + p.stderr


def test_valid_scenario_and_reading_map(tmp_path):
    raw = build(tmp_path, [scenario()])
    out_json = tmp_path / "check.json"
    code, out = run(raw, "--json", str(out_json))
    assert code == 0, out
    assert "beam-failure: steps=1 specs=1 clauses=2 chars=150" in out
    files = json.loads(out_json.read_text(encoding="utf-8"))["scenarios"][0]["steps"][0]["files"]
    assert [f["file"] for f in files] == ["38321-j40/clauses/0001_5.17_bfr.md",
                                         "38321-j40/clauses/0002_6.1.3.23_bfr.md"]


def test_unknown_topic_clause_without_file_and_missing_spec(tmp_path):
    bad = scenario(steps=[{"step": "X", "refs": [
        {"spec": "38321-j40", "topics": ["nope"], "clauses": ["6"]},
        {"spec": "38999-j00", "clauses": ["1"]}]}])
    code, out = run(build(tmp_path, [bad]))
    assert code == 1
    assert "topic nope not in" in out
    assert "clause 6 not in raw/38321-j40/manifest.json or has no file" in out
    assert "no raw/38999-j00/manifest.json" in out


def test_duplicate_id_missing_question_and_empty_steps(tmp_path):
    code, out = run(build(tmp_path, [scenario(), scenario(question="", steps=[])]))
    assert code == 1
    assert "duplicate scenario id: beam-failure" in out
    assert "missing question" in out
    assert "no steps" in out


def test_warns_on_clause_already_in_topic_and_unknown_related(tmp_path):
    s = scenario(related=["ghost"], steps=[{"step": "D", "refs": [
        {"spec": "38321-j40", "topics": ["beam-failure-detection-and-recovery"], "clauses": ["5.17"]}]}])
    code, out = run(build(tmp_path, [s]))
    assert code == 0
    assert "clause 5.17 already in a listed topic" in out
    assert "related scenario not defined: ghost" in out


def test_missing_file_is_input_error(tmp_path):
    (tmp_path / "raw").mkdir()
    code, _ = run(tmp_path / "raw")
    assert code == 2
