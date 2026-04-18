from __future__ import annotations

from typing import Any, Dict, List


def build_sentence_corrections(analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Module 11: Sentence Correction Module
    Provides per-sentence correction payload.
    """
    sentence_items = analysis.get("sentence_analysis") or []
    return [
        {
            "original_sentence": item.get("original_sentence", ""),
            "issue": item.get("issue_found") or "",
            "correction": item.get("corrected_sentence") or "",
            "natural_version": item.get("natural_version") or "",
            "explanation": item.get("teacher_note") or item.get("reason") or "",
        }
        for item in sentence_items
    ]


__all__ = ["build_sentence_corrections"]
