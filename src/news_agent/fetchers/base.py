"""뉴스 소스 추상 클래스."""

from __future__ import annotations

import abc
from datetime import date
from typing import Iterable

from ..models import NewsArticle


class NewsFetcher(abc.ABC):
    """뉴스 수집기 기본 인터페이스."""

    source_name: str = "unknown"

    @abc.abstractmethod
    def fetch_for_date(
        self, *, query: str, target_date: date, limit: int
    ) -> Iterable[NewsArticle]:
        """지정된 일자에 대한 뉴스를 수집한다."""

