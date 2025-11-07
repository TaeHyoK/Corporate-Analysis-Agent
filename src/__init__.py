"""deep_assignment.src 패키지 초기화 모듈."""

from .config import NewsAgentConfig
from .news_agent.agent import NewsAnalysisAgent

__all__ = [
    "NewsAgentConfig",
    "NewsAnalysisAgent",
]
