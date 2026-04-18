from __future__ import annotations

from typing import Any, Dict


def build_filler_word_result(analysis: Dict[str, Any]) -> Dict[str, Any]:
    """
    Module 12: Filler Word Detection Module
    Returns filler count and highlighted positions.
    """
    metrics = analysis.get("metrics") or {}
    return {
        "filler_word_count": int(metrics.get("filler_word_count") or 0),
        "highlighted_positions": metrics.get("filler_instances") or [],
    }


__all__ = ["build_filler_word_result"]
