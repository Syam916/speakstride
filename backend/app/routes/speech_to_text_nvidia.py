#!/usr/bin/env python3
"""
Speech-to-text conversion using NVIDIA Speech NIM.

Recommended model for this product's English-speaking workflow:
- NVIDIA Parakeet CTC 1.1B English (deploy as Speech NIM / Riva ASR endpoint)

What this script does:
1. Accepts a video or audio file.
2. Extracts / normalizes audio to mono 16-bit WAV using ffmpeg.
3. Calls NVIDIA Speech NIM offline transcription endpoint.
4. Saves a transcript JSON object that the analysis script can consume.

Required environment variables:
- NVIDIA_SPEECH_BASE_URL : e.g. http://localhost:9000
  This is the base URL of your deployed NVIDIA Speech NIM endpoint.
- NVIDIA_API_KEY         : optional bearer token if your endpoint requires it

Example:
    export NVIDIA_SPEECH_BASE_URL="http://localhost:9000"
    export NVIDIA_API_KEY="your_key_if_required"
    python speech_to_text_nvidia.py input.mp4 --output-json transcript.json
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests


DEFAULT_SPEECH_BASE_URL = "http://localhost:9000"
DEFAULT_LANGUAGE_CODE = "en-US"

AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".opus", ".ogg", ".webm"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}


@dataclass
class TranscriptionResult:
    transcript_text: str
    sentence_chunks: List[Dict[str, Any]]
    raw_response: Any
    audio_file_used: str
    source_file: str
    language_code: str
    speech_base_url: str


class SpeechToTextError(Exception):
    """Raised when speech-to-text processing fails."""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Convert speech in video/audio to text with NVIDIA Speech NIM.")
    parser.add_argument("input_file", help="Path to input video or audio file")
    parser.add_argument("--output-json", default="transcript.json", help="Where to save the transcript JSON")
    parser.add_argument("--base-url", default=None, help="Speech NIM base URL. Defaults to NVIDIA_SPEECH_BASE_URL or http://localhost:9000")
    parser.add_argument("--api-key", default=None, help="Bearer token if your Speech NIM endpoint requires auth")
    parser.add_argument("--language-code", default=DEFAULT_LANGUAGE_CODE, help="Language code. Use en-US for English or multi for auto-detection")
    parser.add_argument("--keep-audio", action="store_true", help="Keep the normalized WAV file instead of deleting it")
    return parser.parse_args()


def ensure_ffmpeg() -> None:
    if shutil.which("ffmpeg") is None:
        raise SpeechToTextError("ffmpeg is required but was not found in PATH.")


def is_audio_file(path: Path) -> bool:
    return path.suffix.lower() in AUDIO_EXTENSIONS


def is_video_file(path: Path) -> bool:
    return path.suffix.lower() in VIDEO_EXTENSIONS


def normalize_to_wav(input_path: Path, output_path: Path) -> None:
    """Convert input media to mono 16-bit PCM WAV at 16kHz."""
    ensure_ffmpeg()
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-sample_fmt",
        "s16",
        str(output_path),
    ]
    completed = subprocess.run(cmd, capture_output=True, text=True)
    if completed.returncode != 0:
        raise SpeechToTextError(f"ffmpeg failed to prepare audio. stderr: {completed.stderr.strip()}")


def prepare_audio(input_path: Path, keep_audio: bool) -> tuple[Path, Optional[tempfile.TemporaryDirectory[str]]]:
    if not input_path.exists():
        raise SpeechToTextError(f"Input file not found: {input_path}")

    tmp_dir: Optional[tempfile.TemporaryDirectory[str]] = None
    if input_path.suffix.lower() == ".wav":
        return input_path, tmp_dir

    tmp_dir = tempfile.TemporaryDirectory(prefix="nvidia_stt_")
    wav_path = Path(tmp_dir.name) / f"{input_path.stem}_normalized.wav"
    normalize_to_wav(input_path, wav_path)

    if keep_audio:
        kept_path = input_path.with_name(f"{input_path.stem}_normalized.wav")
        shutil.copy2(wav_path, kept_path)
        return kept_path, tmp_dir

    return wav_path, tmp_dir


def extract_text_from_response(payload: Any) -> str:
    """Best-effort extraction for different response shapes."""
    if payload is None:
        return ""

    if isinstance(payload, str):
        return payload.strip()

    if isinstance(payload, dict):
        for key in ("text", "transcript", "utterance", "result"):
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()

        data = payload.get("data")
        if isinstance(data, list):
            parts: List[str] = []
            for item in data:
                if isinstance(item, dict):
                    for key in ("text", "transcript", "utterance"):
                        value = item.get(key)
                        if isinstance(value, str) and value.strip():
                            parts.append(value.strip())
                            break
            if parts:
                return " ".join(parts).strip()

        alternatives = payload.get("alternatives")
        if isinstance(alternatives, list):
            parts = []
            for item in alternatives:
                if isinstance(item, dict):
                    value = item.get("transcript") or item.get("text")
                    if isinstance(value, str) and value.strip():
                        parts.append(value.strip())
            if parts:
                return " ".join(parts).strip()

    return ""


def sentence_chunks_from_text(text: str) -> List[Dict[str, Any]]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
    chunks: List[Dict[str, Any]] = []
    for idx, sentence in enumerate(sentences, start=1):
        chunks.append(
            {
                "index": idx,
                "text": sentence,
                "start_ms": None,
                "end_ms": None,
            }
        )
    return chunks


def transcribe_with_speech_nim(
    audio_path: Path,
    base_url: str,
    api_key: Optional[str],
    language_code: str,
    timeout_seconds: int = 600,
) -> Any:
    endpoint = f"{base_url.rstrip('/')}/v1/audio/transcriptions"
    headers: Dict[str, str] = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    mime_type, _ = mimetypes.guess_type(str(audio_path))
    mime_type = mime_type or "audio/wav"

    with audio_path.open("rb") as audio_file:
        files = {"file": (audio_path.name, audio_file, mime_type)}
        data = {"language": language_code}
        response = requests.post(endpoint, headers=headers, data=data, files=files, timeout=timeout_seconds)

    if response.status_code >= 400:
        body = response.text.strip()
        raise SpeechToTextError(
            f"Speech NIM request failed with status {response.status_code}. Response: {body}"
        )

    content_type = response.headers.get("content-type", "")
    if "application/json" in content_type:
        return response.json()
    return {"text": response.text}


def build_output(
    payload: Any,
    audio_path: Path,
    source_path: Path,
    language_code: str,
    speech_base_url: str,
) -> TranscriptionResult:
    transcript_text = extract_text_from_response(payload)
    if not transcript_text:
        raise SpeechToTextError(
            "Unable to extract transcript text from the Speech NIM response. "
            "Inspect the saved raw_response for the exact payload shape."
        )

    sentence_chunks = sentence_chunks_from_text(transcript_text)
    return TranscriptionResult(
        transcript_text=transcript_text,
        sentence_chunks=sentence_chunks,
        raw_response=payload,
        audio_file_used=str(audio_path),
        source_file=str(source_path),
        language_code=language_code,
        speech_base_url=speech_base_url,
    )


def save_output(result: TranscriptionResult, output_json: Path) -> None:
    payload = {
        "provider": "nvidia_speech_nim",
        "recommended_model": "NVIDIA Parakeet CTC 1.1B English",
        "source_file": result.source_file,
        "audio_file_used": result.audio_file_used,
        "language_code": result.language_code,
        "speech_base_url": result.speech_base_url,
        "transcript_text": result.transcript_text,
        "sentence_chunks": result.sentence_chunks,
        "raw_response": result.raw_response,
    }
    output_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> int:
    args = parse_args()
    input_path = Path(args.input_file).expanduser().resolve()
    output_path = Path(args.output_json).expanduser().resolve()
    base_url = args.base_url or __import__("os").environ.get("NVIDIA_SPEECH_BASE_URL", DEFAULT_SPEECH_BASE_URL)
    api_key = args.api_key or __import__("os").environ.get("NVIDIA_API_KEY")

    temp_dir: Optional[tempfile.TemporaryDirectory[str]] = None
    try:
        audio_path, temp_dir = prepare_audio(input_path, keep_audio=args.keep_audio)
        raw_payload = transcribe_with_speech_nim(
            audio_path=audio_path,
            base_url=base_url,
            api_key=api_key,
            language_code=args.language_code,
        )
        result = build_output(
            payload=raw_payload,
            audio_path=audio_path,
            source_path=input_path,
            language_code=args.language_code,
            speech_base_url=base_url,
        )
        save_output(result, output_path)
        print(f"Transcript saved to: {output_path}")
        return 0
    except SpeechToTextError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        if temp_dir is not None:
            temp_dir.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
