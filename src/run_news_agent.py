"""뉴스 분석 에이전트 실행 스크립트."""

from __future__ import annotations

import argparse
import sys

from .config import NewsAgentConfig
from .news_agent.agent import NewsAnalysisAgent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="기업 뉴스 분석 ADK 에이전트를 실행합니다."
    )
    parser.add_argument(
        "identifier",
        help="기업명 또는 티커 (필수)",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="사용할 Gemini 모델 ID (기본값: 설정값 사용)",
    )
    parser.add_argument(
        "--overview-path",
        default=None,
        help="사업 개요 텍스트 파일 경로 (기본값: 설정값 사용)",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=None,
        help="조회 일수 (기본 14일)",
    )
    parser.add_argument(
        "--articles-per-day",
        type=int,
        default=None,
        help="일자별 최대 기사 수 (기본 10개)",
    )
    parser.add_argument(
        "--max-context-articles",
        type=int,
        default=None,
        help="LLM에 전달할 총 기사 수 상한 (기본 100개)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    config = NewsAgentConfig()
    if args.model:
        config.model = args.model
    if args.overview_path:
        config.business_overview_path = args.overview_path
    if args.days:
        config.days = args.days
    if args.articles_per_day:
        config.articles_per_day = args.articles_per_day
    if args.max_context_articles:
        config.max_context_articles = args.max_context_articles

    agent = NewsAnalysisAgent(config)
    report = agent.analyze(args.identifier)
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())

