# 생활 기록 결함 수정 설계 v1 — Human 승인 대기

2026-10-10 KST. 요청: 구현 가능한 이슈 모두 구현, #28은 다른 세션 담당.
이 문서는 제품 구현 승인 근거가 아니다. 각 Issue 본문과 유일한 Ready 라벨을 확인한 뒤 구현한다.
순서: #16, #19, #20, #18, #17. Issue별 브랜치·PR과 현재 SHA의 독립 Tester/Reviewer 검증을 사용한다.

## Issue #16

### 수정 설계 v1 / 승인 대기
- 원인: `Storage.get_records_for_item` SQL에 기간 시작 조건만 있고 기준일 상한이 없다.
- 변경: `msalt/storage.py`에 `recorded_for <= ref_date` 조건을 추가한다. `RecordManager.recent/summarize/advice_after_record`는 같은 조회 경계를 사용한다.
- 정책: 미래 날짜의 저장은 기존처럼 유지하되 해당 날짜 이전의 통계에서 제외한다. 날짜별 overwrite, False/NULL/미기록 의미와 다른 schema는 유지한다. 스키마 변경 없음.
- AC16-1: 7/30일 각각 시작 전·시작·기준일·다음날에서 시작과 기준일만 포함하고 내림차순을 유지한다.
- AC16-2: summary와 advice의 수행 횟수·분모에서 미래 행이 제외되며 DB 원본은 남는다.
- AC16-3: boolean False/NULL/미기록, duration/quantity/freetext 및 다른 항목 회귀를 확인한다.
- 테스트: `tests/msalt/tracking/test_offline_validation.py`의 결함 재현 기대값을 수정된 계약으로 전환하고 storage/records 테스트를 보강한다.

## Issue #19

### 수정 설계 v1 / 승인 대기
- 원인: `NaturalLanguageParser.parse_record`가 JSON 최상위 타입 확인 없이 `.get()`을 호출한다.
- 변경: `msalt/tracking/parser.py`에서 객체 여부와 반환 필드 타입을 확인한다. item_name/value_text는 문자열 또는 null, value_num은 유한 숫자 또는 null(bool 제외), value_bool은 bool 또는 null, value_json은 객체 또는 null, confidence는 유한 0~1 숫자로 제한한다. recorded_for는 유효한 ISO 날짜이며 누락/null/빈 문자열이면 기존 기준일 fallback을 유지한다.
- 정책: 잘못된 응답은 기존 confidence=0/item_name=None 무매칭 결과로 반환한다. 임의 타입 강제변환이나 malformed 응답의 DB 저장은 하지 않는다. 정상 객체 계약은 유지한다. parse_item_intent 변경은 범위 밖이다.
- AC19-1: object 정상/누락 필드 fallback과 list/null/string/number/bool/잘못된 JSON을 검증한다.
- AC19-2: 잘못된 필드 타입·비유한 숫자·날짜·confidence 범위에서 무매칭 결과, 호출자 저장 0을 확인한다.
- AC19-3: 한국어·음주 구조화 값 정상 파싱 회귀, raw 응답/secret 출력 0.
- 테스트: parser 테스트와 기존 오프라인 list/null 재현 테스트를 수정된 계약으로 전환한다. DB/schema 변경 없음.

## Issue #20

### 수정 설계 v1 / 승인 대기
- 원인: tracking CLI가 DB commit 이후 `advice_after_record` 예외를 처리하지 않아 성공 문구 뒤 command 실패가 발생한다.
- 변경: `msalt/tracking/cli.py`의 record 경로에서 조언 생성만 별도 예외 경계로 감싼다. 저장 성공 문구를 유지하고 조언 실패 시 `기록은 저장했지만 조언을 만들지 못했어.`를 출력한다. raw 예외를 출력하지 않는다.
- 정책: 저장 성공 후 조언 실패에도 exit 0과 `FOLLOW_UP_JSON`을 제공한다. follow-up 생성은 기존 별도 경계로 진행한다. 저장 전 실패에는 성공 문구를 출력하지 않고 기존 실패 계약을 유지한다. 날짜별 upsert 정책은 유지한다.
- AC20-1: 정상 저장/조언과 저장 후 advice 실패에서 DB 보존·exit 0·후속 응답을 검증한다.
- AC20-2: 저장 전 DB 실패에는 성공 문구와 성공 follow-up이 없으며 기존 데이터가 보존된다.
- AC20-3: 조언 실패와 follow-up 실패 조합, 같은 날짜 재시도에서 행 증가 없이 기존 upsert가 유지된다. 외부 호출 0.
- 테스트: CLI 테스트와 기존 advice 실패 재현 테스트를 수정된 계약으로 전환한다. DB/schema 변경 없음.

## Issue #18

### 수정 설계 v1 / 승인 대기
- 원인: `_make_telegram_sender`가 HTTP 응답과 Bot API `ok`를 확인하지 않고 session을 기록한다.
- 변경: `msalt/tracking/cli.py` sender가 HTTP 2xx 및 JSON 객체 `ok is True`를 확인한 뒤에만 outbound session을 기록한다. 명시적 거절과 malformed/timeout/transport 실패를 구분하는 좁은 tracking 전달 예외를 사용한다. 응답/URL/token/raw 예외는 출력하지 않는다.
- 정책: 거절·불확실 결과에는 session/pending/last_asked 성공 갱신이 없다. 이번 변경은 자동 재시도를 추가하지 않는다. timeout 재전송 정책과 지속 원장은 #17에서 처리한다. tracking reply tool의 동일 응답 타입 경계도 확인하고 필요한 최소 검증을 공유하거나 일치시킨다.
- AC18-1: HTTP401/429/500, JSON ok=false, non-object/malformed, timeout/transport에서 성공 이력 0과 비식별 오류를 확인한다.
- AC18-2: 정상 2xx/ok=true에서 POST 1회, session 1회와 기존 pending/last_asked 성공 경로를 확인한다.
- AC18-3: session 기록 실패는 이미 ACK된 발송을 재전송하지 않는다. reply tool 정상/거절 회귀와 secret 출력 0을 검증한다.
- 테스트: sender/dispatcher/reply tool 및 기존 거절 재현 테스트. DB/schema 변경 없음. #17이 이 오류 분류를 소비한다.

## Issue #17

### 수정 설계 v1 / 승인 대기
- 원인: scheduled 경로가 이미 전송한 슬롯을 확인하지 않고, 외부 발송 후에만 pending/last_asked를 저장한다. 재시작 및 상태 저장 실패에서 다시 발송한다.
- 변경: `msalt/storage.py`에 tracking 전용 additive 전달 원장을 추가한다. 기존 뉴스 원장과 분리하고 기존 records/tracked_items를 수정·삭제하지 않는다. 별도 tracking 전달 모듈에서 claim과 결과 확정을 수행한다.
- 키: `(item_id, recorded_for, kind, slot_utc)` UNIQUE. scheduled는 항목 예약 시각, retry는 글로벌 retry 시각을 UTC로 정규화한다. 기존 30분 창·KST·pending 대상일·질문/키보드·묶음 발송을 유지한다.
- 흐름: `BEGIN IMMEDIATE`로 batch의 모든 후보를 claim하고 commit한 후 외부 POST 1회를 수행한다. 이미 claim된 키는 batch에서 제외한다. claim DB 오류면 POST 0. 네트워크 호출 중 DB transaction을 유지하지 않는다.
- 상태: 발송 전 `claimed`, 확인된 ACK `sent`, 명시적 거절 `rejected`, 불확실 결과 `unknown`. ACK와 pending/last_asked 갱신은 한 DB transaction으로 기록한다. 중단된 claimed와 timeout/ACK 후 DB 실패는 자동 재발송하지 않는다.
- 정책: 안전성을 위해 해당 item/recorded_for에 unresolved claimed/unknown이 있으면 이후 retry도 차단한다. 명시적 거절은 동일 슬롯 재시도 없이 다음 기존 retry 슬롯에서 시도 가능하도록 pending 대상일을 남기되 성공 시각은 갱신하지 않는다. unknown의 자동 만료·재전송은 없다.
- 복구: tracking CLI에 비식별 상태 조회와 명시적 원장 ID 해제 명령을 제공한다. 운영자는 실제 수신을 확인하고 다음 retry를 허용할 때만 해제하며 같은 슬롯 재전송은 하지 않는다. 운영 조치는 이번 구현 요청에서 실행하지 않는다.
- AC17-1: 같은 슬롯 반복/DB 재개/두 프로세스 동시 실행에서 POST 최대 1회. next-day와 다른 슬롯은 기존 정책에 따라 독립 처리한다.
- AC17-2: claim 전 DB 실패 POST 0; claim 후/POST 직전 crash는 자동 재발송 0; ACK 뒤 DB 실패·timeout은 unknown 또는 unresolved claim으로 남고 예약 재실행/retry POST 0.
- AC17-3: 명시적 거절과 다음 retry, ACK 시 pending/last_asked 원자성, 기존 pending 대상일 및 UTC/KST 경계를 검증한다.
- AC17-4: 묶음 일부 claim 충돌, 성공 session 기록 실패, 사용자 응답에 따른 pending 해소, 항목 삭제 시 원장 정리와 새 항목 키 충돌을 검증한다.
- AC17-5: 기존 DB additive migration 반복·기존 행 보존·구코드 조회, 복구 조회/해제와 unknown 자동 재전송 금지를 검증한다. rollback은 현재 DB/원장을 유지하며 구 dispatcher 활성화가 중복 방지 보장을 잃는다는 제약을 문서화한다.
- 파일: storage, tracking dispatcher/cli, 새 전달 모듈, tracking tests와 배포 안내. #18 오류 분류에 의존한다. 뉴스/nanobot pin은 변경하지 않는다.

## #18/#17 전달 실패 분류 보충 — 설계 v1

HTTP status만으로 명시적 거절을 단정하지 않는다. 완전한 Bot API JSON 객체 `ok is False`가 확인되면 HTTP status와 무관하게 rejected로 우선 분류한다. 그 외 HTTP5xx/transport/timeout/malformed/non-object/ACK가 확인되지 않은 응답은 unknown이다. HTTP2xx라도 `ok is True`가 아니면 성공으로 기록하지 않는다. unknown은 #17에서 같은 슬롯뿐 아니라 unresolved item/recorded_for의 이후 retry도 차단한다. #18 sender와 #17 dispatcher가 동일한 비식별 오류 타입을 소비한다. HTTP401/429/500 테스트는 Bot API rejection body가 있는 경우와 없는 경우를 따로 검증한다.

## 공통 검증·배포

각 Issue에서 실패 회귀 테스트 → 최소 수정 → 관련 테스트 → `python -m pytest tests/msalt/` 순서로 검증한다. 기존 결함 재현 PASS는 수정 PASS로 재사용하지 않는다. 별도 Tester/Reviewer가 Issue와 현재 SHA/diff를 직접 확인하고 저장소 보고서 템플릿에 AC별 결과를 기록한다. 모두 PASS 후 Issue별 PR을 생성한다.

모든 테스트는 합성 SQLite/fake LLM/fake Telegram으로 수행한다. 실제 배포·유료 호출·발송·운영 DB/설정 쓰기·서비스 변경·merge는 별도 승인이다. 사용자 루트 변경과 #28 작업 공간을 보존한다. #7/#8 전체 운영 AC는 이 수정만으로 완료되지 않는다.

새 설계 v1은 Human 검토 대상이다. 현재 Open 상태를 유지하고 승인/Ready 전환을 임의로 기록하지 않는다.
