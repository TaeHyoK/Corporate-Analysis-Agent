"""Google News 검색 페이지 스크래핑 기반 뉴스 수집기."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Iterable
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

from .base import NewsFetcher
from ..models import NewsArticle


class GoogleNewsFetcher(NewsFetcher):
    """Google News 검색 결과를 이용해 기사 정보를 수집한다."""

    source_name = "Google News"

    def __init__(
        self,
        *,
        language: str = "ko",
        region: str = "KR",
        user_agent: str,
        timeout_sec: float = 10.0,
        timezone: timezone | None = None,
    ) -> None:
        self.language = language
        self.region = region
        self.user_agent = user_agent
        self.timeout_sec = timeout_sec
        self._timezone = timezone or datetime.now().astimezone().tzinfo or timezone.utc
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": self.user_agent})

    def fetch_for_date(
        self, *, query: str, target_date: date, limit: int
    ) -> Iterable[NewsArticle]:
        date_str = target_date.strftime("%m/%d/%Y")
        encoded_query = quote_plus(query)
        url = (
            "https://www.google.com/search"
            f"?q={encoded_query}"
            f"&hl={self.language}&gl={self.region}&tbm=nws"
            f"&tbs=cdr:1,cd_min:{date_str},cd_max:{date_str}"
        )

        response = self._session.get(url, timeout=self.timeout_sec)
        if response.status_code != 200:
            raise RuntimeError(
                f"Google News 요청 실패 (status={response.status_code})"
            )

        soup = BeautifulSoup(response.text, "html.parser")
        containers = soup.select("div.SoaBEf")

        articles: list[NewsArticle] = []
        seen_urls: set[str] = set()
        for idx, container in enumerate(containers, start=1):
            if len(articles) >= limit:
                break

            link_tag = container.select_one("a.WlydOe")
            title_tag = container.select_one("div.MBeuO")
            snippet_tag = container.select_one(".GI74Re")
            source_tag = container.select_one(".NUnG9d span")
            date_tag = container.select_one(".LfVVr span")

            if not link_tag or not title_tag or not snippet_tag:
                continue

            link = link_tag.get("href", "").strip()
            if not link or link in seen_urls:
                continue
            seen_urls.add(link)

            article_id = self._build_article_id(target_date, len(articles) + 1)
            published_at = self._parse_date_text(
                date_tag.get_text(strip=True) if date_tag else "",
                target_date,
            )

            articles.append(
                NewsArticle(
                    article_id=article_id,
                    title=title_tag.get_text(strip=True),
                    url=link,
                    published_at=published_at,
                    summary=snippet_tag.get_text(strip=True),
                    source=source_tag.get_text(strip=True)
                    if source_tag
                    else self.source_name,
                )
            )

        return articles

    def _build_article_id(self, target_date: date, counter: int) -> str:
        return f"G-{target_date.strftime('%Y%m%d')}-{counter:02d}"

    def _parse_date_text(self, text: str, fallback_date: date) -> datetime:
        text = text.strip()
        now = datetime.now(self._timezone)

        relative_match = re.match(r"(\d+)\s*(분|시간|일) 전", text)
        if relative_match:
            value = int(relative_match.group(1))
            unit = relative_match.group(2)
            if unit == "분":
                delta = timedelta(minutes=value)
            elif unit == "시간":
                delta = timedelta(hours=value)
            else:
                delta = timedelta(days=value)
            return now - delta

        numbers = [int(num) for num in re.findall(r"\d+", text)]
        if len(numbers) >= 3:
            year, month, day = numbers[:3]
        elif len(numbers) == 2:
            year = fallback_date.year
            month, day = numbers
        else:
            return datetime.combine(
                fallback_date, datetime.min.time(), tzinfo=self._timezone
            )

        try:
            parsed = datetime(year, month, day, tzinfo=self._timezone)
        except ValueError:
            parsed = datetime.combine(
                fallback_date, datetime.min.time(), tzinfo=self._timezone
            )
        return parsed
