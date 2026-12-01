---
name: spec2md-orchestrator
description: 3GPP TS/TR DOCX를 영어 Markdown으로 변환·재변환하고 결과를 검사한다. 규격 원본 다운로드, spec2md 변환기 개발·수정, 특정 규격 재변환, 참조 링크 갱신, 조항의 주제별 묶음, 여러 규격에 걸친 시나리오, 주제·시나리오·위키를 브라우저로 읽는 정적 HTML 뷰어 생성에 사용한다. 위키 작성·질의와 규격 내용에 관한 단순 질문은 별도로 다룬다.
---

# spec2md 오케스트레이터

저장소 루트에서 기존 `uv run --project plugin` 명령을 사용한다. 입력 DOCX는 읽기 전용으로 다룬다. 원문의 조항·표·그림·수식·코드를 충실하게 옮기고, 변환 검사는 원본과 결과 사이의 누락 및 형식 오류에 적용한다. [출력 규약](../../../plugin/skills/spec-md-conversion/references/output-contract.md)이 형식의 기준이다.

## 요청 범위 확인

- 변환·검사 전에 `3gpp-specs/`의 입력과 `raw/`의 기존 출력을 확인한다. 요청한 규격 번호를 실제 파일명과 대조해 릴리스가 포함된 코드(예: `38331-i10`)를 찾는다. 같은 코드의 분할 파일은 하나의 규격으로 처리한다. 대상 입력이 없으면 누락을 알리고 진행 가능한 작업을 이어간다. 원본 다운로드를 요청받았거나 사용자가 받기로 하면 [규격 다운로드 절차](../../../plugin/skills/3gpp-spec-download/SKILL.md)에 따라 `--output 3gpp-specs`로 받는다.
- 변환·검사·링크·주제 묶음 중 요청에 필요한 단계만 실행한다. 검사만 요청받으면 기존 출력을 검사한다. 기존 변환기로 처리할 수 있는 입력은 곧바로 변환하고, 새 형식이나 변환 결함을 조사할 때 원본 구조를 분석한다.
- 기존 작업 보고서는 `_workspace/`에서 확인한다. 새로운 샘플 출력이나 보고서는 해당 작업을 구분할 수 있는 경로에 둔다. 완전히 새 입력 세트로 시작할 때는 기존 `_workspace/`를 `_workspace_{YYYYMMDD_HHMM}/`로 옮긴다.
- 위키 작성·질의·점검은 [위키 절차](../../../plugin/skills/llm-wiki/SKILL.md)를 따른다. `linked/`가 없거나 `raw/`보다 오래됐으면 아래 참조 링크 단계를 먼저 실행한다.

## 분석과 변환기 수정

새 형식이나 변환 오류를 조사할 때 [DOCX 구조 분석 절차](../../../plugin/skills/3gpp-docx-structure/SKILL.md)를 참고한다. 다음은 `38331-i10` 예시다. `_workspace/`가 없으면 먼저 만들고, 분할 규격이면 모든 파트 경로를 함께 넘긴다.

```text
uv run --project plugin python plugin/skills/3gpp-docx-structure/scripts/inspect_docx.py 3gpp-specs/38331-i10.docx --json _workspace/01_inspect_38331-i10.json
```

변환기를 수정할 때는 [변환 규칙](../../../plugin/skills/spec-md-conversion/SKILL.md)과 출력 규약을 참고한다. 영향받는 샘플을 별도 출력 폴더에 변환하고, 아래 검사 명령의 `--raw`에 그 폴더를 지정해 원본과 대조한다. 원인을 수정한 뒤 `uv run --project plugin pytest -q plugin`과 영향받는 샘플 검사를 통과시키고, 공통 변환 로직을 바꿨다면 기존 통과 샘플도 확인한다. 형식 규약을 변경할 때는 관련 검사 기준을 함께 검토한다.

## 변환과 검사

전체 변환과 검사의 기본 명령은 다음과 같다.

```text
uv run --project plugin spec2md batch 3gpp-specs/ -o raw/
uv run --project plugin python plugin/skills/spec2md-orchestrator/scripts/check_all.py --specs 3gpp-specs --raw raw --ws _workspace --phase 03
```

- 일부 규격만 처리하려면 두 명령에 같은 `--only 38331-i10,38300-i00` 형태의 코드 목록을 붙인다. 출력 분할 깊이가 필요한 경우 `batch`의 `--split-depth` 또는 규격별 `--depth CODE=N`을 사용한다. 파일 경로를 직접 지정할 때는 `convert`에 같은 규격의 모든 파트를 넘긴다.
- 개별 입력을 직접 지정한 경우에는 그 입력의 구조 분석 JSON과 규격 출력 폴더를 `check_output.py`에 넘겨 확인할 수 있다.
- 변환 CLI의 실패 목록과 `_workspace/03_check_summary.json`을 함께 확인한다. 요청한 규격마다 새 변환 성공과 검사 `PASS`를 확인한다. 진단에는 요약이 가리키는 개별 보고서와 [변환 검사 절차](../../../plugin/skills/conversion-check/SKILL.md)를 활용한다. 실패한 출력은 후속 작업에서 완료본으로 취급하지 않는다.

## 참조 링크

링크 생성·갱신이 요청 범위에 있으면 검증된 `raw/`를 사용한다. 링크 CLI는 입력 코퍼스의 manifest를 모두 읽으므로, 실패한 변환의 잔여 출력이 있으면 먼저 해결하거나 검증된 입력을 별도 경로에 모아 처리한다. 재변환 뒤 링크를 갱신할 때는 규격 간 역참조도 갱신되도록 전체 코퍼스를 다시 링크한다. `linked/`는 CLI로 재생성한다.

```text
uv run --project plugin spec2md link raw -o linked --overrides _workspace/05_link_overrides.json
uv run --project plugin python plugin/skills/spec-linking/scripts/check_links.py linked --raw raw --json _workspace/05_link_check.json
uv run --project plugin python plugin/skills/spec-linking/scripts/mk_unresolved.py . _workspace/05_link_unresolved.html
```

링크 검사가 끝나면 마지막 명령으로 미해결 참조 점검·수정용 HTML을 만든다(템플릿 `unresolved_tpl.html`이 스크립트와 같은 폴더에 있어야 한다). 사용자가 HTML에서 원문을 확인하고 대상을 지정해 `_workspace/05_link_overrides.json`으로 저장하면, 세 명령을 다시 실행할 때 `--overrides`로 반영된다. 이 파일은 사용자가 확인한 판단이므로 임의로 만들거나 고치지 않는다. `warning: override not applied`가 나오면 보고에 함께 적는다. 링크 검사에서 `ERROR`가 나오면 생성 결과와 원문을 대조해 원인을 찾고 도구를 고친다. 검사기를 느슨하게 바꿔 통과시키지 않는다. 미해결 참조는 [링크 규칙](../../../plugin/skills/spec-linking/SKILL.md)에 따라 원문 근거와 함께 보고하고, 점검용 HTML 경로를 함께 알린다.

## 주제별 묶음

요청 시 변환 검사를 통과한 규격의 `manifest.json`과 필요한 조항을 읽고, [주제 분류 규칙](../../../plugin/skills/topic-grouping/SKILL.md)에 따라 `raw/{spec}/topics/topics.json`을 작성하거나 갱신한다. 기존 분류의 주제 ID는 유지한다. 아래 검사에 통과하면 주제 Markdown을 생성한다.

```text
uv run --project plugin python plugin/skills/topic-grouping/scripts/check_topics.py raw/38331-i10
uv run --project plugin spec2md topics raw/38331-i10
```

여러 규격에 걸친 현장 질문(예: 초기 접속 실패 지점, 빔 실패에서 RLF까지)은 규격마다 새 주제로 만들지 않는다. [시나리오 규칙](../../../plugin/skills/topic-grouping/references/scenarios.md)에 따라 `raw/scenarios.json`에 단계별로 규격·기존 주제 id·조항을 적는다. 새로 만들려는 규격별 주제가 기존 주제의 합집합과 같으면 만들지 않는다. 주제 ID를 없애거나 바꾼 뒤에는 시나리오도 검사한다.

```text
uv run --project plugin python plugin/skills/topic-grouping/scripts/check_scenarios.py raw --json _workspace/04_scenarios_check.json
```

## HTML 뷰어

사용자가 요청했을 때, 또는 `html/`이 이미 있는데 이번 작업에서 `linked/`·주제·시나리오가 바뀌었을 때 정적 HTML 뷰어를 다시 만든다. 위키를 고친 뒤 뷰어 갱신을 요청받은 경우도 같다. 결과는 `html/index.html`이고 file://로 열린다.

```text
uv run --project plugin spec2md html -o html
```

- 주제 페이지는 `spec2md topics`로 만든 `raw/{spec}/topics/*.md`가 있어야 나온다. `topics.json`만 있으면 위 주제 Markdown 생성 명령을 먼저 실행한다.
- 주제 본문과 조항 링크는 `linked/`에서 조립하므로 `linked/`가 없거나 `raw/`보다 오래됐으면 참조 링크 단계를 먼저 실행한다. 조항 페이지 없이 빨리 보려면 `--no-linked`를 붙인다(이때 위키·주제의 원문 링크는 열리지 않는다).
- 명령은 `html/`을 비우지 않는다. 주제를 지웠거나 id를 바꿨다면 `html/`을 지우고 다시 만든다. `html/`은 생성물이라 직접 고치지 않는다.
- 뷰어 자체(`plugin/src/spec2md/html_view.py`)를 고치면 `plugin/tests/test_html_view.py`를 포함해 `uv run --project plugin pytest -q plugin`을 통과시킨다.

실행한 단계별로 처리한 규격 수, 검사 통과와 실패, 규격별 파일 수와 크기 범위, 남은 경고와 정상으로 본 이유, 링크 결과(규격별 resolved·missing 수, 검사 ERROR 0 여부), HTML 뷰어 결과(실행한 경우, CLI가 출력한 topics·scenarios·wiki·linked 수), 산출물과 보고서 경로를 요약한다. `_workspace/`는 지우지 않는다.
