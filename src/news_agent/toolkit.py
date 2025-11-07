"""뉴스 수집 툴킷 구성."""

from __future__ import annotations

import logging
import time
from collections import OrderedDict, defaultdict
from datetime import date, datetime, timedelta
from typing import Dict, Iterable, List
from zoneinfo import ZoneInfo

from ..config import NewsAgentConfig
from .fetchers.base import NewsFetcher
from .fetchers.google_news import GoogleNewsFetcher
from .models import DailyNewsBatch, NewsArticle


LOGGER = logging.getLogger(__name__)


class NewsToolkit:
    """뉴스 수집과 전처리를 담당."""

    def __init__(self, config: NewsAgentConfig) -> None:
        self.config = config
        self._timezone = ZoneInfo(config.timezone)
        self._fetchers: list[NewsFetcher] = self._initialize_fetchers(config)

    def collect_daily_batches(
        self, company_identifier: str
    ) -> tuple[list[DailyNewsBatch], dict[str, list[NewsArticle]]]:
        """기업명 또는 티커를 기준으로 일자별 뉴스를 수집."""
        today = datetime.now(self._timezone).date()
        batches: list[DailyNewsBatch] = []
        per_source: Dict[str, list[NewsArticle]] = defaultdict(list)

        for offset in range(self.config.days):
            target_date = today - timedelta(days=offset)
            articles, source_map = self._collect_for_date(
                query=company_identifier,
                target_date=target_date,
            )
            if not articles:
                continue
            for source_name, items in source_map.items():
                per_source[source_name].extend(items)
            batches.append(DailyNewsBatch(target_date=target_date, articles=articles))

        batches.sort(key=lambda batch: batch.target_date)
        return batches, per_source

    def _collect_for_date(
        self, *, query: str, target_date: date
    ) -> tuple[list[NewsArticle], dict[str, list[NewsArticle]]]:
        articles: list[NewsArticle] = []
        per_source: Dict[str, list[NewsArticle]] = defaultdict(list)
        for fetcher in self._fetchers:
            try:
                fetched = list(
                    fetcher.fetch_for_date(
                        query=query,
                        target_date=target_date,
                        limit=self.config.articles_per_day,
                    )
                )
                articles.extend(fetched)
                if fetched:
                    per_source[fetcher.source_name].extend(fetched)
            except Exception as exc:  # noqa: BLE001 - 로그 목적
                LOGGER.warning(
                    "뉴스 수집 중 오류 발생 - source=%s date=%s error=%s",
                    fetcher.source_name,
                    target_date,
                    exc,
                )
            finally:
                self._throttle(fetcher)

        if self.config.deduplicate:
            articles = self._deduplicate(articles)

        articles.sort(key=lambda item: item.published_at, reverse=True)
        return articles[: self.config.articles_per_day], per_source

    def _deduplicate(self, articles: Iterable[NewsArticle]) -> list[NewsArticle]:
        unique: OrderedDict[str, NewsArticle] = OrderedDict()
        for article in articles:
            key = article.url or article.title
            if key not in unique:
                unique[key] = article
        return list(unique.values())

    def _throttle(self, fetcher: NewsFetcher) -> None:
        if isinstance(fetcher, GoogleNewsFetcher):
            time.sleep(self.config.google_delay_sec)

    def _initialize_fetchers(self, config: NewsAgentConfig) -> list[NewsFetcher]:
        fetchers: List[NewsFetcher] = []

        if "google" in config.news_sources:
            fetchers.append(
                GoogleNewsFetcher(
                    language=config.language,
                    region=config.region,
                    user_agent=config.user_agent,
                    timeout_sec=config.request_timeout_sec,
                    timezone=self._timezone,
                )
            )

        if not fetchers:
            raise RuntimeError("활성화된 뉴스 소스가 없습니다.")
        return fetchers
