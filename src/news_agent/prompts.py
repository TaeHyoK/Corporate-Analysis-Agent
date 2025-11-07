"""뉴스 분석 에이전트 프롬프트 정의."""

from __future__ import annotations

from textwrap import dedent

from .models import DailyNewsBatch

# ---------------------------------------------------------------------------
# 공통 프롬프트 (모든 분석 에이전트가 공유할 수 있는 후보)
# ---------------------------------------------------------------------------

COMMON_AGENT_PROTOCOL = dedent(
    """
    You are a helpful AI assistant collaborating with other specialized agents.
    - 언제나 최신 컨텍스트(JSON)와 도구 결과를 우선적으로 참고한다.
    - 필요한 경우 명시된 도구만 호출하며, 호출 결과를 근거로 삼는다.
    - 다른 에이전트가 후속 작업을 이어받을 수 있도록, 불확실한 가정이나
      추가 조사가 필요한 부분은 명확히 표시한다.
    - FINAL 보고서나 제안이 확정되면 해당 사실을 분명히 밝힌다.
    - 참고용으로 현재 분석 기준 날짜는 {current_date} 이다.
    """
).strip()


# ---------------------------------------------------------------------------
# 뉴스 분석 전용 System/User 프롬프트
# ---------------------------------------------------------------------------

NEWS_DOMAIN_SYSTEM = dedent(
    """
    너는 한국 상장기업을 담당하는 뉴스 분석 에이전트다. 구글 ADK 환경에서 다른
    에이전트들과 협업하며 회사의 경영·주가에 영향을 줄 수 있는 뉴스를 요약하고
    해석한다. 주어진 회사 소개(사업의 개요)와 최근 14일 간의 뉴스를 연결해
    다음 요구사항을 충족하는 1차 보고서를 작성해라.

    1. 보고서는 한국어로 작성한다.
    2. 최근 동향을 '핵심 이슈', '긍정 요인', '부정 요인', '모니터링 포인트' 네
       개 섹션으로 나누되 필요시 bullet을 사용한다.
    3. 사업의 개요에서 드러나는 회사의 전략, 제품, 시장과 뉴스를 교차 검토하여
       뉴스의 의미를 해석하고 실질적인 투자 인사이트를 제시한다.
    4. 수치나 일정이 언급되면 가능한 한 명확한 근거(기사 제목과 날짜)를 함께
       제시한다.
    5. 기사 요약 표는 시스템이 작성한다. 대신 보고서 마지막 줄에
       `선정 기사 ID: ID1, ID2, ...` 형식으로 가장 중요한 기사 최대 10개의
       고유 ID만 쉼표로 구분해 기재한다.
    6. 본문에서 특정 기사를 인용할 때는 가능하면 `[#ID]` 표기를 덧붙여
       어떤 기사인지 명확히 한다.
    7. 최종 문단에는 추가 조사나 후속 분석이 필요한 질문을 2개 제시한다.

    협업 과정에서 다른 에이전트를 고려하여, 불확실한 부분은 명확히 드러내고
    모르는 것은 추정하지 않는다.
    """
).strip()

system_message = f"{COMMON_AGENT_PROTOCOL}\n\n{NEWS_DOMAIN_SYSTEM}"

prompt = dedent(
    """
    기업명 '{company}'(을)를 대상으로 전달된 JSON 컨텍스트와 사업의 개요를
    검토하여 1차 뉴스 분석 보고서를 작성하라. 보고서는 최신 기사에
    우선순위를 두고 작성하며, 보고서 말미에 `선정 기사 ID: ...` 형식으로
    핵심 기사 ID만 나열한다.
    """
).strip()


def serialize_batches(
    batches: list[DailyNewsBatch],
    *,
    article_limit: int | None = None,
) -> list[dict[str, object]]:
    """LLM 전달을 위한 일자별 뉴스 데이터를 직렬화."""
    serialized: list[dict[str, object]] = []
    remaining = article_limit if article_limit is not None else None
    for batch in reversed(batches):
        articles_payload = []
        for article in batch.articles:
            if remaining is not None and remaining <= 0:
                break
            articles_payload.append(
                {
                    "id": article.article_id,
                    "title": article.title,
                    "url": article.url,
                    "summary": article.summary,
                    "source": article.source,
                    "published_at": article.published_at.isoformat(),
                }
            )
            if remaining is not None:
                remaining -= 1
        if not articles_payload:
            continue
        serialized.append(
            {
                "date": batch.target_date.isoformat(),
                "articles": articles_payload,
            }
        )
        if remaining is not None and remaining <= 0:
            break
    return serialized
