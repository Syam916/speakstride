import pymysql
from flask import Blueprint, current_app, jsonify, request

from backend.app.jwt_util import get_bearer_user_id

bp = Blueprint("sessions", __name__)


def _get_db_connection():
    cfg = current_app.config
    return pymysql.connect(
        host=cfg["MYSQL_HOST"],
        port=cfg["MYSQL_PORT"],
        user=cfg["MYSQL_USER"],
        password=cfg["MYSQL_PASSWORD"],
        database=cfg["MYSQL_DATABASE"],
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )


def _resolve_user_id() -> int:
    uid = get_bearer_user_id()
    if uid is not None:
        return max(1, uid)

    raw = (request.args.get("user_id") or "1").strip()
    try:
        return max(1, int(raw))
    except ValueError:
        return 1


def _status_to_client(overall_status: str) -> str:
    if overall_status == "complete":
        return "completed"
    return overall_status or "pending"


@bp.route("", methods=["GET"])
def get_sessions():
    limit = max(1, min(int(request.args.get("limit", 20)), 100))
    offset = max(0, int(request.args.get("offset", 0)))
    user_id = _resolve_user_id()

    conn = _get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    ps.id,
                    ps.user_id,
                    ps.prompt_id,
                    ps.mode,
                    ps.overall_status,
                    ps.duration_seconds,
                    ps.created_at,
                    ss.overall_score,
                    ss.grammar_score,
                    ss.fluency_score,
                    ss.vocabulary_score,
                    ss.clarity_score,
                    ss.confidence_score
                FROM practice_sessions ps
                LEFT JOIN session_scores ss ON ss.session_id = ps.id
                WHERE ps.user_id = %s
                ORDER BY ps.created_at DESC
                LIMIT %s OFFSET %s
                """,
                (user_id, limit, offset),
            )
            rows = cur.fetchall()

            cur.execute("SELECT COUNT(*) AS total FROM practice_sessions WHERE user_id=%s", (user_id,))
            total = int(cur.fetchone()["total"])
    finally:
        conn.close()

    sessions = [
        {
            "id": int(row["id"]),
            "userId": int(row["user_id"]),
            "promptId": row["prompt_id"],
            "type": "guided" if row["mode"] == "prompt" else "free",
            "status": _status_to_client(row["overall_status"]),
            "durationSeconds": row["duration_seconds"],
            "overallScore": float(row["overall_score"]) if row["overall_score"] is not None else None,
            "grammarScore": float(row["grammar_score"]) if row["grammar_score"] is not None else None,
            "fluencyScore": float(row["fluency_score"]) if row["fluency_score"] is not None else None,
            "vocabularyScore": float(row["vocabulary_score"]) if row["vocabulary_score"] is not None else None,
            "clarityScore": float(row["clarity_score"]) if row["clarity_score"] is not None else None,
            "confidenceScore": float(row["confidence_score"]) if row["confidence_score"] is not None else None,
            "createdAt": row["created_at"].isoformat(),
        }
        for row in rows
    ]

    return jsonify({"sessions": sessions, "total": total}), 200


@bp.route("/<int:session_id>", methods=["GET"])
def get_session(session_id: int):
    user_id = _resolve_user_id()
    conn = _get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    ps.id,
                    ps.user_id,
                    ps.prompt_id,
                    ps.mode,
                    ps.overall_status,
                    ps.duration_seconds,
                    ps.created_at,
                    t.full_text AS transcript_text,
                    p.title AS prompt_title,
                    ss.overall_score,
                    ss.grammar_score,
                    ss.fluency_score,
                    ss.vocabulary_score,
                    ss.clarity_score,
                    ss.confidence_score
                FROM practice_sessions ps
                LEFT JOIN transcripts t ON t.session_id = ps.id
                LEFT JOIN prompts p ON p.id = ps.prompt_id
                LEFT JOIN session_scores ss ON ss.session_id = ps.id
                WHERE ps.id = %s AND ps.user_id = %s
                LIMIT 1
                """,
                (session_id, user_id),
            )
            row = cur.fetchone()
            if not row:
                return jsonify({"error": "Session not found"}), 404

            cur.execute(
                """
                SELECT id, original_sentence, issue_found, corrected_sentence, natural_sentence, teacher_note, severity
                FROM sentence_analysis
                WHERE session_id = %s
                ORDER BY sentence_sequence_no ASC, id ASC
                """,
                (session_id,),
            )
            feedback_rows = cur.fetchall()
    finally:
        conn.close()

    feedback = [
        {
            "id": int(item["id"]),
            "originalSentence": item["original_sentence"] or "",
            "issue": item["issue_found"] or "",
            "correctedVersion": item["corrected_sentence"] or "",
            "naturalVersion": item["natural_sentence"] or "",
            "explanation": item["teacher_note"] or "",
            "severity": item["severity"] or "medium",
        }
        for item in feedback_rows
    ]

    payload = {
        "id": int(row["id"]),
        "userId": int(row["user_id"]),
        "promptId": row["prompt_id"],
        "type": "guided" if row["mode"] == "prompt" else "free",
        "status": _status_to_client(row["overall_status"]),
        "durationSeconds": row["duration_seconds"],
        "overallScore": float(row["overall_score"]) if row["overall_score"] is not None else None,
        "grammarScore": float(row["grammar_score"]) if row["grammar_score"] is not None else None,
        "fluencyScore": float(row["fluency_score"]) if row["fluency_score"] is not None else None,
        "vocabularyScore": float(row["vocabulary_score"]) if row["vocabulary_score"] is not None else None,
        "clarityScore": float(row["clarity_score"]) if row["clarity_score"] is not None else None,
        "confidenceScore": float(row["confidence_score"]) if row["confidence_score"] is not None else None,
        "createdAt": row["created_at"].isoformat(),
        "transcript": row["transcript_text"],
        "promptTitle": row["prompt_title"],
        "feedback": feedback,
        "improvementTips": [],
    }

    return jsonify(payload), 200
