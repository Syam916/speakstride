from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from backend.app.routes.speech_to_text_nvidia import (
    DEFAULT_LANGUAGE_CODE,
    DEFAULT_SPEECH_BASE_URL,
    SpeechToTextError,
    build_output,
    prepare_audio,
    transcribe_with_speech_nim,
)


def generate_transcript_from_audio(
    source_path: Path,
    *,
    speech_base_url: str = DEFAULT_SPEECH_BASE_URL,
    speech_api_key: str | None = None,
    language_code: str = DEFAULT_LANGUAGE_CODE,
) -> Dict[str, Any]:
    """
    Module 9: Transcript Generation Module
    Converts audio/video input into transcript text and sentence chunks.
    """
    audio_path, temp_dir = prepare_audio(source_path, keep_audio=False)
    try:
        raw_payload = transcribe_with_speech_nim(
            audio_path=audio_path,
            base_url=speech_base_url,
            api_key=speech_api_key,
            language_code=language_code,
        )
    finally:
        if temp_dir is not None:
            temp_dir.cleanup()

    stt_result = build_output(
        payload=raw_payload,
        audio_path=audio_path,
        source_path=source_path,
        language_code=language_code,
        speech_base_url=speech_base_url,
    )

    return {
        "transcript_text": stt_result.transcript_text,
        "sentence_chunks": stt_result.sentence_chunks,
        "raw_response": stt_result.raw_response,
        "audio_file_used": stt_result.audio_file_used,
        "source_file": stt_result.source_file,
        "language_code": stt_result.language_code,
        "speech_base_url": stt_result.speech_base_url,
    }


__all__ = [
    "DEFAULT_LANGUAGE_CODE",
    "DEFAULT_SPEECH_BASE_URL",
    "SpeechToTextError",
    "generate_transcript_from_audio",
]
