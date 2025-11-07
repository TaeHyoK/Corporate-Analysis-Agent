"""사업 개요 텍스트 로더."""

from __future__ import annotations

from pathlib import Path


def load_business_overview(path: str) -> str:
    file_path = Path(path)
    if not file_path.is_absolute():
        base_dir = Path(__file__).resolve().parents[2]
        file_path = base_dir / file_path
    if not file_path.exists():
        raise FileNotFoundError(f"사업 개요 파일을 찾을 수 없습니다: {file_path}")
    content = file_path.read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError(f"사업 개요 파일이 비어 있습니다: {file_path}")
    return content
