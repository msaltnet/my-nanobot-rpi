import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from msalt.storage import Storage

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gpt-4.1-mini"
SUMMARY_TIMEOUT_SECONDS = 30.0
MAX_ARTICLES_PER_CATEGORY = 10
DEFAULT_WINDOW_HOURS = 36  # 저녁 브리핑이 어제 저녁부터 오늘까지를 커버
BRIEFING_TZ = ZoneInfo("Asia/Seoul")

CATEGORY_LABELS = {
    "domestic": "국내",
    "international": "해외",
    "policy": "정책·지표",
}

CATEGORY_ORDER = ["domestic", "international", "policy"]
BRIEFING_LABELS = {
    "morning": "아침",
    "afternoon": "점심",
    "evening": "저녁",
}

SYSTEM_PROMPT = (
    "당신은 한국어 경제 뉴스 편집자다. 주어진 기사 목록을 읽고 "
    "카테고리의 핵심 흐름을 요약한다.\n"
    "영어를 포함한 외국어 기사 제목·요약은 한국어로 번역하여 요약한다. "
    "출력 문장은 한국어로 작성하고 수치·단위·고유명사의 의미를 보존한다.\n"
    "규칙:\n"
    "- 요약 문장마다 새 줄에 작성한다.\n"
    "- 총 5문장 이내. 더 쓰지 말 것.\n"
    "- 사실만, 추측 금지.\n"
    "- 중복되는 헤드라인은 하나로 합친다.\n"
    "- 한 문장에 하나의 주제만. 여러 주제를 접속사로 이어 붙이지 말 것.\n"
    "- 수치·단위는 원문 그대로 유지하고, 고유명사·약어는 의미를 보존한다.\n"
    "- 서론·맺음말 없이 본론만.\n"
    "- 각 문장 끝에 근거 기사 번호를 [1], [1,3] 형태로 표기."
)


@dataclass(frozen=True)
class GeneratedBriefing:
    text: str
    urls: tuple[str, ...]


class BriefingGenerator:
    """수집된 뉴스를 카테고리별 LLM 요약 + 원문 링크로 정리한 브리핑 텍스트를 생성한다."""

    def __init__(
        self,
        storage: Storage,
        *,
        use_llm: bool = True,
        model: str = DEFAULT_MODEL,
        before_summary=None,
        on_summary_failure=None,
        deadline: float | None = None,
    ):
        self.storage = storage
        self.use_llm = use_llm
        self.model = model
        self.before_summary = before_summary
        self.on_summary_failure = on_summary_failure
        self.deadline = deadline

    def get_articles_for_briefing(
        self,
        hours: int = DEFAULT_WINDOW_HOURS,
        *,
        require_published_at: bool = True,
        exclude_briefed: bool = True,
        since_date: str | None = None,
        exclude_reserved: bool = True,
    ) -> list[dict]:
        """``hours`` 시간 이내 기사를 반환.

        기본은 ``published_at``(RSS가 알려준 실제 발행 시각) 기준이며, 발행일이 없는
        항목은 제외한다. RSS 피드가 옛 기사를 카테고리 페이지에 다시 노출시키더라도
        published_at은 원본 시각이라 윈도우 밖이면 자연 컷.
        """
        # SQLite datetime('now') = UTC, RSS published_at도 UTC로 정규화되어 들어옴.
        since = since_date or (
            datetime.now(timezone.utc) - timedelta(hours=hours)
        ).strftime("%Y-%m-%d %H:%M:%S")
        articles = self.storage.get_articles_since(
            since, require_published_at=require_published_at
        )
        if exclude_briefed:
            articles = self._exclude_briefed_articles(articles)

        if exclude_reserved:
            from msalt.news.delivery import DeliveryLedger
            db_path = getattr(self.storage, 'db_path', None)
            if isinstance(db_path, (str, bytes)):
                reserved = DeliveryLedger(db_path).reserved_urls()
                articles = [a for a in articles if a['url'] not in reserved]
        seen_urls = set()
        unique = []
        for article in articles:
            if article["url"] not in seen_urls:
                seen_urls.add(article["url"])
                unique.append(article)
        return unique

    def format_briefing(self, time_of_day: str = "morning", *, mark_as_briefed: bool = False) -> str:
        articles = self.get_articles_for_briefing(
            since_date=_briefing_since_utc(time_of_day)
        )
        # The legacy mark keyword is accepted but never mutates delivery history.
        return self.render_articles(articles, time_of_day).text

    def render_articles(self, articles, time_of_day='morning') -> GeneratedBriefing:
        label = BRIEFING_LABELS[time_of_day]
        lines = [f"{label} 경제 브리핑 ({datetime.now(BRIEFING_TZ):%Y-%m-%d})", ""]
        rendered_urls = []
        for category in CATEGORY_ORDER:
            bucket = [a for a in articles if a['category'] == category][:MAX_ARTICLES_PER_CATEGORY]
            if not bucket:
                continue
            lines.extend([f"[{CATEGORY_LABELS[category]}]", self._render_category(bucket), ""])
            rendered_urls.extend(a['url'] for a in bucket)
        if not rendered_urls:
            return GeneratedBriefing(f"{label} 경제 브리핑 - 수집된 뉴스가 없습니다.", ())
        return GeneratedBriefing("\n".join(lines).rstrip() + "\n", tuple(rendered_urls))

    def _exclude_briefed_articles(self, articles: list[dict]) -> list[dict]:
        urls = [a["url"] for a in articles if a.get("url")]
        briefed_urls = self.storage.get_briefed_article_urls(urls)
        if not isinstance(briefed_urls, (set, list, tuple)):
            briefed_urls = set()
        briefed_urls = set(briefed_urls)
        return [a for a in articles if a.get("url") not in briefed_urls]

    def _render_category(self, articles: list[dict]) -> str:
        if self.use_llm:
            summary = self._summarize_with_llm(articles)
            if summary:
                # Citations mark the end of an item even if the model skipped a newline.
                summary = re.sub(r"(\[\d+(?:[ \t]*,[ \t]*\d+)*\])[ \t]+(?=\S)", r"\1\n", summary)
                return summary + "\n\n" + _format_sources(articles)
            # LLM 실패 시 단순 나열로 폴백
        return _format_plain(articles)

    def _summarize_with_llm(self, articles: list[dict]) -> str | None:
        try:
            from openai import (
                APIConnectionError,
                APIStatusError,
                APITimeoutError,
                AuthenticationError,
                OpenAI,
                OpenAIError,
                PermissionDeniedError,
                RateLimitError,
            )
        except ImportError:
            self._record_summary_failure(None, "sdk_missing")
            return None

        attempt = self.before_summary() if self.before_summary is not None else None
        remaining = SUMMARY_TIMEOUT_SECONDS
        if self.deadline is not None:
            remaining = min(remaining, self.deadline - time.monotonic())
        if remaining <= 0:
            raise TimeoutError("generation deadline exceeded")

        try:
            client = OpenAI(max_retries=0, timeout=remaining)
        except OpenAIError:
            self._record_summary_failure(attempt, "client_configuration")
            return None
        except Exception:
            self._record_summary_failure(attempt, "unexpected")
            return None

        try:
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": _build_user_prompt(articles)},
                ],
            )
            content = response.choices[0].message.content if response.choices else None
            summary = (content or "").strip()
        except APITimeoutError:
            self._record_summary_failure(attempt, "timeout")
        except APIConnectionError:
            self._record_summary_failure(attempt, "connection")
        except APIStatusError as error:
            if isinstance(error, AuthenticationError):
                kind = "authentication"
            elif isinstance(error, PermissionDeniedError):
                kind = "permission"
            elif isinstance(error, RateLimitError):
                kind = "rate_limit"
            else:
                kind = "http_error"
            status = error.status_code
            diagnostic = f"{kind}:{status}" if type(status) is int and 100 <= status <= 599 else kind
            self._record_summary_failure(attempt, diagnostic)
        except Exception:
            self._record_summary_failure(attempt, "unexpected")
        else:
            if summary:
                return summary
            self._record_summary_failure(attempt, "empty_response")
        return None

    def _record_summary_failure(self, attempt, diagnostic):
        logger.warning("LLM summarization failed (%s); using fallback", diagnostic)
        if self.on_summary_failure is not None:
            self.on_summary_failure(attempt, diagnostic)


def _build_user_prompt(articles: list[dict]) -> str:
    lines = []
    for i, a in enumerate(articles, 1):
        title = a.get("title", "").strip()
        summary = (a.get("summary", "") or "").strip()[:300]
        source = a.get("source", "").strip()
        published = (a.get("published_at") or "").strip()
        prefix = f"{i}. [{source}]"
        if published:
            prefix += f" ({published} UTC)"
        snippet = f"{prefix} {title}"
        if summary:
            snippet += f" — {summary}"
        lines.append(snippet)
    return "\n".join(lines)


def _briefing_since_utc(time_of_day: str, now: datetime | None = None) -> str:
    """아침/점심/저녁 브리핑의 시작 시각을 KST 기준으로 나눈다."""
    if time_of_day not in BRIEFING_LABELS:
        raise ValueError("time_of_day must be one of: morning, afternoon, evening")

    current = now or datetime.now(BRIEFING_TZ)
    if current.tzinfo is None:
        current = current.replace(tzinfo=BRIEFING_TZ)
    current = current.astimezone(BRIEFING_TZ)

    if time_of_day == "morning":
        local_since = (current - timedelta(days=1)).replace(
            hour=19, minute=0, second=0, microsecond=0
        )
    elif time_of_day == "afternoon":
        local_since = current.replace(hour=7, minute=0, second=0, microsecond=0)
    else:
        local_since = current.replace(hour=14, minute=0, second=0, microsecond=0)

    return local_since.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _format_sources(articles: list[dict]) -> str:
    lines = ["주요 출처:"]
    for i, a in enumerate(articles, 1):
        lines.append(f"  [{i}] {a['url']}")
    return "\n".join(lines)


def _format_plain(articles: list[dict]) -> str:
    lines = []
    for i, a in enumerate(articles, 1):
        title = _plain_korean_text(a["title"])
        summary = _plain_korean_text(a.get("summary") or "")
        notice = "한국어 요약을 생성하지 못했습니다. 원문 링크를 확인해 주세요."
        lines.append(f"{i}. [{a.get('source', '')}] {title or notice}")
        if summary:
            lines.append(f"   {summary[:200]}")
        elif a.get("summary") and title:
            lines.append(f"   {notice}")
        lines.append(f"   원문: {a['url']}")
    return "\n".join(lines)


def _plain_korean_text(text: str) -> str:
    """Display Hangul fallback with isolated Latin names, not English phrases.

    This is a conservative display rule, not a language detector. Multiple
    Latin words between Hangul runs may be prose; hide that whole field.
    Multiword foreign names can also be hidden when translation is unavailable.
    """
    if not re.search(r"[가-힣]", text):
        return ""
    if any(
        len(re.findall(r"[A-Za-z]+", span)) > 1
        for span in re.split(r"[가-힣]+", text)
    ):
        return ""
    return text
