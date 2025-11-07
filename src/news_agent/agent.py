"""뉴스 분석 ADK 에이전트 구현."""

from __future__ import annotations

import os
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable

from google import genai
from google.genai import types

from ..config import NewsAgentConfig
from .business_overview import load_business_overview
from .prompts import prompt, serialize_batches, system_message
from .toolkit import NewsToolkit
from .models import DailyNewsBatch, NewsArticle


class NewsAnalysisAgent:
    """기업 뉴스 분석을 수행하는 ADK 호환 에이전트."""

    def __init__(
        self,
        config: NewsAgentConfig | None = None,
        *,
        client: genai.Client | None = None,
    ) -> None:
        self.config = config or NewsAgentConfig()
        self.toolkit = NewsToolkit(self.config)
        self._client = client or genai.Client(
            api_key=_resolve_api_key(),
        )
        self._last_result_dir: Path | None = None
        self._cached_identifier: str | None = None
        self._cached_context: dict[str, Any] | None = None
        self._article_index: Dict[str, NewsArticle] = {}
        self._article_list: list[NewsArticle] = []

    def analyze(self, company_identifier: str) -> str:
        """기업명 혹은 티커만 입력 받아 보고서를 생성."""
        normalized = (company_identifier or "").strip()
        if not normalized:
            raise ValueError("기업명 또는 티커를 입력해야 합니다.")
        self._last_result_dir = None
        self._cached_identifier = None
        self._cached_context = None
        self._article_index = {}
        self._article_list = []

        context = self._build_analysis_context(normalized)
        context_for_llm = {
            "company": context["company"],
            "business_overview": context["business_overview"],
            "news": context["news"],
        }
        context_message = (
            "다음은 분석을 위한 참고 데이터(JSON)입니다. 이를 활용하여 한국어 보고서를 작성하세요.\n"
            f"{json.dumps(context_for_llm, ensure_ascii=False, indent=2)}"
        )
        history = [
            types.Content(
                role="user",
                parts=[types.Part(text=context_message)],
            )
        ]

        system_instruction = system_message.format(current_date=context["current_date"])  # context에 current_date 포함 필요

        base_config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=[self._fetch_company_news_context],
            response_mime_type="text/plain",
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                disable=False,
                maximumRemoteCalls=4,
            ),
        )

        chat = self._client.chats.create(
            model=self.config.model,
            config=base_config,
            history=history,
        )
        prompt_message = prompt.format(company=normalized)
        response = chat.send_message(prompt_message)
        report_text = response.text or ""
        report_text = self._strip_leading_json_block(report_text)
        article_ids, cleaned_report = self._extract_article_ids(report_text)
        table = self._render_article_table(article_ids)
        final_report = self._merge_report_with_table(cleaned_report, table)
        self._persist_report(normalized, final_report)
        return final_report

    def _fetch_company_news_context(self, company_identifier: str) -> dict[str, Any]:
        """ADK 함수 호출을 통해 뉴스 데이터를 제공."""
        normalized = (company_identifier or "").strip()
        if (
            self._cached_identifier == normalized
            and self._cached_context is not None
        ):
            return self._cached_context
        return self._build_analysis_context(normalized)

    def _build_analysis_context(self, company_identifier: str) -> dict[str, Any]:
        batches, per_source = self.toolkit.collect_daily_batches(company_identifier)
        overview = load_business_overview(self.config.business_overview_path)
        self._persist_news_files(company_identifier, batches, per_source)
        article_index: Dict[str, NewsArticle] = {}
        for batch in batches:
            for article in batch.articles:
                article_index[article.article_id] = article
        article_list = sorted(
            article_index.values(),
            key=lambda item: item.published_at,
            reverse=True,
        )
        current_date_str = datetime.now().date().isoformat()
        context = {
            "company": company_identifier,
            "business_overview": overview,
            "current_date": current_date_str,
            "config": {
                "days": self.config.days,
                "articles_per_day": self.config.articles_per_day,
                "sources": list(self.config.news_sources),
            },
            "news": serialize_batches(
                batches,
                article_limit=self.config.max_context_articles,
            ),
        }
        self._cached_identifier = company_identifier
        self._cached_context = context
        self._article_index = article_index
        self._article_list = article_list
        return context

    def _persist_news_files(
        self,
        identifier: str,
        batches: list[DailyNewsBatch],
        per_source: Dict[str, list[NewsArticle]],
    ) -> None:
        result_dir = self._ensure_result_dir(identifier)
        sources = set(per_source.keys())

        for source in sorted(sources):
            articles = per_source.get(source, [])
            articles_sorted = sorted(
                articles,
                key=lambda article: article.published_at,
                reverse=True,
            )
            payload = [_article_to_dict(article) for article in articles_sorted]
            file_name = f"{_source_to_filename(source)}.json"
            file_path = result_dir / file_name
            file_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

        combined_path = result_dir / "news_batches.json"
        combined_payload = serialize_batches(batches, article_limit=None)
        combined_path.write_text(
            json.dumps(combined_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _persist_report(self, identifier: str, report_text: str) -> None:
        result_dir = self._ensure_result_dir(identifier)
        report_path = result_dir / "report.md"
        report_path.write_text(report_text, encoding="utf-8")

    def _ensure_result_dir(self, identifier: str) -> Path:
        if self._last_result_dir is not None:
            return self._last_result_dir

        sanitized = _sanitize_identifier(identifier)
        base_dir = Path(__file__).resolve().parents[2] / self.config.result_root
        base_dir.mkdir(parents=True, exist_ok=True)
        result_dir = base_dir / sanitized
        result_dir.mkdir(parents=True, exist_ok=True)
        self._last_result_dir = result_dir
        return result_dir

    def _extract_article_ids(self, report_text: str) -> tuple[list[str], str]:
        ids: list[str] = []
        cleaned_lines: list[str] = []
        for line in report_text.splitlines():
            stripped = line.strip()
            if stripped.startswith("선정 기사 ID:"):
                raw = stripped.split(":", 1)[1].strip()
                raw = raw.replace("，", ",")
                tokens = [token.strip() for token in raw.split(",") if token.strip()]
                ids.extend(tokens)
                continue
            cleaned_lines.append(line)
        cleaned_report = "\n".join(cleaned_lines).strip()
        return ids, cleaned_report

    def _render_article_table(self, article_ids: list[str]) -> str:
        if not self._article_index:
            return ""

        max_rows = min(10, len(self._article_index))
        selected: list[NewsArticle] = []
        seen: set[str] = set()

        for article_id in article_ids:
            article = self._article_index.get(article_id)
            if article and article.article_id not in seen:
                selected.append(article)
                seen.add(article.article_id)
            if len(selected) >= max_rows:
                break

        if len(selected) < max_rows:
            for article in self._article_list:
                if article.article_id in seen:
                    continue
                selected.append(article)
                seen.add(article.article_id)
                if len(selected) >= max_rows:
                    break

        if not selected:
            return ""

        lines = [
            "**기사 요약 표**",
            "",
            "| 기사 ID | 날짜 | 제목 | 요약 | 출처 | 링크 |",
            "| --- | --- | --- | --- | --- | --- |",
        ]

        for article in selected:
            date_text = article.published_at.date().isoformat()
            title = self._escape_markdown(self._shorten(article.title, 80))
            summary = self._escape_markdown(self._shorten(article.summary, 160))
            source = self._escape_markdown(article.source)
            link = article.url
            lines.append(
                "| {article_id} | {date} | {title} | {summary} | {source} | [링크]({link}) |".format(
                    article_id=self._escape_markdown(article.article_id),
                    date=date_text,
                    title=title,
                    summary=summary,
                    source=source,
                    link=link,
                )
            )

        return "\n".join(lines)

    def _merge_report_with_table(self, report_text: str, table: str) -> str:
        report_body = report_text.rstrip()
        if table:
            if report_body:
                return f"{report_body}\n\n{table}\n"
            return f"{table}\n"
        return report_body

    @staticmethod
    def _strip_leading_json_block(text: str) -> str:
        if text.startswith("```json"):
            end_index = text.find("```", len("```json"))
            if end_index != -1:
                remainder = text[end_index + 3 :]
                return remainder.lstrip()
        return text

    @staticmethod
    def _escape_markdown(text: str) -> str:
        return text.replace("|", "\\|").replace("\n", " ")

    @staticmethod
    def _shorten(text: str, max_length: int) -> str:
        shortened = text.strip()
        if len(shortened) <= max_length:
            return shortened
        return shortened[: max_length - 1].rstrip() + "…"


def _resolve_api_key() -> str:
    env_map = _load_env_from_dotenv()
    api_key = _lookup_env(["GOOGLE_API_KEY", "google_api_key"], env_map)
    if not api_key:
        raise EnvironmentError("GOOGLE_API_KEY 환경 변수가 설정되지 않았습니다.")
    return api_key


def _load_env_from_dotenv() -> dict[str, str]:
    """로컬 .env 파일을 파싱하여 캐시."""
    global _DOTENV_CACHE
    if _DOTENV_CACHE is not None:
        return _DOTENV_CACHE

    dotenv_path = Path(__file__).resolve().parents[2] / ".env"
    env_map: dict[str, str] = {}
    if dotenv_path.exists():
        for line in dotenv_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            normalized = key.strip().lower()
            env_map[normalized] = value.strip().strip("'\"")
    _DOTENV_CACHE = env_map
    return env_map


def _lookup_env(preferred_keys: Iterable[str], env_map: dict[str, str]) -> str | None:
    """환경 변수 혹은 .env 캐시에서 값을 찾는다."""
    for raw_key in preferred_keys:
        if not raw_key:
            continue
        normalized = raw_key.lower()
        value = os.getenv(raw_key)
        if value:
            return value
        if normalized in env_map:
            resolved = env_map[normalized]
            if resolved:
                os.environ.setdefault(raw_key, resolved)
                return resolved
    return None


def _sanitize_identifier(identifier: str) -> str:
    sanitized = identifier.strip().replace(os.sep, "_").replace("/", "_").replace("\\", "_")
    forbidden = '<>:"|?*'
    sanitized = "".join(ch for ch in sanitized if ch not in forbidden)
    return sanitized or "company"


def _article_to_dict(article: NewsArticle) -> dict[str, Any]:
    return {
        "id": article.article_id,
        "title": article.title,
        "url": article.url,
        "summary": article.summary,
        "source": article.source,
        "published_at": article.published_at.isoformat(),
        "date": article.published_at.date().isoformat(),
    }


def _source_to_filename(source: str) -> str:
    return source.lower().replace(" ", "_")


_DOTENV_CACHE: dict[str, str] | None = None
