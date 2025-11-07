"""뉴스 분석 에이전트 설정 정의."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class NewsAgentConfig:
    """뉴스 분석 에이전트 전역 설정."""

    days: int = 14
    articles_per_day: int = 10
    language: str = "ko"
    region: str = "KR"
    timezone: str = "Asia/Seoul"
    model: str = "models/gemini-2.0-flash"
    business_overview_path: str = "사업개요.txt"
    news_sources: tuple[str, ...] = ("google",)
    deduplicate: bool = True
    max_context_articles: int = 60
    google_delay_sec: float = 1.2
    request_timeout_sec: float = 10.0
    user_agent: str = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
    report_table_columns: tuple[str, ...] = field(
        default_factory=lambda: ("날짜", "제목", "요약", "출처", "링크")
    )
    result_root: str = "result"
