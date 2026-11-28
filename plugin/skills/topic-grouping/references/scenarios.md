# 시나리오: 규격을 가로지르는 질문

주제(`topics.json`)는 규격 하나 안의 개념 묶음이다. 현장 질문은 대개 여러 규격과 여러 주제에 걸친다. 예를 들어 "초기 접속은 어디서 실패했나?"에 답하려면 38.213 셀 탐색, 38.331 SIB1·RACH 설정, 38.321 랜덤 액세스, 38.331 RRC Setup을 순서대로 봐야 한다.

시나리오는 이런 질문에 답할 때 볼 주제와 조항을 절차 순서대로 가리키는 색인이다. 조항 본문을 복사하지 않고, 시나리오를 위해 규격별 주제를 새로 만들지도 않는다.

이유: 질문 하나마다 규격별 주제를 만들면, 같은 조항 묶음이 규격마다 기존 주제와 중복된다. 그러면 위키 ingest에서 같은 본문을 여러 번 읽게 된다. 2026-11-28 Codex 결과에서는 새 주제 44개 중 41개에 새로 묶인 조항이 하나도 없었다.

## 파일과 형식

`raw/scenarios.json` 하나에 모든 시나리오를 둔다. 규격 폴더 밖에 있어 `spec2md` 변환·링크 명령이 건드리지 않는다. 이들 명령은 `manifest.json`이 있는 폴더만 읽는다. `raw/`의 다른 파일과 달리 git이 추적한다. `topics.json`도 마찬가지다.

```json
{
  "release": "Rel-19",
  "scenarios": [
    {"id": "initial-access-and-random-access",
     "title": "NR Initial Access Failure Points",
     "question": "Where in the sequence from cell search to RRC setup can NR initial access fail?",
     "summary": "One-sentence scope.",
     "feature_areas": ["random-access-and-timing-advance"],
     "steps": [
       {"step": "Cell search and SS/PBCH block",
        "refs": [{"spec": "38213-j50", "topics": ["synchronization-cell-search"]},
                 {"spec": "38331-j40", "clauses": ["mib"]}]}
     ],
     "related": ["unified-access-control-barring"]}
  ]
}
```

| 키 | 필수 | 내용 |
| --- | --- | --- |
| `id` | 예 | kebab-case 영어. 규격별 주제 id와 같아도 된다. 같은 개념을 규격마다 묶은 주제가 이미 있으면 그 id를 쓴다 |
| `title`, `question` | 예 | 영어. `question`은 답이 아니라 질문 그대로 쓴다 |
| `summary` | 아니요 | 범위를 영어 한 문장으로 |
| `feature_areas` | 아니요 | `feature-taxonomy.md`의 기능 영역 id(또는 어느 규격의 주제 id). 위키 feature 페이지와 연결한다 |
| `steps` | 예 | 절차가 일어나는 순서(순서가 없으면 읽는 순서). `step`은 짧은 영어 이름이다. `refs`에 규격 코드와 `topics`·`clauses` 중 하나 이상을 둔다 |
| `related` | 아니요 | 이어서 볼 다른 시나리오 id |

## 작성 원칙

1. **주제 우선, 조항은 보조.** 기존 주제의 대부분이 단계와 관련 있으면 주제 id를 쓴다. 주제가 크고 일부만 관련 있으면 조항 번호를 쓴다. 예: 38.331 `measurements`는 140개 조항인데 측정 이벤트만 필요하면 §5.5.4.x를 쓴다. 같은 ref에서 이미 `topics`에 들어 있는 조항은 `clauses`에 또 쓰지 않는다(검사기 WARN).
2. **시나리오 때문에 규격별 주제를 만들지 않는다.** 기존 주제 어디에도 맞는 묶음이 없으면 `clauses`로 가리킨다. 규격별 주제는 그 규격 안에서 개념 단위가 될 때만 만든다(`SKILL.md`의 묶는 원칙).
3. **큰 컨테이너 IE는 정의가 실제로 그 안에 있을 때만 넣는다.** `CellGroupConfig`, `ServingCellConfig` 같은 IE는 수만 자다. 필드 몇 개를 언급할 뿐이면 넣지 않는다. 먼저 본문에서 해당 필드 이름이 가장 많이 나오는 조항을 찾는다.
4. **답을 쓰지 않는다.** 시나리오는 어디를 볼지만 정한다. 답은 위키가 `linked/`를 근거로 쓴다.
5. **id는 안정적으로 유지한다.** 위키 `answers/{id}.md`의 이름이 되기 때문이다.

## 검사

```
uv run --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_SKILL_DIR}/scripts/check_scenarios.py" raw --json _workspace/04_scenarios_check.json
```

| 구분 | 내용 |
| --- | --- |
| ERROR | id 형식·중복, `title`·`question`·`steps` 누락, 빈 `refs`, `raw/{spec}/manifest.json` 없음, `topics.json`에 없는 주제 id, manifest에 없거나 본문 파일이 없는 조항 |
| WARN | 같은 ref의 주제에 이미 들어 있는 조항, 정의되지 않은 `related`, 분류에도 어느 주제에도 없는 `feature_areas` |
| 크기 | 시나리오마다 조항 수와 글자 수(중복 제외)를 표시한다. 600,000자를 넘으면 `large`로 표시한다. 위키 ingest에서 단계별로 나눠 읽으라는 뜻이다 |

종료 코드는 0이 ERROR 없음, 1이 ERROR 있음, 2가 입력 오류다. `--json`은 단계별로 해석된 조항 파일 목록을 쓴다. 위키 ingest는 이 목록을 그대로 읽기 목록으로 쓴다.

규격별 `topics.json`을 고쳐 주제 id가 없어지면 시나리오 검사가 ERROR를 낸다. 주제를 고친 뒤에는 이 검사도 다시 실행한다.

## 위키에서 쓰는 방법

`llm-wiki` 스킬의 "시나리오 ingest"를 따른다. 시나리오 하나가 위키 `answers/{id}.md`(type `answer`) 페이지 하나가 되므로, 위키 SCHEMA를 바꿀 필요가 없다. 본문은 Question, Answer(단계별), Sources 순서다. `feature_areas`에 해당하는 feature 페이지가 있으면 거기서 링크한다.
