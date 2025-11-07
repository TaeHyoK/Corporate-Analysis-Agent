# News Analysis Agent for Korean Equities

이 저장소는 TradingAgents 워크플로를 참고하여 구현한 **뉴스 분석 에이전트** 모듈을 제공합니다.  
기업명(또는 티커)을 입력하면 다음 과정을 자동화하여 1차 보고서를 생성합니다.

1. **사업 개요 추출**: DART 분기보고서 XML에서 `<TITLE ...>1. 사업의 개요</TITLE>` 섹션만 파싱해 `사업개요.txt`에 저장합니다.
2. **뉴스 수집**: Google News 검색 페이지를 스크래핑하여, 오늘 날짜 기준 최근 14일 동안 일자별 최대 10건의 기사를 HBM/AI 등 주요 키워드를 포함한 스니펫과 함께 수집합니다.
3. **컨텍스트 직렬화**: 기사별 고유 ID(`G-YYYYMMDD-XX`), 제목, URL, 스니펫(summary), 출처, 게시일을 JSON으로 직렬화해 LLM 컨텍스트와 `result/<검색어>/` 폴더에 저장합니다.
4. **LLM 분석**: Google Agent Development Kit(Gemini 2.0 Flash)를 통해 System/User 프롬프트를 분리한 형태로 보고서를 생성합니다.
5. **산출물 저장**: 뉴스 원자료(`google_news.json`, `news_batches.json`)와 Markdown 보고서(`report.md`)를 동일 폴더에 기록합니다.

## 프로젝트 구조

```
deep_assignment/
├─ parser.py                 # 사업 개요 섹션 추출 스크립트
├─ src/
│  ├─ config.py             # NewsAgentConfig 데이터클래스
│  ├─ news_agent/
│  │  ├─ agent.py          # Gemini 호출 로직 및 보고서 생성
│  │  ├─ business_overview.py
│  │  ├─ toolkit.py        # 뉴스 수집 파이프라인
│  │  ├─ fetchers/
│  │  │  └─ google_news.py # BeautifulSoup 기반 Google News 스크래퍼
│  │  ├─ models.py
│  │  └─ prompts.py        # system_message / prompt 정의 + 공통 프롬프트
└─ result/<검색어>/
   ├─ google_news.json      # 기사별 raw 데이터
   ├─ news_batches.json     # 일자별 직렬화 컨텍스트
   └─ report.md             # LLM 출력 보고서
```

## 요구 사항

- Python 3.12+
- `pip install -r requirements.txt`
- 환경 변수 `GOOGLE_API_KEY` (Gemini 호출용)

## 사용 방법

1. **사업 개요 추출**
   ```bash
   python deep_assignment/parser.py --input 분기보고서.txt --output 사업개요.txt
   ```
   (필요 시 `--title` 옵션으로 섹션명 변경 가능)

2. **뉴스 분석 실행**
   ```bash
   python -m deep_assignment.src.run_news_agent 삼성전자
   ```
   - 실행 후 `result/삼성전자/`에 원본 데이터와 Markdown 보고서가 생성됩니다.
   - 다른 기업을 분석하려면 마지막 인자만 바꿔 실행하면 됩니다.

## 주요 특징

- **System/User 프롬프트 분리**: TradingAgents 스타일을 적용해 공통 협업 지침(`system_message`)과 회사별 분석 요청(`prompt`)을 구분했습니다.
- **기사 고유 ID 관리**: `news_batches.json`과 LLM 출력 모두 동일한 ID를 사용하므로, 분석 보고서에서 `[ #ID ]` 형태로 근거를 명시할 수 있습니다.
- **자동 결과 저장**: 모든 실행 결과는 `result/<검색어>/`에 누적되며, LLM에 전달된 JSON과 완성 보고서를 한 번에 검증할 수 있습니다.

## 참고/확장 아이디어

- 현재는 Google News만 사용하므로, 필요에 따라 다른 데이터 소스(예: RSS, 사내 뉴스 DB)를 `fetchers/`에 추가할 수 있습니다.
- 기사 수집량이 많아질 경우, `NewsAgentConfig.max_context_articles`를 조정하거나 사전 랭킹/클러스터링 로직을 `toolkit`에 넣어 LLM 컨텍스트를 줄일 수 있습니다.

문의 사항 또는 개선 제안이 있으면 자유롭게 공유해 주세요!
