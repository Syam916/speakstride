from datetime import date, datetime, timedelta

import pymysql
from flask import Blueprint, current_app, jsonify, request

from backend.app.jwt_util import get_bearer_user_id

bp = Blueprint("users", __name__)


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


def _ensure_profile_row(cur, user_id: int) -> None:
    cur.execute("SELECT id FROM user_profiles WHERE user_id=%s", (user_id,))
    if not cur.fetchone():
        cur.execute("INSERT INTO user_profiles (user_id) VALUES (%s)", (user_id,))


def _practice_streak(session_dates: list[date]) -> int:
    if not session_dates:
        return 0
    dates_set = set(session_dates)
    today = date.today()
    if today in dates_set:
        cur = today
    elif (today - timedelta(days=1)) in dates_set:
        cur = today - timedelta(days=1)
    else:
        return 0
    streak = 0
    while cur in dates_set:
        streak += 1
        cur -= timedelta(days=1)
    return streak


_SQL_PROFILE_WITH_DAILY = """
    SELECT u.id, u.full_name, u.email, u.created_at, u.role, u.is_verified, u.mfa_enabled,
           p.goal_type, p.daily_practice_goal_minutes
    FROM users u
    LEFT JOIN user_profiles p ON p.user_id = u.id
    WHERE u.id = %s AND u.is_active = 1
    """

_SQL_PROFILE_BASE = """
    SELECT u.id, u.full_name, u.email, u.created_at, u.role, u.is_verified, u.mfa_enabled, p.goal_type
    FROM users u
    LEFT JOIN user_profiles p ON p.user_id = u.id
    WHERE u.id = %s AND u.is_active = 1
    """


def _profile_row_for_user(cur, user_id: int) -> dict | None:
    _ensure_profile_row(cur, user_id)
    try:
        cur.execute(_SQL_PROFILE_WITH_DAILY, (user_id,))
    except pymysql.Error as exc:
        if exc.args and exc.args[0] == 1054:
            cur.execute(_SQL_PROFILE_BASE, (user_id,))
        else:
            raise
    return cur.fetchone()


def _serialize_user_profile(row: dict, total_sessions: int, streak: int) -> dict:
    created = row["created_at"]
    if isinstance(created, datetime):
        created_iso = created.isoformat()
    else:
        created_iso = str(created)

    daily = row.get("daily_practice_goal_minutes")
    if daily is None:
        daily = 15

    return {
        "id": row["id"],
        "name": row["full_name"],
        "email": row["email"],
        "avatarUrl": None,
        "goal": row.get("goal_type"),
        "dailyGoalMinutes": int(daily),
        "practiceStreak": streak,
        "totalSessions": total_sessions,
        "createdAt": created_iso,
        "role": row.get("role") or "users",
        "isVerified": bool(row.get("is_verified")),
        "mfaEnabled": bool(row.get("mfa_enabled", False)),
    }


@bp.route("/profile", methods=["GET"])
def get_profile():
    user_id = get_bearer_user_id()
    if user_id is None:
        return jsonify({"message": "Authentication required"}), 401

    conn = _get_db_connection()
    try:
        with conn.cursor() as cur:
            row = _profile_row_for_user(cur, user_id)
            if not row:
                return jsonify({"message": "User not found"}), 404

            cur.execute(
                "SELECT COUNT(*) AS c FROM practice_sessions WHERE user_id=%s",
                (user_id,),
            )
            total_sessions = int(cur.fetchone()["c"])

            cur.execute(
                """
                SELECT DISTINCT session_date FROM practice_sessions
                WHERE user_id=%s
                ORDER BY session_date DESC
                LIMIT 366
                """,
                (user_id,),
            )
            dates = [r["session_date"] for r in cur.fetchall()]
            streak = _practice_streak(dates)

            return jsonify(_serialize_user_profile(row, total_sessions, streak)), 200
    except Exception:
        current_app.logger.exception("get_profile")
        return jsonify({"message": "Failed to load profile"}), 500
    finally:
        try:
            conn.close()
        except Exception:
            pass


@bp.route("/profile", methods=["PATCH"])
def patch_profile():
    user_id = get_bearer_user_id()
    if user_id is None:
        return jsonify({"message": "Authentication required"}), 401

    data = request.get_json(silent=True) or {}
    name = data.get("name")
    goal = data.get("goal")
    daily_goal = data.get("dailyGoalMinutes")

    if name is not None:
        name = str(name).strip()
        if not name:
            return jsonify({"message": "name cannot be empty"}), 400

    if daily_goal is not None:
        try:
            daily_goal = int(daily_goal)
        except (TypeError, ValueError):
            return jsonify({"message": "dailyGoalMinutes must be a number"}), 400
        if daily_goal < 1 or daily_goal > 24 * 60:
            return jsonify({"message": "dailyGoalMinutes out of range"}), 400

    conn = _get_db_connection()
    try:
        with conn.cursor() as cur:
            row = _profile_row_for_user(cur, user_id)
            if not row:
                return jsonify({"message": "User not found"}), 404

            if name is not None:
                cur.execute(
                    "UPDATE users SET full_name=%s WHERE id=%s",
                    (name, user_id),
                )

            profile_updates = []
            profile_vals = []
            if goal is not None:
                g = str(goal).strip() if goal != "" else None
                profile_updates.append("goal_type=%s")
                profile_vals.append(g)
            if daily_goal is not None:
                profile_updates.append("daily_practice_goal_minutes=%s")
                profile_vals.append(daily_goal)

            if profile_updates:
                profile_vals.append(user_id)
                sql_up = (
                    f"UPDATE user_profiles SET {', '.join(profile_updates)} WHERE user_id=%s"
                )
                try:
                    cur.execute(sql_up, tuple(profile_vals))
                except pymysql.Error as exc:
                    if (
                        exc.args
                        and exc.args[0] == 1054
                        and daily_goal is not None
                        and any("daily_practice_goal_minutes" in u for u in profile_updates)
                    ):
                        profile_updates_retry = []
                        profile_vals_retry = []
                        if goal is not None:
                            gval = str(goal).strip() if goal != "" else None
                            profile_updates_retry.append("goal_type=%s")
                            profile_vals_retry.append(gval)
                        profile_vals_retry.append(user_id)
                        if profile_updates_retry:
                            cur.execute(
                                f"UPDATE user_profiles SET {', '.join(profile_updates_retry)} WHERE user_id=%s",
                                tuple(profile_vals_retry),
                            )
                    else:
                        raise

            row = _profile_row_for_user(cur, user_id)
            cur.execute(
                "SELECT COUNT(*) AS c FROM practice_sessions WHERE user_id=%s",
                (user_id,),
            )
            total_sessions = int(cur.fetchone()["c"])
            cur.execute(
                """
                SELECT DISTINCT session_date FROM practice_sessions
                WHERE user_id=%s
                ORDER BY session_date DESC
                LIMIT 366
                """,
                (user_id,),
            )
            dates = [r["session_date"] for r in cur.fetchall()]
            streak = _practice_streak(dates)

            return jsonify(_serialize_user_profile(row, total_sessions, streak)), 200
    except Exception:
        current_app.logger.exception("patch_profile")
        return jsonify({"message": "Failed to update profile"}), 500
    finally:
        try:
            conn.close()
        except Exception:
            pass
