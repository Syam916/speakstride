"""Analytics overview and trends for the dashboard."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pymysql
from flask import Blueprint, current_app, jsonify, request

from backend.app.jwt_util import get_bearer_user_id

bp = Blueprint("analytics", __name__)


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


def _require_authenticated_user_id():
    """Return user id or None if no valid access token (cookie or Bearer)."""
    uid = get_bearer_user_id()
    if uid is None:
        return None
    return max(1, uid)


def _compute_streak(dates_with_sessions: list[date]) -> int:
    if not dates_with_sessions:
        return 0
    day_set = set(dates_with_sessions)
    today = date.today()
    streak = 0
    d = today
    while d in day_set:
        streak += 1
        d -= timedelta(days=1)
    if streak == 0 and (today - timedelta(days=1)) in day_set:
        d = today - timedelta(days=1)
        while d in day_set:
            streak += 1
            d -= timedelta(days=1)
    return streak


def _utc_cutoff_days_ago(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def _float_or(v, default: float = 0.0) -> float:
    if v is None:
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


@bp.route("/overview", methods=["GET"])
def analytics_overview():
    user_id = _require_authenticated_user_id()
    if user_id is None:
        return jsonify({"message": "Authentication required"}), 401
    conn = _get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*) AS c FROM practice_sessions
                WHERE user_id = %s AND overall_status = 'complete'
                """,
                (user_id,),
            )
            total_sessions = int(cur.fetchone()["c"])

            cur.execute(
                """
                SELECT DISTINCT ps.session_date AS d
                FROM practice_sessions ps
                WHERE ps.user_id = %s AND ps.overall_status = 'complete'
                ORDER BY ps.session_date DESC
                """,
                (user_id,),
            )
            streak_rows = cur.fetchall()
            session_dates = [r["d"] for r in streak_rows if r["d"] is not None]
            practice_streak = _compute_streak(session_dates)

            cur.execute(
                """
                SELECT AVG(ss.overall_score) AS avg_overall
                FROM practice_sessions ps
                INNER JOIN session_scores ss ON ss.session_id = ps.id
                WHERE ps.user_id = %s AND ps.overall_status = 'complete'
                  AND ss.overall_score IS NOT NULL
                """,
                (user_id,),
            )
            avg_row = cur.fetchone()
            average_score = round(_float_or(avg_row["avg_overall"], 0.0), 1)

            t7 = _utc_cutoff_days_ago(7)
            t14 = _utc_cutoff_days_ago(14)
            cur.execute(
                """
                SELECT AVG(ss.overall_score) AS a FROM practice_sessions ps
                INNER JOIN session_scores ss ON ss.session_id = ps.id
                WHERE ps.user_id = %s AND ps.overall_status = 'complete'
                  AND ss.overall_score IS NOT NULL
                  AND ps.created_at >= %s
                """,
                (user_id, t7),
            )
            last7 = _float_or(cur.fetchone()["a"], 0.0)
            cur.execute(
                """
                SELECT AVG(ss.overall_score) AS a FROM practice_sessions ps
                INNER JOIN session_scores ss ON ss.session_id = ps.id
                WHERE ps.user_id = %s AND ps.overall_status = 'complete'
                  AND ss.overall_score IS NOT NULL
                  AND ps.created_at >= %s
                  AND ps.created_at < %s
                """,
                (user_id, t14, t7),
            )
            prev7 = _float_or(cur.fetchone()["a"], 0.0)
            if prev7 > 0:
                weekly_improvement = round(last7 - prev7, 1)
            else:
                weekly_improvement = round(last7, 1) if last7 else 0.0

            t15 = _utc_cutoff_days_ago(15)
            t30 = _utc_cutoff_days_ago(30)
            cur.execute(
                """
                SELECT AVG(sm.filler_word_count) AS early_avg FROM practice_sessions ps
                INNER JOIN session_metrics sm ON sm.session_id = ps.id
                WHERE ps.user_id = %s AND ps.overall_status = 'complete'
                  AND ps.created_at >= %s
                  AND ps.created_at < %s
                """,
                (user_id, t30, t15),
            )
            early_f = _float_or(cur.fetchone()["early_avg"], 0.0)
            cur.execute(
                """
                SELECT AVG(sm.filler_word_count) AS late_avg FROM practice_sessions ps
                INNER JOIN session_metrics sm ON sm.session_id = ps.id
                WHERE ps.user_id = %s AND ps.overall_status = 'complete'
                  AND ps.created_at >= %s
                """,
                (user_id, t15),
            )
            late_f = _float_or(cur.fetchone()["late_avg"], 0.0)
            if early_f > 0:
                filler_word_reduction = round(100.0 * (early_f - late_f) / early_f, 1)
            else:
                filler_word_reduction = 0.0

            cur.execute(
                """
                SELECT AVG(sm.unique_word_ratio) AS early_u FROM practice_sessions ps
                INNER JOIN session_metrics sm ON sm.session_id = ps.id
                WHERE ps.user_id = %s AND ps.overall_status = 'complete'
                  AND sm.unique_word_ratio IS NOT NULL
                  AND ps.created_at >= %s
                  AND ps.created_at < %s
                """,
                (user_id, t30, t15),
            )
            early_u = _float_or(cur.fetchone()["early_u"], 0.0)
            cur.execute(
                """
                SELECT AVG(sm.unique_word_ratio) AS late_u FROM practice_sessions ps
                INNER JOIN session_metrics sm ON sm.session_id = ps.id
                WHERE ps.user_id = %s AND ps.overall_status = 'complete'
                  AND sm.unique_word_ratio IS NOT NULL
                  AND ps.created_at >= %s
                """,
                (user_id, t15),
            )
            late_u = _float_or(cur.fetchone()["late_u"], 0.0)
            if early_u > 0:
                vocabulary_growth = round(100.0 * (late_u - early_u) / early_u, 1)
            else:
                vocabulary_growth = round(late_u * 100.0, 1) if late_u else 0.0

            cur.execute(
                """
                SELECT ss.grammar_score, ss.fluency_score, ss.vocabulary_score,
                       ss.clarity_score, ss.confidence_score
                FROM practice_sessions ps
                INNER JOIN session_scores ss ON ss.session_id = ps.id
                WHERE ps.user_id = %s AND ps.overall_status = 'complete'
                ORDER BY ps.created_at DESC
                LIMIT 1
                """,
                (user_id,),
            )
            last = cur.fetchone()
            if last:
                recent_scores = {
                    "grammar": round(_float_or(last["grammar_score"], average_score or 70), 1),
                    "fluency": round(_float_or(last["fluency_score"], average_score or 70), 1),
                    "vocabulary": round(_float_or(last["vocabulary_score"], average_score or 70), 1),
                    "clarity": round(_float_or(last["clarity_score"], average_score or 70), 1),
                    "confidence": round(_float_or(last["confidence_score"], average_score or 70), 1),
                }
            else:
                base = average_score if average_score else 70.0
                recent_scores = {
                    "grammar": base,
                    "fluency": base,
                    "vocabulary": base,
                    "clarity": base,
                    "confidence": base,
                }
    finally:
        conn.close()

    return (
        jsonify(
            {
                "totalSessions": total_sessions,
                "practiceStreak": practice_streak,
                "averageScore": average_score,
                "weeklyImprovement": weekly_improvement,
                "fillerWordReduction": filler_word_reduction,
                "vocabularyGrowth": vocabulary_growth,
                "recentScores": recent_scores,
            }
        ),
        200,
    )


@bp.route("/trends", methods=["GET"])
def analytics_trends():
    user_id = _require_authenticated_user_id()
    if user_id is None:
        return jsonify({"message": "Authentication required"}), 401
    try:
        days = max(1, min(int(request.args.get("days", 30)), 365))
    except ValueError:
        days = 30

    cutoff = _utc_cutoff_days_ago(days)
    conn = _get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT DATE(ps.created_at) AS day,
                       AVG(ss.overall_score) AS overall_score,
                       AVG(ss.grammar_score) AS grammar_score,
                       AVG(ss.fluency_score) AS fluency_score,
                       AVG(ss.vocabulary_score) AS vocabulary_score,
                       AVG(ss.clarity_score) AS clarity_score,
                       AVG(ss.confidence_score) AS confidence_score
                FROM practice_sessions ps
                INNER JOIN session_scores ss ON ss.session_id = ps.id
                WHERE ps.user_id = %s
                  AND ps.overall_status = 'complete'
                  AND ps.created_at >= %s
                GROUP BY DATE(ps.created_at)
                ORDER BY day ASC
                """,
                (user_id, cutoff),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    out = []
    for row in rows:
        d = row["day"]
        day_str = d.isoformat() if hasattr(d, "isoformat") else str(d)
        out.append(
            {
                "date": day_str,
                "overallScore": round(_float_or(row["overall_score"], 0.0), 1),
                "grammarScore": round(_float_or(row["grammar_score"], 0.0), 1),
                "fluencyScore": round(_float_or(row["fluency_score"], 0.0), 1),
                "vocabularyScore": round(_float_or(row["vocabulary_score"], 0.0), 1),
                "clarityScore": round(_float_or(row["clarity_score"], 0.0), 1),
                "confidenceScore": round(_float_or(row["confidence_score"], 0.0), 1),
            }
        )

    return jsonify(out), 200
