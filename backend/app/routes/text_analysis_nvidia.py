#!/usr/bin/env python3
"""
Transcript analysis for the AI Communication Improvement Platform.

Recommended analysis model for this product's transcript-quality workflow:
- NVIDIA Llama 3.3 Nemotron Super 49B v1.5

This script follows the product documents closely:
- sentence-level issue analysis
- error explanations
- corrected sentence suggestions
- natural rewritten sentence
- filler-word detection
- session scoring with deterministic backend logic
- JSON-first output for dashboard/reporting use

Required environment variables:
- NVIDIA_API_KEY           : NVIDIA API key for integrate.api.nvidia.com
Optional environment variables:
- NVIDIA_LLM_BASE_URL      : defaults to https://integrate.api.nvidia.com/v1
- NVIDIA_LLM_MODEL         : defaults to nvidia/llama-3.3-nemotron-super-49b-v1.5

Example:
    export NVIDIA_API_KEY="your_key"
    python text_analysis_nvidia.py --transcript-json transcript.json --output-json analysis.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Tuple

from openai import OpenAI


DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_MODEL = "nvidia/llama-3.3-nemotron-super-49b-v1.5"
FILLER_PHRASES = [
    "you know",
    "i mean",
    "kind of",
    "sort of",
]
FILLER_WORDS = [
    "um",
    "uh",
    "like",
    "actually",
    "basically",
    "literally",
    "honestly",
    "well",
]


class AnalysisError(Exception):
    """Raised when transcript analysis fails."""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze transcript text with NVIDIA LLM + deterministic scoring.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--transcript-json", help="Path to transcript JSON from speech_to_text_nvidia.py")
    group.add_argument("--text-file", help="Plain text file containing transcript")
    group.add_argument("--text", help="Direct transcript text")
    parser.add_argument("--output-json", default="analysis.json", help="Where to save the analysis JSON")
    parser.add_argument("--model", default=os.environ.get("NVIDIA_LLM_MODEL", DEFAULT_MODEL), help="NVIDIA model name")
    parser.add_argument("--base-url", default=os.environ.get("NVIDIA_LLM_BASE_URL", DEFAULT_BASE_URL), help="NVIDIA base URL")
    parser.add_argument("--api-key", default=os.environ.get("NVIDIA_API_KEY"), help="NVIDIA API key")
    return parser.parse_args()


def load_transcript_text(args: argparse.Namespace) -> Tuple[str, Dict[str, Any]]:
    metadata: Dict[str, Any] = {}

    if args.transcript_json:
        payload = json.loads(Path(args.transcript_json).read_text(encoding="utf-8"))
        text = payload.get("transcript_text") or payload.get("text") or ""
        if not text.strip():
            raise AnalysisError("Transcript JSON does not contain transcript_text.")
        metadata["transcript_source"] = str(Path(args.transcript_json).resolve())
        metadata["transcript_provider"] = payload.get("provider")
        metadata["source_file"] = payload.get("source_file")
        return text.strip(), metadata

    if args.text_file:
        text = Path(args.text_file).read_text(encoding="utf-8")
        metadata["transcript_source"] = str(Path(args.text_file).resolve())
        return text.strip(), metadata

    if args.text:
        metadata["transcript_source"] = "inline"
        return args.text.strip(), metadata

    raise AnalysisError("No transcript source provided.")


def split_sentences(text: str) -> List[str]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
    return sentences if sentences else ([text.strip()] if text.strip() else [])


def tokenize_words(text: str) -> List[str]:
    return re.findall(r"[A-Za-z']+", text.lower())


def find_fillers(text: str) -> List[Dict[str, Any]]:
    lowered = text.lower()
    instances: List[Dict[str, Any]] = []

    for phrase in FILLER_PHRASES:
        for match in re.finditer(rf"\b{re.escape(phrase)}\b", lowered):
            instances.append(
                {
                    "filler": phrase,
                    "start": match.start(),
                    "end": match.end(),
                    "matched_text": text[match.start():match.end()],
                }
            )

    for word in FILLER_WORDS:
        for match in re.finditer(rf"\b{re.escape(word)}\b", lowered):
            instances.append(
                {
                    "filler": word,
                    "start": match.start(),
                    "end": match.end(),
                    "matched_text": text[match.start():match.end()],
                }
            )

    instances.sort(key=lambda item: (item["start"], item["end"]))
    return instances


def repetition_metrics(words: List[str]) -> Dict[str, Any]:
    if not words:
        return {"repeated_word_count": 0, "consecutive_repetition_count": 0, "repetition_ratio": 0.0, "top_repeated_words": []}

    counter = Counter(words)
    repeated_word_count = sum(count - 1 for count in counter.values() if count > 1)
    consecutive_repetition_count = sum(1 for i in range(1, len(words)) if words[i] == words[i - 1])
    repetition_ratio = repeated_word_count / max(len(words), 1)
    top_repeated_words = [{"word": w, "count": c} for w, c in counter.most_common(10) if c > 1]

    return {
        "repeated_word_count": repeated_word_count,
        "consecutive_repetition_count": consecutive_repetition_count,
        "repetition_ratio": round(repetition_ratio, 4),
        "top_repeated_words": top_repeated_words,
    }


def vocabulary_metrics(words: List[str]) -> Dict[str, Any]:
    if not words:
        return {"word_count": 0, "unique_word_count": 0, "unique_word_ratio": 0.0}
    unique_count = len(set(words))
    return {
        "word_count": len(words),
        "unique_word_count": unique_count,
        "unique_word_ratio": round(unique_count / len(words), 4),
    }


def sentence_metrics(sentences: List[str]) -> Dict[str, Any]:
    lengths = [len(tokenize_words(sentence)) for sentence in sentences] if sentences else []
    avg_len = statistics.mean(lengths) if lengths else 0.0
    max_len = max(lengths) if lengths else 0
    min_len = min(lengths) if lengths else 0
    return {
        "sentence_count": len(sentences),
        "average_sentence_length_words": round(avg_len, 2),
        "max_sentence_length_words": max_len,
        "min_sentence_length_words": min_len,
    }


def build_prompt(transcript_text: str, deterministic_metrics: Dict[str, Any]) -> List[Dict[str, str]]:
    schema_description = {
        "session_summary": {
            "overall_feedback": "string",
            "top_issues": ["string"],
            "improvement_suggestions": ["string"],
            "communication_style": "string",
            "confidence_indicator": "string"
        },
        "sentence_analysis": [
            {
                "original_sentence": "string",
                "issue_found": "string",
                "reason": "string",
                "corrected_sentence": "string",
                "natural_version": "string",
                "teacher_note": "string",
                "has_issue": True
            }
        ],
        "analysis_metrics": {
            "grammar_issue_count": 0,
            "tense_issue_count": 0,
            "framing_issue_count": 0,
            "awkward_phrasing_count": 0,
            "clarity_issue_count": 0
        }
    }

    system = (
        "You are an expert spoken-English coach for a product that analyzes transcript text from daily speaking practice. "
        "Return ONLY valid JSON. Do not wrap it in markdown. "
        "For each sentence, preserve the original meaning. "
        "Correct grammar, tense, framing, and awkward phrasing carefully. "
        "Natural versions should sound professional and natural, not overly formal. "
        "ONLY include sentences in the sentence_analysis array if they contain an issue (grammar, awkwardness, fillers). "
        "For any lines you correct, provide some examples in the teacher_note so the user can easily remember the rule or usage."
    )

    user = {
        "transcript_text": transcript_text,
        "deterministic_metrics": deterministic_metrics,
        "required_json_schema": schema_description,
    }

    return [
        {"role": "system", "content": system},
        {"role": "user", "content": json.dumps(user, ensure_ascii=False)},
    ]


def extract_json_object(text: str) -> Dict[str, Any]:
    cleaned = text.strip()
    if not cleaned:
        raise AnalysisError("Model returned empty content.")

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise AnalysisError(f"Model did not return valid JSON. Raw output: {cleaned}")

    candidate = cleaned[start:end + 1]
    try:
        return json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise AnalysisError(f"Failed to parse model JSON output: {exc}. Raw output: {cleaned}") from exc


def call_nvidia_llm(api_key: str, base_url: str, model: str, messages: List[Dict[str, str]]) -> Dict[str, Any]:
    client = OpenAI(api_key=api_key, base_url=base_url)
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0.2,
        top_p=0.9,
        max_tokens=4096,
    )
    content = response.choices[0].message.content or ""
    return extract_json_object(content)


def clamp_score(value: float) -> int:
    return max(0, min(100, int(round(value))))


def calculate_scores(metrics: Dict[str, Any], llm_analysis: Dict[str, Any]) -> Dict[str, int]:
    grammar_issue_count = int(llm_analysis.get("analysis_metrics", {}).get("grammar_issue_count", 0))
    filler_word_count = int(metrics.get("filler_word_count", 0))
    repetition_ratio = float(metrics.get("repetition_ratio", 0.0))
    unique_ratio = float(metrics.get("unique_word_ratio", 0.0))
    avg_sentence_len = float(metrics.get("average_sentence_length_words", 0.0))

    grammar_score = clamp_score(100 - (grammar_issue_count * 8))
    fluency_score = clamp_score(100 - (filler_word_count * 4) - (repetition_ratio * 100 * 0.8))
    vocabulary_score = clamp_score(45 + (unique_ratio * 70))

    clarity_penalty = 0.0
    if avg_sentence_len > 24:
        clarity_penalty += min((avg_sentence_len - 24) * 1.8, 20)
    clarity_penalty += min(filler_word_count * 1.5, 20)
    clarity_score = clamp_score(92 - clarity_penalty)

    confidence_score = clamp_score(88 - (filler_word_count * 2.0) - (repetition_ratio * 100 * 0.4))

    overall_score = clamp_score(
        grammar_score * 0.24
        + fluency_score * 0.19
        + vocabulary_score * 0.16
        + clarity_score * 0.21
        + confidence_score * 0.20
    )

    return {
        "grammar_score": grammar_score,
        "fluency_score": fluency_score,
        "vocabulary_score": vocabulary_score,
        "clarity_score": clarity_score,
        "confidence_score": confidence_score,
        "overall_score": overall_score,
    }


def merge_metrics(transcript_text: str, llm_analysis: Dict[str, Any]) -> Dict[str, Any]:
    sentences = split_sentences(transcript_text)
    words = tokenize_words(transcript_text)
    fillers = find_fillers(transcript_text)
    repetition = repetition_metrics(words)
    vocab = vocabulary_metrics(words)
    sent = sentence_metrics(sentences)

    grammar_issue_count = int(llm_analysis.get("analysis_metrics", {}).get("grammar_issue_count", 0))
    tense_issue_count = int(llm_analysis.get("analysis_metrics", {}).get("tense_issue_count", 0))
    framing_issue_count = int(llm_analysis.get("analysis_metrics", {}).get("framing_issue_count", 0))
    awkward_phrasing_count = int(llm_analysis.get("analysis_metrics", {}).get("awkward_phrasing_count", 0))
    clarity_issue_count = int(llm_analysis.get("analysis_metrics", {}).get("clarity_issue_count", 0))

    merged = {
        **sent,
        **vocab,
        **repetition,
        "filler_word_count": len(fillers),
        "filler_instances": fillers,
        "grammar_issue_count": grammar_issue_count,
        "tense_issue_count": tense_issue_count,
        "framing_issue_count": framing_issue_count,
        "awkward_phrasing_count": awkward_phrasing_count,
        "clarity_issue_count": clarity_issue_count,
    }
    merged.update(calculate_scores(merged, llm_analysis))
    return merged


def deterministic_metrics_for_prompt(transcript_text: str) -> Dict[str, Any]:
    sentences = split_sentences(transcript_text)
    words = tokenize_words(transcript_text)
    fillers = find_fillers(transcript_text)
    repetition = repetition_metrics(words)
    vocab = vocabulary_metrics(words)
    sent = sentence_metrics(sentences)
    return {
        **sent,
        **vocab,
        **repetition,
        "filler_word_count": len(fillers),
        "filler_examples": fillers[:20],
    }


def analyze_transcript(api_key: str, base_url: str, model: str, transcript_text: str) -> Dict[str, Any]:
    if not transcript_text.strip():
        raise AnalysisError("Transcript text is empty.")

    # Base metrics calculation
    sentences = split_sentences(transcript_text)
    chunk_size = 12
    all_sentence_analysis = []
    session_summary = {}
    analysis_metrics = {
        "grammar_issue_count": 0,
        "tense_issue_count": 0,
        "framing_issue_count": 0,
        "awkward_phrasing_count": 0,
        "clarity_issue_count": 0
    }

    # Process transcript in chunks to ensure we evaluate the entire text
    for i in range(0, len(sentences), chunk_size):
        chunk_sentences = sentences[i:i + chunk_size]
        chunk_text = " ".join(chunk_sentences)
        
        chunk_prompt_metrics = deterministic_metrics_for_prompt(chunk_text)
        messages = build_prompt(transcript_text=chunk_text, deterministic_metrics=chunk_prompt_metrics)
        
        try:
            llm_analysis = call_nvidia_llm(api_key=api_key, base_url=base_url, model=model, messages=messages)
            
            # Combine the results
            if not session_summary and "session_summary" in llm_analysis:
                session_summary = llm_analysis.get("session_summary", {})
                
            chunk_analysis = llm_analysis.get("sentence_analysis", [])
            if chunk_analysis:
                all_sentence_analysis.extend(chunk_analysis)
            
            metrics = llm_analysis.get("analysis_metrics", {})
            for key in analysis_metrics:
                if key in metrics and isinstance(metrics[key], (int, float)):
                    analysis_metrics[key] += int(metrics[key])
        except Exception as e:
            print(f"Warning: Chunk analysis failed: {e}", file=sys.stderr)
            continue

    combined_llm_analysis = {
        "session_summary": session_summary,
        "sentence_analysis": all_sentence_analysis,
        "analysis_metrics": analysis_metrics
    }
    
    merged_metrics = merge_metrics(transcript_text, combined_llm_analysis)

    result = {
        "provider": "nvidia_integrate_api",
        "model": model,
        "transcript_text": transcript_text,
        "session_summary": session_summary,
        "sentence_analysis": all_sentence_analysis,
        "metrics": merged_metrics,
        "analysis_metrics": analysis_metrics,
    }
    return result


def main() -> int:
    args = parse_args()
    if not args.api_key:
        print("ERROR: NVIDIA API key is required. Set NVIDIA_API_KEY or pass --api-key.", file=sys.stderr)
        return 1

    try:
        transcript_text, metadata = load_transcript_text(args)
        result = analyze_transcript(
            api_key=args.api_key,
            base_url=args.base_url,
            model=args.model,
            transcript_text=transcript_text,
        )
        result["metadata"] = metadata
        output_path = Path(args.output_json).expanduser().resolve()
        output_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Analysis saved to: {output_path}")
        return 0
    except AnalysisError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # pragma: no cover - defensive wrapper
        print(f"ERROR: Unexpected failure: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
