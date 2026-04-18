import os
import re
import threading
import time
import uuid
import base64
from pathlib import Path

import jwt
import pymysql
import requests
from flask import Blueprint, current_app, jsonify, request
from werkzeug.utils import secure_filename

from backend.app.routes.ai_analysis_module import (
    AnalysisError,
    DEFAULT_BASE_URL as DEFAULT_LLM_BASE_URL,
    DEFAULT_MODEL as DEFAULT_LLM_MODEL,
    run_ai_analysis,
)
from backend.app.routes.filler_word_detection_module import build_filler_word_result
from backend.app.routes.performance_tracking_module import build_performance_metrics
from backend.app.routes.scoring_module import build_score_summary
from backend.app.routes.sentence_correction_module import build_sentence_corrections
from backend.app.routes.transcript_generation_module import (
    DEFAULT_LANGUAGE_CODE,
    DEFAULT_SPEECH_BASE_URL,
    SpeechToTextError,
    generate_transcript_from_audio,
)


bp = Blueprint("transcripts", __name__)
ASYNC_ANALYSIS_JOBS: dict[str, dict] = {}
ASYNC_ANALYSIS_JOBS_LOCK = threading.Lock()

ALLOWED_TRANSCRIPT_EXTENSIONS = {
    "txt",
    "pdf",
    "doc",
    "docx",
    "md",
    "rtf",
    "vtt",
    "srt",
}
PROCESSABLE_TRANSCRIPT_EXTENSIONS = {"txt", "md", "rtf", "vtt", "srt", "docx"}

ALLOWED_AUDIO_EXTENSIONS = {
    "wav",
    "mp3",
    "m4a",
    "aac",
    "flac",
    "opus",
    "ogg",
    "webm",
    "mp4",
    "mov",
    "mkv",
    "avi",
    "m4v",
}
DEFAULT_DEEPGRAM_BASE_URL = "https://api.deepgram.com/v1"


def _allowed_file(filename: str) -> bool:
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_TRANSCRIPT_EXTENSIONS or ext in ALLOWED_AUDIO_EXTENSIONS


def _transcript_text_from_file(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".docx":
        from docx import Document

        doc = Document(str(path))
        parts: list[str] = []
        for para in doc.paragraphs:
            t = para.text.strip()
            if t:
                parts.append(t)
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    parts.append(" ".join(cells))
        return "\n".join(parts).strip()

    text = path.read_text(encoding="utf-8", errors="ignore")
    if ext == ".vtt":
        lines = []
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.upper() == "WEBVTT":
                continue
            if "-->" in stripped:
                continue
            if stripped.isdigit():
                continue
            lines.append(stripped)
        return " ".join(lines).strip()
    if ext == ".srt":
        lines = []
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            if "-->" in stripped:
                continue
            if stripped.isdigit():
                continue
            lines.append(stripped)
        return " ".join(lines).strip()
    if ext == ".rtf":
        compact = " ".join(text.splitlines())
        return compact.replace("\\par", " ").replace("{", " ").replace("}", " ").strip()
    return text.strip()


def _get_llm_config() -> tuple[str, str, str]:
    api_key = (request.form.get("llm_api_key") or os.environ.get("NVIDIA_API_KEY") or "").strip()
    base_url = (request.form.get("llm_base_url") or os.environ.get("NVIDIA_LLM_BASE_URL") or DEFAULT_LLM_BASE_URL).strip()
    model = (request.form.get("llm_model") or os.environ.get("NVIDIA_LLM_MODEL") or DEFAULT_LLM_MODEL).strip()
    return api_key, base_url, model


def _get_speech_config() -> tuple[str, str | None, str]:
    base_url = (
        request.form.get("speech_base_url")
        or os.environ.get("NVIDIA_SPEECH_BASE_URL")
        or DEFAULT_SPEECH_BASE_URL
    ).strip()
    api_key = request.form.get("speech_api_key") or os.environ.get("NVIDIA_API_KEY")
    language_code = (request.form.get("language_code") or DEFAULT_LANGUAGE_CODE).strip()
    return base_url, api_key, language_code


def _get_db_connection():
    cfg = current_app.config
    return pymysql.connect(
        host=cfg["MYSQL_HOST"],
        port=cfg["MYSQL_PORT"],
        user=cfg["MYSQL_USER"],
        password=cfg["MYSQL_PASSWORD"],
        database=cfg["MYSQL_DATABASE"],
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )


def _resolve_user_id() -> int:
    auth_header = (request.headers.get("Authorization") or "").strip()
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            try:
                payload = jwt.decode(token, current_app.config["JWT_SECRET_KEY"], algorithms=["HS256"])
                sub = payload.get("sub")
                if sub is not None:
                    return max(1, int(sub))
            except Exception:
                # Fallback to explicit user_id/default for backward compatibility.
                pass

    json_body = request.get_json(silent=True) or {}
    if isinstance(json_body, dict) and json_body.get("user_id") is not None:
        try:
            return max(1, int(json_body["user_id"]))
        except (TypeError, ValueError):
            pass

    raw = (request.form.get("user_id") or request.args.get("user_id") or "1").strip()
    try:
        return max(1, int(raw))
    except ValueError:
        return 1


def _estimate_sentence_count(text: str) -> int:
    return len([s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]) if text.strip() else 0


def _set_async_job(job_id: str, **fields):
    with ASYNC_ANALYSIS_JOBS_LOCK:
        existing = ASYNC_ANALYSIS_JOBS.get(job_id, {})
        existing.update(fields)
        ASYNC_ANALYSIS_JOBS[job_id] = existing


def _get_json_llm_config(payload: dict) -> tuple[str, str, str]:
    api_key = (payload.get("llm_api_key") or os.environ.get("NVIDIA_API_KEY") or "").strip()
    base_url = (payload.get("llm_base_url") or os.environ.get("NVIDIA_LLM_BASE_URL") or DEFAULT_LLM_BASE_URL).strip()
    model = (payload.get("llm_model") or os.environ.get("NVIDIA_LLM_MODEL") or DEFAULT_LLM_MODEL).strip()
    return api_key, base_url, model


def _build_analysis_from_text_request(payload: dict) -> tuple[str, dict]:
    transcript_text = (payload.get("transcript_text") or "").strip()
    if not transcript_text:
        raise AnalysisError("transcript_text is required.")
    llm_api_key, llm_base_url, llm_model = _get_json_llm_config(payload)
    if not llm_api_key:
        raise AnalysisError("NVIDIA LLM API key is required (NVIDIA_API_KEY or llm_api_key).")
    analysis = run_ai_analysis(
        api_key=llm_api_key,
        base_url=llm_base_url,
        model=llm_model,
        transcript_text=transcript_text,
    )
    return transcript_text, analysis


def _transcribe_audio_with_deepgram(*, audio_bytes: bytes, mime_type: str | None = None) -> str:
    api_key = (os.environ.get("DEEPGRAM_API_KEY") or "").strip()
    if not api_key:
        raise AnalysisError("DEEPGRAM_API_KEY is required for audio-first async analysis.")

    base_url = (os.environ.get("DEEPGRAM_BASE_URL") or DEFAULT_DEEPGRAM_BASE_URL).strip().rstrip("/")
    endpoint = (
        f"{base_url}/listen"
        "?model=nova-2"
        "&smart_format=true"
        "&punctuate=true"
        "&language=en-US"
    )
    headers = {
        "Authorization": f"Token {api_key}",
        "Content-Type": (mime_type or "audio/webm").strip(),
    }
    response = requests.post(endpoint, headers=headers, data=audio_bytes, timeout=240)
    if response.status_code >= 400:
        raise AnalysisError(f"Deepgram transcription failed ({response.status_code}): {response.text.strip()}")
    payload = response.json()

    transcript_text = (
        payload.get("results", {})
        .get("channels", [{}])[0]
        .get("alternatives", [{}])[0]
        .get("transcript", "")
        .strip()
    )
    if not transcript_text:
        raise AnalysisError("Deepgram returned empty transcript for provided audio.")
    return transcript_text


def _persist_analysis_to_db(
    *,
    user_id: int,
    mode: str,
    source_path: Path,
    input_is_audio: bool,
    transcript_text: str,
    analysis: dict,
) -> int:
    metrics = analysis.get("metrics") or {}
    sentence_items = analysis.get("sentence_analysis") or []

    conn = _get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO practice_sessions
                    (user_id, session_date, mode, video_file_path, audio_file_path, duration_seconds,
                     transcript_status, analysis_status, overall_status)
                VALUES
                    (%s, CURDATE(), %s, %s, %s, %s, 'success', 'success', 'complete')
                """,
                (
                    user_id,
                    mode,
                    str(source_path) if input_is_audio else None,
                    str(source_path) if input_is_audio else None,
                    metrics.get("speaking_duration_seconds"),
                ),
            )
            session_id = int(cur.lastrowid)

            cur.execute(
                """
                INSERT INTO transcripts
                    (session_id, full_text, word_count, sentence_count, provider_name)
                VALUES
                    (%s, %s, %s, %s, %s)
                """,
                (
                    session_id,
                    transcript_text,
                    metrics.get("word_count"),
                    metrics.get("sentence_count") or _estimate_sentence_count(transcript_text),
                    analysis.get("provider"),
                ),
            )

            cur.execute(
                """
                INSERT INTO session_scores
                    (session_id, grammar_score, fluency_score, vocabulary_score,
                     clarity_score, confidence_score, overall_score)
                VALUES
                    (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    session_id,
                    metrics.get("grammar_score"),
                    metrics.get("fluency_score"),
                    metrics.get("vocabulary_score"),
                    metrics.get("clarity_score"),
                    metrics.get("confidence_score"),
                    metrics.get("overall_score"),
                ),
            )

            cur.execute(
                """
                INSERT INTO session_metrics
                    (session_id, grammar_issue_count, tense_issue_count, filler_word_count,
                     repeated_word_count, unique_word_ratio, average_sentence_length, speaking_duration_seconds)
                VALUES
                    (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    session_id,
                    metrics.get("grammar_issue_count", 0),
                    metrics.get("tense_issue_count", 0),
                    metrics.get("filler_word_count", 0),
                    metrics.get("repeated_word_count", 0),
                    metrics.get("unique_word_ratio"),
                    metrics.get("average_sentence_length_words"),
                    metrics.get("speaking_duration_seconds"),
                ),
            )

            for index, item in enumerate(sentence_items, start=1):
                cur.execute(
                    """
                    INSERT INTO sentence_analysis
                        (session_id, sentence_sequence_no, original_sentence, issue_found, issue_category,
                         reason_text, corrected_sentence, natural_sentence, teacher_note, severity)
                    VALUES
                        (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        session_id,
                        index,
                        item.get("original_sentence", ""),
                        item.get("issue_found"),
                        item.get("issue_category"),
                        item.get("reason"),
                        item.get("corrected_sentence"),
                        item.get("natural_version"),
                        item.get("teacher_note"),
                        "medium",
                    ),
                )

        conn.commit()
        return session_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _run_async_analysis_job(
    *,
    app,
    job_id: str,
    user_id: int,
    mode: str,
    source_path: Path,
    input_is_audio: bool,
    transcript_text: str,
    duration_seconds: int | None,
    llm_api_key: str,
    llm_base_url: str,
    llm_model: str,
):
    with app.app_context():
        try:
            _set_async_job(job_id, status="running", updated_at=time.time())
            analysis = run_ai_analysis(
                api_key=llm_api_key,
                base_url=llm_base_url,
                model=llm_model,
                transcript_text=transcript_text,
            )
            if duration_seconds is not None:
                analysis.setdefault("metrics", {})
                analysis["metrics"]["speaking_duration_seconds"] = duration_seconds

            session_id = _persist_analysis_to_db(
                user_id=user_id,
                mode=mode,
                source_path=source_path,
                input_is_audio=input_is_audio,
                transcript_text=transcript_text,
                analysis=analysis,
            )
            _set_async_job(
                job_id,
                status="completed",
                session_id=session_id,
                updated_at=time.time(),
            )
        except Exception as exc:
            _set_async_job(
                job_id,
                status="failed",
                error=str(exc),
                updated_at=time.time(),
            )


@bp.route("/upload", methods=["POST"])
def upload_transcript():
    if "file" not in request.files:
        return jsonify({"message": "No file part in request"}), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({"message": "No file selected"}), 400

    if not _allowed_file(file.filename):
        return (
            jsonify(
                {
                    "message": "Unsupported file type. Allowed formats: "
                    + ", ".join(sorted(ALLOWED_TRANSCRIPT_EXTENSIONS))
                }
            ),
            400,
        )

    cfg = current_app.config
    base_upload = Path(cfg["UPLOAD_FOLDER"])
    target_dir = base_upload / "transcripts"
    target_dir.mkdir(parents=True, exist_ok=True)

    safe_name = secure_filename(file.filename)
    save_path = target_dir / safe_name

    # If file exists, add numeric suffix
    counter = 1
    stem = save_path.stem
    suffix = save_path.suffix
    while save_path.exists():
        save_path = target_dir / f"{stem}_{counter}{suffix}"
        counter += 1

    file.save(str(save_path))

    return (
        jsonify(
            {
                "message": "Transcript uploaded successfully",
                "file_name": safe_name,
                "stored_path": str(save_path),
            }
        ),
        201,
    )


@bp.route("/process", methods=["POST"])
def process_upload():
    if "file" not in request.files:
        return jsonify({"message": "No file part in request"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"message": "No file selected"}), 400

    if not _allowed_file(file.filename):
        return (
            jsonify(
                {
                    "message": "Unsupported file type. Allowed formats: "
                    + ", ".join(sorted(ALLOWED_TRANSCRIPT_EXTENSIONS | ALLOWED_AUDIO_EXTENSIONS))
                }
            ),
            400,
        )

    llm_api_key, llm_base_url, llm_model = _get_llm_config()
    if not llm_api_key:
        return jsonify({"message": "NVIDIA LLM API key is required (NVIDIA_API_KEY or llm_api_key)."}), 400

    cfg = current_app.config
    base_upload = Path(cfg["UPLOAD_FOLDER"])
    safe_name = secure_filename(file.filename)
    ext = safe_name.rsplit(".", 1)[1].lower()

    target_root = "audio" if ext in ALLOWED_AUDIO_EXTENSIONS else "transcripts"
    target_dir = base_upload / target_root
    target_dir.mkdir(parents=True, exist_ok=True)
    save_path = target_dir / safe_name

    counter = 1
    stem = save_path.stem
    suffix = save_path.suffix
    while save_path.exists():
        save_path = target_dir / f"{stem}_{counter}{suffix}"
        counter += 1

    file.save(str(save_path))

    try:
        if ext in ALLOWED_AUDIO_EXTENSIONS:
            speech_base_url, speech_api_key, language_code = _get_speech_config()
            transcript_payload = generate_transcript_from_audio(
                source_path=save_path,
                speech_base_url=speech_base_url,
                speech_api_key=speech_api_key,
                language_code=language_code,
            )
            transcript_text = transcript_payload["transcript_text"]
            transcript_source = "speech_to_text_nvidia"
        else:
            if ext not in PROCESSABLE_TRANSCRIPT_EXTENSIONS:
                return (
                    jsonify(
                        {
                            "message": "This transcript format can be uploaded but not auto-analyzed yet. "
                            "Use TXT, MD, RTF, VTT, SRT, or DOCX for analysis."
                        }
                    ),
                    400,
                )
            transcript_text = _transcript_text_from_file(save_path)
            if not transcript_text:
                return jsonify({"message": "Uploaded transcript file is empty or unreadable."}), 400
            transcript_source = "uploaded_transcript"

        analysis = run_ai_analysis(
            api_key=llm_api_key,
            base_url=llm_base_url,
            model=llm_model,
            transcript_text=transcript_text,
        )
        sentence_corrections = build_sentence_corrections(analysis)
        filler_word_detection = build_filler_word_result(analysis)
        score_summary = build_score_summary(analysis)
        performance_tracking = build_performance_metrics(analysis)
        user_id = _resolve_user_id()
        session_id = _persist_analysis_to_db(
            user_id=user_id,
            mode="free",
            source_path=save_path,
            input_is_audio=ext in ALLOWED_AUDIO_EXTENSIONS,
            transcript_text=transcript_text,
            analysis=analysis,
        )

        return (
            jsonify(
                {
                    "message": "File processed and analyzed successfully",
                    "session_id": session_id,
                    "file_name": save_path.name,
                    "stored_path": str(save_path),
                    "input_type": "audio" if ext in ALLOWED_AUDIO_EXTENSIONS else "transcript",
                    "transcript_source": transcript_source,
                    "transcript_text": transcript_text,
                    "analysis": analysis,
                    "module_outputs": {
                        "sentence_correction": sentence_corrections,
                        "filler_word_detection": filler_word_detection,
                        "scoring": score_summary,
                        "performance_tracking": performance_tracking,
                    },
                }
            ),
            200,
        )
    except SpeechToTextError as exc:
        return jsonify({"message": f"Speech-to-text failed: {exc}"}), 500
    except AnalysisError as exc:
        return jsonify({"message": f"Text analysis failed: {exc}"}), 500
    except Exception as exc:  # pragma: no cover - defensive wrapper
        return jsonify({"message": f"Unexpected processing failure: {exc}"}), 500


@bp.route("/modules/transcript-generation", methods=["POST"])
def module_transcript_generation():
    if "file" not in request.files:
        return jsonify({"message": "No file part in request"}), 400
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"message": "No file selected"}), 400
    if "." not in file.filename:
        return jsonify({"message": "Unsupported file type."}), 400

    safe_name = secure_filename(file.filename)
    ext = safe_name.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        return jsonify({"message": "Only audio/video files are supported for transcript generation."}), 400

    cfg = current_app.config
    base_upload = Path(cfg["UPLOAD_FOLDER"])
    target_dir = base_upload / "audio"
    target_dir.mkdir(parents=True, exist_ok=True)
    save_path = target_dir / safe_name

    counter = 1
    stem = save_path.stem
    suffix = save_path.suffix
    while save_path.exists():
        save_path = target_dir / f"{stem}_{counter}{suffix}"
        counter += 1

    file.save(str(save_path))

    speech_base_url, speech_api_key, language_code = _get_speech_config()
    try:
        transcript_payload = generate_transcript_from_audio(
            source_path=save_path,
            speech_base_url=speech_base_url,
            speech_api_key=speech_api_key,
            language_code=language_code,
        )
        return jsonify(transcript_payload), 200
    except SpeechToTextError as exc:
        return jsonify({"message": f"Speech-to-text failed: {exc}"}), 500


@bp.route("/modules/analysis", methods=["POST"])
def module_ai_analysis():
    payload = request.get_json(silent=True) or {}
    try:
        transcript_text, analysis = _build_analysis_from_text_request(payload)
        return jsonify({"transcript_text": transcript_text, "analysis": analysis}), 200
    except AnalysisError as exc:
        return jsonify({"message": f"Text analysis failed: {exc}"}), 400


@bp.route("/modules/sentence-correction", methods=["POST"])
def module_sentence_correction():
    payload = request.get_json(silent=True) or {}
    try:
        transcript_text, analysis = _build_analysis_from_text_request(payload)
        return (
            jsonify(
                {
                    "transcript_text": transcript_text,
                    "sentence_corrections": build_sentence_corrections(analysis),
                }
            ),
            200,
        )
    except AnalysisError as exc:
        return jsonify({"message": f"Sentence correction failed: {exc}"}), 400


@bp.route("/modules/filler-word-detection", methods=["POST"])
def module_filler_word_detection():
    payload = request.get_json(silent=True) or {}
    try:
        transcript_text, analysis = _build_analysis_from_text_request(payload)
        return (
            jsonify(
                {
                    "transcript_text": transcript_text,
                    "filler_word_detection": build_filler_word_result(analysis),
                }
            ),
            200,
        )
    except AnalysisError as exc:
        return jsonify({"message": f"Filler word detection failed: {exc}"}), 400


@bp.route("/modules/scoring", methods=["POST"])
def module_scoring():
    payload = request.get_json(silent=True) or {}
    try:
        transcript_text, analysis = _build_analysis_from_text_request(payload)
        return (
            jsonify(
                {
                    "transcript_text": transcript_text,
                    "scores": build_score_summary(analysis),
                }
            ),
            200,
        )
    except AnalysisError as exc:
        return jsonify({"message": f"Scoring failed: {exc}"}), 400


@bp.route("/modules/performance-tracking", methods=["POST"])
def module_performance_tracking():
    payload = request.get_json(silent=True) or {}
    try:
        transcript_text, analysis = _build_analysis_from_text_request(payload)
        return (
            jsonify(
                {
                    "transcript_text": transcript_text,
                    "performance_tracking": build_performance_metrics(analysis),
                }
            ),
            200,
        )
    except AnalysisError as exc:
        return jsonify({"message": f"Performance tracking failed: {exc}"}), 400


@bp.route("/process-async-json", methods=["POST"])
def process_async_json():
    payload = request.get_json(silent=True) or {}
    client_transcript = (payload.get("transcript_text") or "").strip()
    transcript_text = client_transcript

    llm_api_key, llm_base_url, llm_model = _get_json_llm_config(payload)
    if not llm_api_key:
        return jsonify({"message": "NVIDIA LLM API key is required (NVIDIA_API_KEY or llm_api_key)."}), 400

    try:
        duration_seconds = int(payload.get("duration_seconds")) if payload.get("duration_seconds") is not None else None
    except (ValueError, TypeError):
        duration_seconds = None

    user_id = _resolve_user_id()
    mode = (payload.get("mode") or "free").strip() or "free"

    cfg = current_app.config
    base_upload = Path(cfg["UPLOAD_FOLDER"])
    audio_dir = base_upload / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    job_id = str(uuid.uuid4())
    source_path = audio_dir / f"async_{job_id}.txt"
    input_is_audio = False

    audio_base64 = payload.get("audio_base64")
    audio_mime_type = (payload.get("audio_mime_type") or "").strip().lower()
    decoded_audio_bytes: bytes | None = None
    if isinstance(audio_base64, str) and audio_base64.strip():
        ext = ".webm"
        if "wav" in audio_mime_type:
            ext = ".wav"
        elif "mp3" in audio_mime_type or "mpeg" in audio_mime_type:
            ext = ".mp3"
        elif "ogg" in audio_mime_type:
            ext = ".ogg"
        source_path = audio_dir / f"async_{job_id}{ext}"
        try:
            encoded_part = audio_base64.split(",", 1)[1] if "," in audio_base64 else audio_base64
            decoded_audio_bytes = base64.b64decode(encoded_part)
            source_path.write_bytes(decoded_audio_bytes)
            input_is_audio = True
        except Exception:
            input_is_audio = False

    # When the client sends both audio and a live-assembled transcript, keep the client text
    # for analysis. Batch STT on the uploaded blob can diverge from streaming finals or clip
    # content; the UI transcript should be what we score and store.
    if input_is_audio and decoded_audio_bytes:
        try:
            dg_transcript = _transcribe_audio_with_deepgram(
                audio_bytes=decoded_audio_bytes,
                mime_type=audio_mime_type or "audio/webm",
            )
        except AnalysisError as exc:
            return jsonify({"message": str(exc)}), 400
        transcript_text = client_transcript if client_transcript else dg_transcript
    elif transcript_text:
        source_path.write_text(transcript_text, encoding="utf-8")
    else:
        return jsonify({"message": "Provide audio_base64 or transcript_text"}), 400

    _set_async_job(
        job_id,
        status="queued",
        created_at=time.time(),
        updated_at=time.time(),
        session_id=None,
        error=None,
    )

    thread = threading.Thread(
        target=_run_async_analysis_job,
        kwargs={
            "app": current_app._get_current_object(),
            "job_id": job_id,
            "user_id": user_id,
            "mode": mode,
            "source_path": source_path,
            "input_is_audio": input_is_audio,
            "transcript_text": transcript_text,
            "duration_seconds": duration_seconds,
            "llm_api_key": llm_api_key,
            "llm_base_url": llm_base_url,
            "llm_model": llm_model,
        },
        daemon=True,
    )
    thread.start()

    return jsonify({"job_id": job_id, "status": "queued"}), 202


@bp.route("/jobs/<job_id>", methods=["GET"])
def get_async_job(job_id: str):
    with ASYNC_ANALYSIS_JOBS_LOCK:
        job = ASYNC_ANALYSIS_JOBS.get(job_id)

    if not job:
        return jsonify({"message": "Job not found"}), 404

    return (
        jsonify(
            {
                "job_id": job_id,
                "status": job.get("status"),
                "session_id": job.get("session_id"),
                "error": job.get("error"),
                "created_at": job.get("created_at"),
                "updated_at": job.get("updated_at"),
            }
        ),
        200,
    )

