"""뉴스 데이터 모델 정의."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, date
from typing import Any


@dataclass(slots=True)
class NewsArticle:
    """개별 뉴스 기사 정보."""

    article_id: str
    title: str
    url: str
    published_at: datetime
    summary: str
    source: str
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class DailyNewsBatch:
    """특정 일자의 뉴스 묶음."""

    target_date: date
    articles: list[NewsArticle]
