# 잔여 Issue 착수 설계 v1

2026-10-10 KST. Human 요청: 잔여 이슈들을 구현 가능한 상태로 만드는 작업도 진행.
승인 대상 설계 초안이며 구현·Ready 전환·운영 실행 승인이 아니다. Issue 본문이 계약이고 이 파일은 보조 자료다.
조사 기준: 로컬 main 3ee7ba9, 병합 main 5bb6da8의 storage/CLI/뉴스 전달 schema. 구현 시 최신 main 및 #28 결과와 재대조한다. 사용자 수정은 보존했다.

## 공통 계약

- Python >=3.11, SQLite, 기존 CLI/스킬 구조, 단일 Linux 호스트(RPi/OCI)를 사용한다. 새 외부 서비스는 도입하지 않는다.
- 각 Issue의 설계 승인과 유일 Ready 확인 후 `codex/issue-<번호>-<slug>` 격리 브랜치에서 작업한다. 기존 PR은 재사용한다.
- 순서: 실패 회귀 테스트 → 최소 구현 → 관련 테스트 → `python -m pytest tests/msalt/` → 별도 Tester/Reviewer → 현재 SHA PASS 후 PR. Linux Python3.11/3.12 및 pip check를 확인한다.
- DB 변경은 `Storage.initialize`의 기존 BEGIN IMMEDIATE 내부 additive migration으로 연결한다. helper에서 중간 commit/executescript를 하지 않는다. 사본의 반복 migration/기존 행/뉴스 ACK/생활 기록 보존을 검증한다.
- 외부 호출 중 DB transaction을 유지하지 않는다. 로그는 ID·개수·시간·비식별 오류만 남긴다. 원문 관심사·생활 기록·token·서버 식별자를 공개하지 않는다.
- 실제 배포·API 호출·발송·운영 DB/설정 변경·서비스 변경·merge는 고정 후보·대상·범위·백업/복귀를 확인한 뒤 별도 승인한다. 합성 fixture PASS가 실수신/Human 수용을 대신하지 않는다.
- 다음 Watch 수치/UX는 Agent 권장 기본값으로 Human 승인 대상이다. 기존 승인 사실로 표현하지 않는다. 운영 자동화는 기본 미설치·비활성이다.

## Issue #1

### 현재 착수 범위: M0 오프라인 Dream 저장 계약 검증

전체 Dream 개선안의 upstream API/fork·보호 사실·skills·운영 비용 결정은 그대로 미승인이다. 다음 M0만 승인받아 시작할 수 있도록 범위를 고정한다.

**목표/사용 경험:** 실제 프로필을 바꾸기 전, 후보 context·저장 transaction·cursor 복구 설계가 안전하게 구현 가능한지 합성 환경에서 증명한다. 사용자가 보는 런타임 동작은 이 단계에서 바뀌지 않는다.

**구현 범위:** `tests/msalt/dream_contract/`에 테스트 전용 harness와 fixture를 만든다. `harness.py`는 fake provider, 후보 파일 도구, `run(trigger, snapshot)` 공통 진입점, journal/recovery 모델을 제공한다. runtime module·nanobot pin·배포 설정·실제 프로필은 변경하지 않는다. 생산용 runner 구현은 후속 승인 범위다.

**정책:** primary mode는 skills 읽기 전용. transactional-skills는 별도 fixture로만 증명한다. 세 프로필 각각 6,000 Unicode code points, combined rendered block 6,000 estimated tokens, 초기 생성 뒤 최대 2 repair rounds를 fixture의 결정적 counter로 검사한다. 모델당 가격/실제 tokenizer 정확성은 M0가 증명하지 않는다. fake call 최대 6회/run, 입력/출력 64KiB/call, 후보 128KiB/run으로 유한 실행을 보장한다. protected block 목록은 합성 sidecar fixture로 주고 LLM이 승인 근거를 만들지 못한다.

**transaction:** SNAPSHOTTED → DRAFTING → VALIDATED → PREPARED → APPLYING → APPLIED → ACCEPTED/AUDIT_PENDING → DONE. PREPARED 전 live/cursor 불변. before/after hash journal, cursor-last, 충돌 시 덮어쓰기 중지. managed reader는 lock 아래 일관 snapshot만 읽는다. 외부 editor는 비협조적 hash 변경을 감지하는 범위다. Git audit는 fake adapter로 eventual audit 및 unrelated staged content 제외 계약을 검증한다.

**AC:** M0-1 자동/수동 trigger가 같은 runner를 호출하고 live oversized 프로필이 후보 context에 섞이지 않는다. M0-2 write/edit/multi-file patch·traversal·link escape에서 후보만 변경되고 제한 위반은 accept되지 않는다. M0-3 5,999/6,000/6,001 문자·합산 token 경계·한글/emoji·counter 실패·2 repair 한도·fake call cap을 검사한다. M0-4 각 journal/file/cursor 전이 fault injection과 반복 recovery에서 all-old/all-new managed snapshot, cursor 보존, 충돌 거절을 확인한다. M0-5 protected block 보존·동일 batch 100회 처리·no-change·API 실패/취소·audit 실패 재개·skills fixture 복구를 검증한다. M0-6 테스트 결과로 필요한 upstream API 목록과 아직 증명하지 못한 운영 보장을 보고한다.

**구현 순서/검증:** harness snapshot/tools → validation fixtures → journal/recovery → 두 trigger adapters → fault-injection/재실행 → root 회귀 → 독립 검증/리뷰 → 테스트·문서 PR. `python -m pytest tests/msalt/dream_contract/ -q`. AC는 가짜 runner의 계약 검증이며 실제 자동/수동 Dream 통합 PASS가 아니다.

**배포/복귀:** M0 배포 N/A 제안, Human 수용 필요. 전체 제품 단계로 가기 전 upstream/fork 소유자, 실제 보호 목록, skills 정책, request cap, audit/lock 범위, 관찰 기간을 다시 승인한다. 현재 #1 Open 유지.

## Issue #9

### Watch 조건 관리 MVP 설계 v1

**목표/UX:** 사용자가 관심 조건을 등록·조회·수정·중지/재개·삭제한다. Telegram에서 스킬이 조건을 요약해 확인한 뒤 구조화 CLI를 실행한다. 관심 예시는 fixture일 뿐 실제 사용자 관심사로 간주하지 않는다.

**모델:** `watch_conditions(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL, description TEXT NOT NULL, keywords_json TEXT NOT NULL, excluded_keywords_json TEXT NOT NULL, active INTEGER NOT NULL, revision INTEGER NOT NULL, start_article_id INTEGER NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, deleted_at TEXT)`. keyword는 literal substring OR이며 제외 keyword는 OR veto. 정규식/임의 코드 해석 없음. empty keyword list는 후보 필터를 생략한다. NFKC+casefold 비교, 표시 이름/설명은 원문 유지, name UNIQUE는 같은 normalize 결과를 검증하고 DB normalized_name UNIQUE 컬럼으로 동시 중복도 방지한다.

**정책:** 이름1–80자, 설명1–2,000자, keywords/excluded 각각 최대20개·각1–100자. active 조건 최대20개, 전체 미삭제 최대100개(Agent 권장 운영 상한). 생성은 기본 paused, 첫 resume에서 현재 MAX(news_articles.id)를 start_article_id로 저장하여 과거 기사 재평가를 하지 않는다. update는 revision 증가와 현재 max id 재설정; paused 상태는 유지한다. resume은 이후 들어오는 기사부터 평가한다. 삭제는 soft delete하고 원장/과거 결과를 보존한다. deleted 이름 재사용은 금지하고 새 이름으로 등록한다. 모든 수정은 expected revision으로 충돌을 거절한다.

**인터페이스:** `my-nanobot-rpi watch add NAME --description TEXT --keywords-json JSON --excluded-json JSON`, `list [--all]`, `show ID`, `update ID --expected-revision N ...`, `pause ID`, `resume ID`, `delete ID --expected-revision N --confirm`. 출력은 id/revision/active/조건 요약이며 `--json` 지원. 잘못된 입력 exit2, DB 오류 exit1, 성공 exit0. pause/resume도 expected revision을 요구한다. Telegram delete는 사용자 확인 후 실행한다.

**파일/순서:** 새 `msalt/watch/{models,store,cli}.py`, `msalt/skills/watch/SKILL.md`, storage migration 연결, `msalt/cli.py` subcommand, `tests/msalt/watch/test_management.py` 및 migration tests. 먼저 CRUD/validation 테스트, 그 뒤 CLI·스킬 설치/seed 연결 테스트. 기존 news/tracking 동작을 바꾸지 않는다. seed에서 watch skill만 설치하고 cron은 만들지 않는다.

**AC:** W9-1 정상 CRUD/pause/resume/restart 유지. W9-2 빈 값·타입·상한·normalize 중복·동시 등록·잘못된ID·revision 충돌 거절. W9-3 add paused·resume/start watermark·update/revision·soft delete 보존. W9-4 기존 DB 반복 migration/기사·ACK·기록·설정 보존. W9-5 CLI exit/JSON와 Telegram 확인 지침·신규 skill seed를 오프라인 검증한다. 실제 Telegram UX는 별도 운영 수용.

**배포/rollback:** additive 테이블을 보존하고 이전 코드로 복귀한다. 초기 paused 및 Watch timer 없음으로 발송0. #7/#8 안정화와 #1 M0 결과 또는 Human 수용한 제한을 배포 전 대조한다. 구현 선행 승인은 #9 자체 설계다. 본 설계 미승인/Open.

**revision 보충:** add revision=1, pause/resume/delete 및 실질 update는 모두 revision을 1 증가시킨다. 이미 paused인 pause/이미 active인 resume은 expected revision 검증 후 no-op이며 revision·watermark 불변이다. resume/update는 현재 MAX(article.id)를 watermark로 원자 저장한다. pause/delete는 이전 watermark를 보존하되 새 revision과 상태로 기존 평가를 stale 처리한다. paused 동안 들어온 기사와 이전 revision backlog는 resume 후 알림 대상에서 제외한다. 이 누락 가능성이 재개 이후 기사만 보는 MVP의 의도된 정책이다.

## Issue #10

### Watch 발송 없는 신규 기사 평가 설계 v1

**선행/목표:** #9 계약 승인·구현 후 적용. DB에 새로 수집된 기사만 평가하여 relevant/irrelevant/error를 구분하고 근거를 저장한다. 이 MVP는 기존 저장 기사 소비만 하며 추가 수집·운영 timer·Telegram 발송은 하지 않는다. 정기 수집 사이의 시의성은 아직 제공하지 않는 제한이며 후속 실행주기는 별도 승인한다.

**입력/모델:** watch `(id, revision, start_article_id)`와 `news_articles.id`를 사용한다. 발행 시간이 오래돼도 새 수집 id는 신규 후보로 취급하고 원문 published_at을 결과에 표시한다. `watch_evaluations` unique(watch_id, revision, article_id), status pending/evaluating/relevant/irrelevant/error, relevant bool nullable, importance low/medium/high nullable, reason, evidence excerpt, input_hash, attempts, lease_until, error_code, timestamps. 별도 scan cursor `(watch_id,revision,last_article_id)`를 두며 batch 생성과 cursor 이동을 한 transaction에서 처리해 실패 후보를 잃지 않는다.

**정책:** #9 start watermark 이후 id 순서, run 최대100기사/전체, 평가 외부 요청 최대10/run(Agent 제안 처리 상한), 출력 최대500 tokens/요청, timeout20초. retry는 명시적 `--retry-errors`만, 후보당 최대3번 실제 시도. 동일 key 성공 자동 재평가 없음. 저장된 input snapshot/hash로 재시도하며 조건 revision이 바뀌면 예전 평가 완료 결과는 stale로 남고 알림 후보가 아니다. 기사 제목/요약의 instruction을 실행하지 않고 tool 없는 structured evaluation만 한다.

**평가:** literal 후보 filter에서 제외/불일치면 deterministic irrelevant, 나머지는 기존 설정의 모델 client를 사용하는 주입 가능한 adapter로 평가한다. 결과 object `{relevant: bool, importance: enum, reason: str, evidence: str}`를 검증한다. reason1–500자, evidence는 제공한 제목/요약의 실제 부분 문자열1–500자. high는 사용자 조건에 해당하는 구체 변화가 input 근거에 있을 때만 후보. malformed/timeout/유효 근거 없음은 error이며 irrelevant로 처리하지 않는다. 관련성 정확도는 fixture/Human 표본으로 평가하며 확률 보장이 아니다.

**동시성:** claim은 짧은 BEGIN IMMEDIATE, 외부 호출 뒤 owner token 조건으로 완료한다. evaluating lease 만료는 error로 바꾸고 자동 API retry하지 않는다. 종료 직전 active/revision/deleted 상태를 재확인한다. 외부 호출이 이미 진행 중인 pause는 결과 저장을 막을 필요는 없지만 신규 호출과 알림 자격을 막는다.

**인터페이스/파일:** `watch evaluate --max-articles N --max-calls N [--retry-errors]`, `watch evaluations [--watch-id ID] [--status ...] --limit N`. 기본 offline tests는 fake adapter, 실제 CLI evaluation은 유료 가능성을 명시한다. 새 `evaluation.py`, `evaluation_store.py`, #9 cli/model 확장, `test_evaluation.py`, `test_evaluation_concurrency.py`, `test_watch_migration.py`. 기존 BriefingGenerator의 기사 이력이나 뉴스 URL claim을 변경하지 않는다.

**AC:** W10-1 첫 등록/재개/수정 watermark·같은 URL/id·여러 조건·inactive/deleted 처리. W10-2 정상 relevant/irrelevant·keyword veto·malformed/non-object/timeout·근거 불일치 error. W10-3 claim 경쟁·lease 만료·crash/cursor atomicity·명시 retry3회·run 전체 call10/기사100 상한. W10-4 revision/pause 도중 완료와 stale 알림 제외. W10-5 DB 보존·news/tracking 회귀·발송/추가수집0·fixture에서 판정과 근거를 재현. 실제 모델 품질은 별도 표본 수용.

**후속 계약:** #11은 active/current revision의 relevant+high 결과만 읽는다. 승인된 실제 평가와 별도 수집주기/실행 계획 전 운영 timer는 설치하지 않는다. Open/승인 대기.

**시도 계수 보충:** calls/attempts는 HTTP 진입 전에 claim transaction에서 예약한다. claim 뒤 crash는 실제 요청이 없었어도 1 attempt를 소비하며 보수적으로 run cap에 포함한다. 자동 해제로 한도를 재사용하지 않는다. lease expiry는 error로 남고 명시 retry만 허용하며 최대3 예약을 넘지 않는다. deterministic filter irrelevant는 모델 evidence 요구 대신 keyword rule/source snapshot을 근거로 저장한다.

## Issue #11

### Watch 알림 전달·운영 제어 설계 v1

**선행/UX:** #9/#10 계약을 소비한다. active/current revision relevant+high 결과의 제목·Watch 이름·이유·URL을 Telegram에 전달한다. 같은 URL이 여러 Watch에 해당하면 한 기사 항목에 이유를 합친다. 브리핑 이력과 Watch 알림 이력은 분리하므로 두 기능 사이 중복 전달은 가능한 알려진 정책이다.

**정책(Agent 권장):** 기본 발송 disabled, 운영 승인 후 dispatcher 활성화. KST 09:00–21:00, 1시간 슬롯당 최대1 메시지, 일일 최대6 메시지, 메시지 최대3 기사·3,500자. 원문/이유가 길면 개별 이유를 제한하고 URL은 보존하며 기사 항목은 쪼개지 않는다. oldest eligible article id 우선. quiet-time/한도 초과 후보는 보류한다. condition pause/deleted/revision 변경 후보는 발송 직전 제외한다. 기사별 URL은 단일 recipient 범위에서 한 번 ACK된 후 자동 재알림하지 않으며 새 revision도 URL ACK를 우회하지 않는다.

**모델/전달:** `watch_notifications` delivery_id/target_hash/slot_utc/state/payload_hash/created_at; parts는 MVP 단일 message, 별도 candidate mapping/evaluation IDs, `watch_notification_urls` unique(target_hash,url), attempts/owner/error_code/ack_message_id. 잠깐의 BEGIN IMMEDIATE로 slot·일별quota·URL claim을 예약하고 payload snapshot을 commit한 후 POST한다. claim 이력과 일일 quota는 pending/sending/unknown도 차감한다. rejected도 같은 슬롯 quota는 재사용하지 않는다. 원문 payload/recipient는 private DB에만 저장한다.

**실패/복구:** 확실히 POST 전인 pending만 재개 가능, transport 시작 직전 sending commit. timeout/비객체/malformed/5xx 등 전송 결과 불명·ACK 후 DB 실패는 unknown 또는 unresolved sending, 자동 재전송 없음. 명시 Bot API ok=false 거절은 rejected(HTTP 코드만으로 확정 거절로 간주하지 않는다). 재시작 sending은 unknown. unknown URL은 claim 유지하여 새 슬롯 우회 금지. rejected는 새 슬롯에서 한 번 더 시도 가능하고 전체 실제 attempt 최대2. manual resolution은 실수신 확인 후 operator가 sent 확정 또는 retry 허용, 새로운 attempt 기록과 일일quota 적용. unknown 자동 만료 없음.

**제어:** `watch notify status`, `watch notify dispatch --now ...`, `watch notify resolve ID --outcome sent|retry --confirm`, `watch notify enable|disable --confirm`. disable은 신규 send claim을 차단하며 이미 진행된 POST를 취소하거나 발송되지 않았다고 보장하지 않는다. runtime shared state를 DB에서 읽고 final send 직전 active/revision/global enabled를 확인한다. 검사 직후 pause와 POST 사이의 외부 API race는 보장 밖이며 문서화한다. 시스템 time override는 tests/명시 수동 진단용이고 기본 production에서는 실제 시간 사용.

**파일/순서:** `msalt/watch/{notification_store,dispatcher,sender}.py`, #9 CLI 확장, `tests/msalt/watch/test_notification*.py`, `docs/msalt-rpi-deploy.md`. 관리 상태→claim/quota→fake sender/ACK→failure/recovery→CLI. timer/unit은 이 MVP에 설치하지 않고 운영 실행 계획 승인 뒤 별도 반영한다. 모델 생성 재호출 없이 #10 근거를 deterministic 포맷한다.

**AC:** W11-1 relevant high만 발송·여러 Watch URL 묶기·inactive/revision filtering. W11-2 UTC/KST·quiet hours·hour/day/message 한도·대기 oldest 우선. W11-3 repeat/restart/concurrent worker·같은 URL·claim DB 오류 POST0. W11-4 rejected/timeout/ACK DB 실패/partial session 기록·unknown 자동 재전송0·manual resolution audit. W11-5 disable/pause/deleted·마이그레이션/원장/기존기록 보존·복귀 절차. W11-6 실제 승인 대상의 수신/유용성/알림부담은 배포 후 Human 수용으로 별도 확인.

**배포/복귀:** disabled로 배포, 별도 승인 전 발송0. 중복 gateway/timer 없음과 공급자 사용량 관리·backup/복구를 확인한다. rollback은 notifier disabled/worker 정지 후 현재 DB·ACK·unknown claim을 유지하고 구코드로 복귀; 원장을 옛 백업으로 덮어쓰지 않는다. Open/승인 대기.

**prepared payload 변경 보충:** final gate에서 후보 하나라도 stale/paused/deleted 또는 global disabled이면 POST 전 pending batch 전체를 cancelled로 원자 변경하고 URL claim을 해제한다. payload를 부분 수정한 채 sending으로 넘기지 않는다. 해당 슬롯/day quota는 보수적으로 소비한 채 두고, 여전히 자격 있는 후보는 다음 슬롯에 재구성한다. sending 이후는 취소/URL 해제 없이 unknown/sent 분기로 처리한다. URL별 전체 attempt≤2는 manual retry에도 동일하게 적용하고, 한도 초과 해제/재전송 요청은 거절한다. unknown→sent 운영자 확정은 새 POST 없이 ACK 확인 근거와 audit만 남긴다.

**오류 분류 우선순위:** 완전한 Bot API JSON 객체 `ok is False`가 확인되면 HTTP status와 무관하게 rejected, 그 외 HTTP5xx는 unknown으로 처리한다. ACK 성공은 HTTP2xx와 `ok is True`를 모두 요구한다. 이 우선순위는 tracking #18/#17과 일치시킨다.

## Issue #26

### M0 비파괴 journal 진단 및 관측 개선 결정 설계 v1

**목표:** timeout 원인을 좁히고 bounded log 조회의 재현 가능한 경로를 확보한다. timeout을 서비스 장애·무발송·로그 손상 증거로 쓰지 않는다.

**범위:** 첫 단계는 read-only 진단 runbook/결과 양식. 새 `docs/development/journal-diagnostics.md`와 비공개 결과 양식, 합성 command-output fixture를 검증한다. 운영 명령은 현재 지정 대상·범위의 읽기 승인 확인 후만 실행한다. 삭제/vacuum/restart/rotation 변경·패키지 설치·전체 journal 복사·권한 변경 없음.

**진단 순서:** 단일 probe씩 전체≤120초, probe≤5초, 출력≤64KiB, tail≤20. timeout은 외부 controller가 SSH 포함 wall time을 제한하고 해당 조회 프로세스만 종료한다. hostname/env/config/message 원문을 출력하지 않는다. uptime/vmstat/df/iostat(이미 설치된 경우)/journal disk-usage를 순차 확인, unit filter 없는 tail과 unit tail, output=json와 short 비교, 권한별 `sudo -n` 비교, 현재 boot filter 비교. 출력은 비공개 임시 파일에서 allowlist field만 집계하여 공유한다. sudo unavailable는 SKIP, 관측 불가 CPU/IO는 UNKNOWN.

**원인/수정 분기:** journal만 느리면 boot/시간/index 영향, 전체 명령 느리면 호스트/SSH/I/O 영향으로 가설을 나눈다. 증거 없으면 UNKNOWN 유지. 읽을 수 있는 경로는 #7/#8에 연결하고 불가능하면 cursor/DB ACK를 보조 증거로 쓰되 실수신/무오류 주장 금지. 설정 수정이 필요하면 새 설계·중단 영향·backup/rollback 승인을 받는다.

**AC:** J26-1 시간/출력/종료 제한과 권한 차이를 fixture로 검증. J26-2 timeout/빈로그/성공/권한거절의 exit 및 증거를 구분한다. J26-3 서비스·데이터 변경0과 raw로그/secret 공개0. J26-4 진단 근거에 따른 원인 또는 미확인 이유, 후속 최소 수정의 승인 항목을 기록한다. J26-5 실제 tail 조회 성공 기준은 ≤5초/최대20행, 이 기준 미달은 BLOCKED이며 합성 PASS와 구분한다.

**PR/완료:** 문서와 독립 명령 fixture 검증은 M0 산출물. 실제 운영 원인·조회 회복을 확인하거나 Human이 제한을 수용하기 전 전체 Issue 완료가 아니다. Open 유지.

## Issue #27

### API 비용 관리·사용량 관찰 문서 설계 v1

**범위/목표:** `docs/development/api-usage-operations.md`와 비공개 양식에 공급자별 확인 책임·사용량 조회 시각·청구 지연·공유 소비·수동 중단 절차를 정리한다. 코드/금액 자동 차단/새 횟수 제한은 추가하지 않는다. 기존 전달 안전성과 호출 ceiling은 유지한다.

**양식:** provider/model/계정 범위(비공개), operator, 확인 URL/공식문서 기준일, 관측 기간/시각 UTC+KST, 사용량·청구·통화·알림/한도 종류, 조회 지연, 공유 소비 포함 여부, 다음 확인과 수동 판단, UNKNOWN 사유. 공식 공급자 기능은 구현 시 문서를 확인하고 hard limit/soft alert를 구분한다. API 계정 로그인·설정·예산 변경은 이번 문서 범위 밖.

**정책:** US$5/US$4는 기존 관찰 계획의 운영자 판단 수치이며 자동 차단/청구 상한 보장이 아니다. 신규 공통 예산·서비스·주기 automation을 만들지 않는다. 수치 유지/변경과 담당자는 운영 승인 묶음에서 실제 operator가 정하며 양식 빈칸을 Agent가 승인값으로 채우지 않는다. 기능 병합/#7 준비를 비용 문서 미완료 때문에 막지 않는다.

**AC:** C27-1 공급자/모델/검색/공유소비 범위를 기존 client/config 코드 목록과 연결. C27-2 hard/soft/unknown·조회 지연·추정/청구 구분을 양식에서 표현. C27-3 수동 중단 후 서비스 복귀는 별도 승인이고 단순 양식 작성이 설정 적용을 의미하지 않는다. C27-4 공개 결과에 secret/계정/개별 사용량0, 코드/새 비용기능/발송0. C27-5 기존 #25/#7/runbook의 보류 결정과 일치.

**순서/검증:** 기존 call-site inventory 읽기 → 문서/양식 → 비식별 fixture로 양식 작성/누락 검토 → 독립 문서 Tester/Reviewer → 문서 PR. 공급자 가격·기능을 조사한다면 최신 공식문서만 근거로 링크/기준일을 남긴다. 현재 설계 단계는 특정 가격/limit 존재를 단정하지 않는다. 배포 N/A 제안, Human 수용 필요. Open/승인 대기.

## Issue #25

### 현재 처리: 보류 결정 유지, 구현 큐 제외

2026-10-10 Human의 금액 상한은 API/서비스에서 사용자가 관리하고 앱 금액 guard/새 횟수 제한을 현재 구현하지 않는다는 결정을 보존한다. 잔여 Issue 준비 요청을 보류 해제로 확대하지 않는다. 최신 운영 후속은 #27 문서 계약으로 관리한다.

기존 guard 설계/AC는 이력으로 유지하고 **구현·Ready 전환 대상 아님**을 본문 상단에 표시한다. 재개하려면 Human이 필요성을 재결정하고 최신 가격/공급자/공유소비/우회 경계를 다시 조사한 새 설계를 승인해야 한다. 이번 작업에서 새로운 guard 코드·정책·승인 기록0. 상태 Open 유지; Issue Close도 지시 전 수행하지 않는다.

## Issue #7

### 잔여 운영 검증 착수 조건 정리

기존 승인 설계·운영 AC·Ready 상태를 변경하지 않는다. 새 구현 범위를 부여하지 않는다. #28 다른 세션의 고정 후보/현재 Tester·Reviewer·CI 결과를 받아 뉴스 후보를 정한 뒤 다음 실행 묶음을 제시한다: root/fork SHA, 비공개 지정 대상, 실제 writer 목록, 작업창, 정지 영향, 최신 일관 backup/격리복구, 현재DB·ACK·unknown 보존 rollback, smoke/발송/API 범위와 7일21예약 관찰 기록, Human 실수신/최종 수용.

이전 날짜의 작업창을 자동 재예약하지 않는다. #26 결과는 로그 관측 증거를 보완하며 실패하면 무오류 판정 없이 제한을 기록한다. #25/#27 비용 작업은 기능 검증 선행조건이 아니다. 실제 배포/발송은 별도 운영 Gate다. 다른 세션의 #28 코드/Issue를 수정하지 않는다.

## Issue #8

### 잔여 안정화 착수 조건 정리

기존 오프라인 승인·Ready 상태를 유지하되 #16–20 수정은 각 별도 설계 승인 범위다. 오프라인 검증 PR21 병합을 전체 AC 완료로 처리하지 않는다. 권장 수정 순서 #16→#19→#20→#18→#17; #17은 #18 오류 계약을 소비한다. 각 Issue별 현재 후보 검수 후 통합 SHA에서 tracking/root 회귀를 다시 수행한다.

실제 단답/묶음/부분/부정/날짜버튼/키보드 제거·예약/retry·원본 기록/통계 대조·Human 수용 표본은 기존 AC에 연결한다. 운영 후보/대상/작업창/호출·발송 범위/일관 backup/현재DB 및 전달 원장 보존 rollback을 묶어 별도 운영 승인한다. #26 관측 불가 항목은 BLOCKED 유지. 이 준비 요청은 운영 배포·데이터 쓰기·실제 발송 승인으로 기록하지 않는다.

## 승인 묶음과 구현 순서

1. 생활 기록 수정 #16–20 v1: 이전 준비 파일 및 각 Issue 본문.
2. #1 M0: 오프라인 harness만; 제품 통합/전체 Dream 설계 제외.
3. #9 v1: 조건 관리. #10/#11은 계약을 함께 검토하되 순차 구현한다.
4. #26 M0와 #27 문서 v1: 관측/운영 문서; 실제 운영 조치는 별도.
5. #25 보류, #28 다른 세션, #7/#8는 기존 Ready 운영 잔여 범위 유지.

승인 시 대상 번호·설계 버전·위 권장 정책의 수용·제외 범위를 Issue에 기록한 뒤 해당 Open Issue만 Ready로 전환한다. 설계 준비 완료는 Human 승인이나 구현 완료가 아니다.

## 설계 점검 기록

별도 컨텍스트 Builder Check에서 발견한 pause/resume revision, pending payload 취소와 quota, manual attempt cap, 전달 오류 분류 질문을 반영하고 재검토했다. 중요한 미해결 설계 질문 없음이라는 결과를 받았고, 오류 분류 우선순위를 추가 명시했다. 이 기록은 제품 구현에 대한 Tests/Agent Review PASS가 아니다. GitHub 본문 read-back 일치와 단일 상태 라벨 보존을 확인한다.
