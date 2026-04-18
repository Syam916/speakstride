from __future__ import annotations

from typing import Any, Dict


def build_performance_metrics(analysis: Dict[str, Any]) -> Dict[str, Any]:
    """
    Module 14: Performance Tracking Module
    Returns metrics used to track speaking improvement over time.
    """
    metrics = analysis.get("metrics") or {}
    return {
        "grammar_mistakes": metrics.get("grammar_issue_count", 0),
        "filler_words": metrics.get("filler_word_count", 0),
        "vocabulary_diversity": metrics.get("unique_word_ratio"),
        "speaking_duration_seconds": metrics.get("speaking_duration_seconds"),
        "session_scores": {
            "grammar": metrics.get("grammar_score"),
            "fluency": metrics.get("fluency_score"),
            "vocabulary": metrics.get("vocabulary_score"),
            "clarity": metrics.get("clarity_score"),
            "confidence": metrics.get("confidence_score"),
            "overall": metrics.get("overall_score"),
        },
    }


__all__ = ["build_performance_metrics"]
