# spec2md

## 하네스: 3GPP 규격 → Markdown raw 변환

**목표:** 로컬 3GPP 규격 .docx를 LLM 위키 생성 전 단계의 조항·주제별 Markdown raw 파일(영어)로 충실하게 변환한다.

**호출 조건:** 3GPP 규격 변환, 변환 도구(spec2md) 개발·수정, 변환 결과 검사, 주제별 묶음, 재변환 관련 작업을 요청받으면 `spec2md:spec2md-orchestrator` 스킬을 사용한다. 단순 질문에는 직접 답해도 된다.

## 개발 환경

이 저장소는 마켓플레이스(`spec2md`) 루트이고, `plugin/`이 플러그인이다. 로컬 마켓플레이스 플러그인은 복사되지 않고 제자리에서 로드되므로 `plugin/` 수정은 `/reload-plugins` 후 바로 반영된다. 개발용 설치:

```
claude plugin marketplace add ./
claude plugin install spec2md@spec2md --scope project
```

사용자는 clone 없이 `claude plugin marketplace add CW-Nam/spec2md`로 설치한다(README 참고). 원격 설치본은 캐시 복사본이라 `plugin/.claude-plugin/plugin.json`의 `version`을 올려야 업데이트가 내려간다. `plugin/hooks/check_deps.py`가 세션 시작 때 uv가 설치돼 있는지 확인한다.

**의존성:** uv로 관리한다. 기준은 `plugin/pyproject.toml`(런타임: lxml, olefile / `dev` 그룹: python-docx, pytest)과 `plugin/uv.lock`이고, `uv run`이 Python ≥3.11과 `plugin/.venv`를 알아서 맞춘다. 패키지 추가·변경은 `plugin/`에서 `uv add 패키지==버전`(테스트 전용은 `uv add --dev`)으로 하고 uv.lock을 함께 커밋한다. `plugin/requirements.txt`는 uv 없는 사용자를 위한 pip 대안이라 같은 버전으로 맞춰 둔다.

**명령:**
```
uv sync --project plugin                                  # 의존성 설치 (plugin/.venv)
uv run --project plugin pytest -q plugin                  # 테스트 (pytest 설정이 plugin/pyproject.toml에 있음)
uv run --project plugin spec2md batch 3gpp-specs/ -o raw/      # 일괄 변환 (--only, --depth CODE=N, --split-depth)
uv run --project plugin spec2md convert 3gpp-specs/X.docx -o raw/   # 분할 규격은 파트 파일을 모두 넘김
uv run --project plugin spec2md link raw -o linked --overrides _workspace/05_link_overrides.json   # 참조 링크 사본(사용자 지정 대상 반영)
uv run --project plugin spec2md topics raw/{spec}/        # topics/topics.json → 주제 파일
uv run --project plugin spec2md html -o html            # 주제·시나리오·위키·linked 조항 정적 HTML 뷰어(file://로 열림, --no-linked로 linked 생략)
```
`--project`는 작업 폴더를 바꾸지 않으므로 `3gpp-specs/`, `raw/` 같은 상대 경로는 저장소 루트 기준이다. 검사 스크립트는 각 스킬의 `scripts/`에 있고 `uv run --project plugin python plugin/skills/.../scripts/X.py`로 실행한다 (check_output.py, check_all.py, check_links.py, check_topics.py, check_scenarios.py, lint_wiki.py). 스킬·에이전트 문서의 명령은 `uv run --project "${CLAUDE_PLUGIN_ROOT}" ...` 형식을 쓴다.

**데이터 흐름:** `3gpp-specs/`(원본 docx) → `raw/`(조항 md) → `linked/`(링크 사본) → `wiki/`. 모두 gitignore 대상이다. 예외로 사람이 고르는 `raw/*/topics/topics.json`과 `raw/scenarios.json`은 추적한다. 재변환은 `clauses/`·`media/`·`manifest.json`만 지우므로 이 파일들은 제자리에 남는다. `raw/`와 `linked/`의 나머지는 생성물이라 직접 고치지 않고 재생성한다. 위키는 `linked/`만 인용한다. `_workspace/`는 에이전트 작업 파일이고 `01_analyst_*.md`만 추적한다. 여러 규격에 걸친 질문은 `raw/scenarios.json`(시나리오: 단계별로 규격·주제 id·조항을 가리킴)에 두고, 규격별 주제로 복제하지 않는다.
출력 형식의 기준은 `plugin/skills/spec-md-conversion/references/output-contract.md`다.

**변경 이력:**
| 날짜 | 변경 내용 | 대상 | 사유 |
| --- | --- | --- | --- |
| 2026-11-25 | Harness v2로 처음 구성 | 전체 | - |
| 2026-11-25 | 분할 규격(`_cover`, `_s00-07` …) 병합 규칙, 제목 해석 규칙(문자 접미 번호·번호 깊이 level·H6·오타 보정), 본문 규칙 보완(TH/TF, 파이프 표 조건, 첨자, OLE 수식 LaTeX 복원) | output-contract.md, inspect_docx.py, check_output.py, check_all.py | 첫 일괄 변환(38개 규격) 형식 분석·검사 결과 |
| 2026-11-26 | 플러그인 구조로 이동(plugin/), 경로 변수화 | 전체 | 배포·위키 확장 |
| 2026-11-26 | link 명령·spec-linking·llm-wiki 스킬·wiki-editor 에이전트 추가 | plugin/ | 참조 링크·위키 단계 |
| 2026-11-26 | 마켓플레이스 이름 spec2md-local → spec2md, SessionStart 의존성 확인 훅, 원격 설치 안내, v0.3.0 | marketplace.json, plugin/hooks/, README.md | clone 없이 GitHub에서 설치 |
| 2026-11-26 | uv로 의존성·실행 관리(uv.lock, `dev` 그룹, 스킬 명령 `uv run --project`), 훅은 uv 설치 확인, v0.4.0 | plugin/pyproject.toml, plugin/uv.lock, plugin/hooks/, 스킬·에이전트, README.md | 시스템 Python에 의존성이 없어도 스킬이 실행되게 |
| 2026-11-26 | 원본 규격 폴더 `specs/` → `3gpp-specs/` 이름 변경 (check_all.py `--specs` 기본값 포함), v0.4.1 | .gitignore, 문서·스킬·check_all.py | 폴더 용도를 이름에서 분명히 |
| 2026-11-27 | 기능 영역 분류(`feature-taxonomy.md`, 이전 nr-3gpp-wiki의 W01~W23-35) 추가, 규격 간 같은 개념에 같은 주제 id를 쓰는 원칙 | plugin/skills/topic-grouping/ | 규격마다 주제 id가 달라 위키 feature 페이지로 모으기 어려움 |
| 2026-11-27 | 링크 해석 보강(캡션 표기 변형·NBSP·제목 캡션, 대소문자만 다른 번호, 본문 없는 조항의 글자 접미 조항, TS 없는·붙여 쓴 규격 지시, 문맥으로 모호 해소와 `~n` 앵커), `void` 상태, `--overrides` 사용자 지정 대상과 점검 HTML 수정 기능, 제목 규칙(`A.1:` 콜론, `Header N` 스타일), check_all이 inspect_docx.py 변경 시 구조 분석 갱신 | link_*.py, check_links.py, mk_unresolved.py, unresolved_tpl.html, headings.py, inspect_docx.py, check_all.py, output-contract.md, 스킬 문서 | Codex 원문 대조(`_workspace/05_link_unresolved_docx_review.html`) 결과 |
| 2026-11-27 | 분할 파트 숫자 접두(`_0_`…`_21_`) 정수 정렬, 첫 조각이 여러 성분인 갈라진 번호 오타(`10.1. 38A.1`, `A.6. 11.3.1.3`) 보정, SA2·SA3 규격(23122, 23401, 23501, 33401, 33501)과 38133 추가 | reader.py, convert.py, cli.py, headings.py, inspect_docx.py, check_all.py, output-contract.md | 38133-j60 파트 22개 순서 뒤섞임, 원문 오타 제목 |
| 2026-11-27 | 변경 이력 부속서(Change history)를 변환하지 않음(`skipped`에 기록), 검사기가 원본 개요·표 수에서 제외(`tables.change_history`), SA2 23502·23503 추가, 링크 해석에서 번호와 뒤쪽 지시 사이의 괄호 제목(`clause 5.5.1.2.2 (S1-based handover, normal) in TS 23.401 [13]`) 건너뜀, v0.5.0 | convert.py, check_output.py, inspect_docx.py, link_refs.py, output-contract.md, topic-grouping/SKILL.md, test_convert.py, test_link_refs.py, plugin.json | CR 목록은 위키 raw에 불필요(사용자 요청), 23502에서 다른 규격 참조를 자기 규격으로 잘못 해석 |
| 2026-11-28 | 규격을 가로지르는 시나리오 층(`raw/scenarios.json`, `check_scenarios.py`, `references/scenarios.md`), 위키 시나리오 ingest(`answers/{id}.md`), v0.6.0 | topic-grouping/, llm-wiki/SKILL.md, orchestrator SKILL.md, test_check_scenarios.py, AGENTS.md, README.md, plugin.json | Codex AS 주제 44개 중 41개가 기존 주제의 재조합이라 위키에 같은 본문이 중복됨 |
| 2026-11-28 | `.gitignore`에서 `raw/*/topics/topics.json`·`raw/scenarios.json`만 추적. Codex가 만든 규격별 질문형 주제 37개와 같은 규격 안의 완전 중복 주제 6개 제거(시나리오와 `related`로 대체) | .gitignore, CLAUDE.md, AGENTS.md, README.md, raw/*/topics/topics.json | 사람이 고른 매니페스트가 버전 관리되지 않음, 같은 본문 중복 |
| 2026-11-28 | `spec2md html` 명령 추가: 주제(`raw/*/topics`)·시나리오·위키·linked 조항을 정적 HTML 뷰어로 변환(목록 페이지·제목 검색·표/링크 이동, emf/wmf 그림은 안내 문구로 대체). 주제 본문은 linked/ 조항 사본으로 조립(참조 링크 유지), `$…$` 수식은 KaTeX(CDN)로 렌더링(mdit-py-plugins로 `\{` 등 이스케이프 보존). markdown-it-py·mdit-py-plugins 의존성, 출력 `html/`은 gitignore, v0.7.0 | plugin/src/spec2md/html_view.py, cli.py, pyproject.toml, uv.lock, requirements.txt, test_html_view.py, plugin.json, .gitignore | 주제·위키를 위키 단계 없이 브라우저로 읽기 |
| 2026-12-01 | 규격 다운로드 스킬을 `.agents/skills/`(Codex 전용)에서 `plugin/skills/3gpp-spec-download/`로 옮김(`${CLAUDE_SKILL_DIR}` 경로, `--output 3gpp-specs` 안내). Claude·Codex 오케스트레이터 동기화: 양쪽에 원본 다운로드 경로, Claude 쪽 `check_all.py --specs 3gpp-specs` 오기 수정·`check_scenarios.py`·overrides 취급 규칙, Codex 쪽 위키 인계·링크 ERROR 처리·보고 항목. v0.8.0 | plugin/skills/3gpp-spec-download/, plugin/skills/spec2md-orchestrator/SKILL.md, .agents/skills/spec2md-orchestrator/SKILL.md, AGENTS.md, README.md, plugin.json | Claude Code에서 다운로드 스킬을 쓸 수 없었고, 두 오케스트레이터 내용이 어긋남 |
| 2026-12-01 | 두 오케스트레이터에 HTML 뷰어 단계 추가(Claude 4.5단계·Codex「HTML 뷰어」절): `spec2md html` 실행 조건(요청 시, 또는 `html/`이 있고 linked·주제·시나리오가 바뀐 경우), 선행 조건(`spec2md topics` 주제 파일, 최신 `linked/`), `html/`을 비우지 않으므로 주제 삭제·id 변경 시 지우고 재생성, 보고 항목. 트리거 문구 추가, v0.8.1 | plugin/skills/spec2md-orchestrator/SKILL.md, .agents/skills/spec2md-orchestrator/SKILL.md, plugin.json | HTML 뷰어 명령은 있으나 어떤 스킬도 다루지 않아 요청 시 호출되지 않음 |
