from __future__ import annotations

from typing import Any, Dict


def build_score_summary(analysis: Dict[str, Any]) -> Dict[str, int | None]:
    """
    Module 13: Scoring Module
    Returns score categories and overall session score.
    """
    metrics = analysis.get("metrics") or {}
    return {
        "grammar_score": metrics.get("grammar_score"),
        "fluency_score": metrics.get("fluency_score"),
        "vocabulary_score": metrics.get("vocabulary_score"),
        "clarity_score": metrics.get("clarity_score"),
        "confidence_score": metrics.get("confidence_score"),
        "overall_score": metrics.get("overall_score"),
    }


__all__ = ["build_score_summary"]
