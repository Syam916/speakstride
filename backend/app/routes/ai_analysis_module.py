from __future__ import annotations

from typing import Any, Dict

from backend.app.routes.text_analysis_nvidia import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    AnalysisError,
    analyze_transcript,
)


def run_ai_analysis(
    transcript_text: str,
    *,
    api_key: str,
    base_url: str = DEFAULT_BASE_URL,
    model: str = DEFAULT_MODEL,
) -> Dict[str, Any]:
    """
    Module 10: AI Analysis Module
    Runs sentence-level communication quality analysis.
    """
    return analyze_transcript(
        api_key=api_key,
        base_url=base_url,
        model=model,
        transcript_text=transcript_text,
    )


__all__ = [
    "DEFAULT_BASE_URL",
    "DEFAULT_MODEL",
    "AnalysisError",
    "run_ai_analysis",
]
