"""분기보고서 XML에서 '1. 사업의 개요' 섹션을 추출하는 유틸리티."""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path


SECTION_PATTERN = re.compile(
    r"<SECTION-2\b[^>]*>\s*"
    r"(?P<header>.*?<TITLE[^>]*>.*?</TITLE>)"
    r"(?P<body>.*?)"
    r"</SECTION-2>",
    re.DOTALL | re.IGNORECASE,
)

TAG_PATTERN = re.compile(r"<[^>]+>")
WHITESPACE_PATTERN = re.compile(r"[ \t\f\v]+")


def extract_section_html(content: str, title_keyword: str) -> str | None:
    for match in SECTION_PATTERN.finditer(content):
        header = match.group("header")
        if title_keyword in header:
            return match.group()
    return None


def html_to_text(html_fragment: str) -> str:
    # Remove tags, unescape entities, and collapse whitespace.
    without_tags = TAG_PATTERN.sub(" ", html_fragment)
    unescaped = html.unescape(without_tags)
    normalized = WHITESPACE_PATTERN.sub(" ", unescaped)
    lines = [line.strip() for line in normalized.splitlines()]
    return "\n".join(line for line in lines if line)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="분기보고서 XML에서 '1. 사업의 개요' 섹션을 추출합니다."
    )
    parser.add_argument(
        "--input",
        default="분기보고서.txt",
        help="파싱할 분기보고서 XML 파일 경로 (기본값: 분기보고서.txt).",
    )
    parser.add_argument(
        "--output",
        default="사업개요.txt",
        help="추출 결과 저장 파일 경로 (기본값: 사업개요.txt).",
    )
    parser.add_argument(
        "--title",
        default="1. 사업의 개요",
        help="추출할 섹션의 제목 키워드 (기본값: 1. 사업의 개요).",
    )
    parser.add_argument(
        "--keep-html",
        action="store_true",
        help="Keep the raw HTML fragment instead of converting to plain text.",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        parser.error(f"입력 파일을 찾을 수 없습니다: {input_path}")

    content = input_path.read_text(encoding="utf-8")
    fragment = extract_section_html(content, args.title)
    if fragment is None:
        raise SystemExit(f"'{args.title}' 제목을 포함한 섹션을 찾지 못했습니다.")

    if args.keep_html:
        output_text = fragment
    else:
        output_text = html_to_text(fragment)

    output_path = Path(args.output)
    output_path.write_text(output_text, encoding="utf-8")
    print(f"섹션을 추출하여 {output_path.resolve()} 에 저장했습니다.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(1)
