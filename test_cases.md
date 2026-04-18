# Test cases — Authentication, profile, roles, reset & verify

Use this for **cross-verification**: what you do in the **UI**, what you confirm via **API/Flask**, and what you **query in MySQL** should all match the **expected results**.

**Prerequisites**

- Migrations applied: `001_user_profile_daily_goal.sql`, `002_password_and_email_verification_tokens.sql`, `003_users_role_user_admin.sql` (or equivalent schema).
- Backend `.env`: valid `MYSQL_*`, `JWT_SECRET_KEY`, `FRONTEND_BASE_URL`; optional `MAIL_*` for real emails (else check Flask logs for links).
- Frontend `.env`: `VITE_API_BASE_URL` = your Flask base (e.g. `http://localhost:5000`).
- Browser devtools **Network** tab useful for API status codes and JSON bodies.

---

## Legend

| Column | Meaning |
|--------|--------|
| **UI** | Steps in SpeakCoach (browser) |
| **Backend** | HTTP/API or server log checks |
| **DB** | MySQL queries (`USE your_database;` first) |
| **Expected** | Pass criteria |

---

## 1. Registration

### TC-REG-01 — Register with valid data

| Layer | What to do / check |
|-------|---------------------|
| **UI** | Open `/auth` → **Create account** → enter full name, email (unique), password ≥ 8 chars → submit. |
| **Backend** | `POST /api/auth/register` returns **201**. Response JSON includes `access_token`, `refresh_token`, `user` with `role: "users"`, `is_verified: false`. |
| **DB** | `SELECT id, email, role, is_verified FROM users WHERE email = '<email>';` → one row, `role = 'users'`, `is_verified = 0`. `SELECT * FROM user_profiles WHERE user_id = <id>;` → one row. If `email_verification_tokens` exists: `SELECT * FROM email_verification_tokens WHERE user_id = <id> AND used_at IS NULL;` → row with future `expires_at`. `SELECT * FROM auth_sessions WHERE user_id = <id> AND revoked_at IS NULL ORDER BY id DESC LIMIT 1;` → row (refresh session created). |
| **Expected** | Redirect to dashboard (or home after login). Tokens stored: `localStorage` keys `speakstride_token`, `speakstride_refresh_token`. |

### TC-REG-02 — Register duplicate email

| Layer | What to do / check |
|-------|---------------------|
| **UI** | Register again with same email. |
| **Backend** | Second `POST /api/auth/register` returns **409**, body `message` indicates account exists. |
| **DB** | Still only **one** `users` row for that email. |
| **Expected** | Error shown on form; no second user row. |

### TC-REG-03 — Register validation errors

| Layer | What to do / check |
|-------|---------------------|
| **UI** | Try short password (&lt; 8), invalid email, empty fields. |
| **Backend** | **400** with `message` for invalid input. |
| **DB** | No new row for failed attempts. |
| **Expected** | UI shows error; no login state. |

---

## 2. Login

### TC-LOG-01 — Login success

| Layer | What to do / check |
|-------|---------------------|
| **UI** | `/auth` → **Sign in** → correct email/password → submit. |
| **Backend** | `POST /api/auth/login` returns **200** with `access_token`, `refresh_token`, `user.role` = `users` (or `admin` if promoted). |
| **DB** | New `auth_sessions` row (or additional row) for `user_id` with `revoked_at IS NULL` (latest login). |
| **Expected** | Redirect to app; both tokens in `localStorage`. |

### TC-LOG-02 — Login wrong password

| Layer | What to do / check |
|-------|---------------------|
| **UI** | Wrong password. |
| **Backend** | **401**, generic invalid credentials message. |
| **DB** | No requirement for session row (implementation may still insert on success only). |
| **Expected** | Error message; stay on auth. |

---

## 3. Logout

### TC-OUT-01 — Logout revokes refresh sessions

| Layer | What to do / check |
|-------|---------------------|
| **UI** | While logged in, use **Logout** (layout/menu). |
| **Backend** | `POST /api/auth/logout` with header `Authorization: Bearer <access_token>` returns **200**. |
| **DB** | `SELECT id, revoked_at FROM auth_sessions WHERE user_id = <id> ORDER BY id DESC;` → recent rows should have `revoked_at` **NOT NULL** after logout (all sessions revoked for that user when using Bearer-only logout). |
| **Expected** | `localStorage` cleared: `speakstride_token`, `speakstride_refresh_token`, `speakcoach_auth`. Redirect to public/landing or auth. |

---

## 4. Access token & profile

### TC-PRF-01 — Get profile (authenticated)

| Layer | What to do / check |
|-------|---------------------|
| **UI** | Log in → open **`/profile`**. |
| **Backend** | `GET /api/users/profile` with `Authorization: Bearer <access_token>` returns **200**. JSON: `name`, `email`, `role` (`users` or `admin`), `isVerified`, `dailyGoalMinutes`, `practiceStreak`, `totalSessions`, `createdAt`. |
| **DB** | Values match `users.full_name`, `users.email`, `users.role`, `users.is_verified` and `user_profiles` (e.g. `goal_type`, `daily_practice_goal_minutes`). |
| **Expected** | Profile page loads without infinite spinner; fields populated. |

### TC-PRF-02 — Update profile

| Layer | What to do / check |
|-------|---------------------|
| **UI** | Change display name, goal, daily minutes → **Save**. |
| **Backend** | `PATCH /api/users/profile` returns **200** with updated JSON. |
| **DB** | `users.full_name` updated; `user_profiles.goal_type` / `daily_practice_goal_minutes` updated. |
| **Expected** | Success toast; reload page shows saved values. |

### TC-PRF-03 — Profile without token

| Layer | What to do / check |
|-------|---------------------|
| **UI** | Clear `localStorage` tokens → navigate to `/profile` (should redirect to `/auth`). |
| **Backend** | `GET /api/users/profile` without `Authorization` → **401**. |
| **DB** | N/A |
| **Expected** | Cannot access protected UI without auth. |

---

## 5. JWT & current user

### TC-JWT-01 — GET /api/auth/me

| Layer | What to do / check |
|-------|---------------------|
| **UI** | (Optional) Use Postman/curl; or infer from app after login. |
| **Backend** | `GET /api/auth/me` with Bearer → **200**, body: `id`, `full_name`, `email`, `role`, `is_verified`. |
| **DB** | Same as `users` row for `id`. |
| **Expected** | `role` matches DB; `is_verified` matches `users.is_verified`. |

### TC-JWT-02 — Admin-only route

| Layer | What to do / check |
|-------|---------------------|
| **UI** | N/A (API test). |
| **Backend** | As **users** role: `GET /api/admin/ping` → **403** `Forbidden`. As **admin**: `UPDATE users SET role='admin' WHERE email='...';` then new login → same request → **200** `{"ok":true,"scope":"admin"}`. No token → **401**. |
| **DB** | `users.role = 'admin'` for admin test account. |
| **Expected** | Only admin reaches 200. |

---

## 6. Refresh token

### TC-RFS-01 — Refresh returns new pair

| Layer | What to do / check |
|-------|---------------------|
| **UI** | After login, note `speakstride_refresh_token` in Application → Local Storage. |
| **Backend** | `POST /api/auth/refresh` body `{"refresh_token":"<stored>"}` → **200** with new `access_token` and new `refresh_token`. |
| **DB** | Old session: `revoked_at` set; new `auth_sessions` row with new hash, `revoked_at IS NULL`. |
| **Expected** | Old refresh token must **not** work twice; second refresh with old token → **401**. |

### TC-RFS-02 — API client auto-refresh (optional)

| Layer | What to do / check |
|-------|---------------------|
| **UI** | Stay logged in past access token expiry (or temporarily shorten `JWT_ACCESS_TOKEN_EXPIRES` in `.env` and restart backend). Trigger any `customFetch` call (e.g. open History/Profile). |
| **Backend** | In Network tab: first request may **401**, then **`POST /api/auth/refresh`**, then same API **200**. |
| **DB** | Session rotation consistent with TC-RFS-01. |
| **Expected** | User not kicked to login if refresh token still valid. |

---

## 7. Forgot / reset password

### TC-PWD-01 — Forgot password (happy path)

| Layer | What to do / check |
|-------|---------------------|
| **UI** | `/auth` → **Forgot password?** → enter registered email → submit. |
| **Backend** | `POST /api/auth/forgot-password` → **200** with generic message (always, for privacy). |
| **DB** | `SELECT * FROM password_reset_tokens WHERE user_id = <id> ORDER BY id DESC LIMIT 1;` → row, `used_at IS NULL`, `expires_at` in future. |
| **Expected** | Success message on UI. If no SMTP: copy reset link from **Flask log** (contains `token=`). |

### TC-PWD-02 — Reset password with token

| Layer | What to do / check |
|-------|---------------------|
| **UI** | Open `/auth/reset-password?token=<token_from_email_or_log>` → set new password (≥ 8) → submit. |
| **Backend** | `POST /api/auth/reset-password` → **200**. |
| **DB** | `password_reset_tokens.used_at` set for that token row. `users.password_hash` changed. **All** `auth_sessions` for that user have `revoked_at` set (forced re-login). |
| **Expected** | Message then redirect to `/auth`; login works with **new** password only. |

### TC-PWD-03 — Invalid / expired reset token

| Layer | What to do / check |
|-------|---------------------|
| **UI** | Use wrong token or repeat same link after success. |
| **Backend** | **400** with error message. |
| **DB** | No duplicate password change from invalid attempt. |
| **Expected** | Error on UI. |

---

## 8. Email verification

### TC-EMV-01 — Verify email link

| Layer | What to do / check |
|-------|---------------------|
| **UI** | After register, open link from log/email: `/auth/verify-email?token=...` (page auto-submits). |
| **Backend** | `POST /api/auth/verify-email` → **200**. |
| **DB** | `users.is_verified = 1` for that user. `email_verification_tokens.used_at` set for token. |
| **Expected** | Success message; **Profile** banner “unverified” disappears after refresh (and `isVerified` true in API). |

### TC-EMV-02 — Resend verification

| Layer | What to do / check |
|-------|---------------------|
| **UI** | On **Profile**, if unverified banner shows → **Resend verification email**. |
| **Backend** | `POST /api/auth/resend-verification` with `{email}` → **200**. |
| **DB** | New or replaced row in `email_verification_tokens` (old unused invalidated per implementation). |
| **Expected** | Toast success; new link in log if no SMTP. |

---

## 9. Cross-verification matrix (quick checklist)

After a full **register → verify (optional) → login → profile edit → logout** flow, confirm in one pass:

| Check | UI | Backend | DB |
|-------|----|---------|-----|
| User exists | Can log in | `/api/auth/me` 200 | `users` row |
| Role | N/A | `user.role` / JWT payload | `users.role` = `users` or `admin` |
| Profile row | Profile loads | GET profile 200 | `user_profiles.user_id` FK |
| Refresh | Stays logged in across expiry (optional) | POST refresh 200 | `auth_sessions` rotation |
| Logout | Kicked out, tokens gone | logout 200 | `auth_sessions.revoked_at` set |
| Verified flag | Banner hidden when verified | `isVerified` / `is_verified` | `users.is_verified` |

---

## 10. Sample SQL snippets (adjust database name)

```sql
USE speakstride;

-- Latest user + profile
SELECT u.id, u.email, u.role, u.is_verified, u.full_name,
       p.goal_type, p.daily_practice_goal_minutes
FROM users u
LEFT JOIN user_profiles p ON p.user_id = u.id
ORDER BY u.id DESC LIMIT 5;

-- Active refresh sessions
SELECT s.id, s.user_id, s.expires_at, s.revoked_at, s.created_at
FROM auth_sessions s
ORDER BY s.id DESC LIMIT 10;

-- Pending password reset
SELECT * FROM password_reset_tokens WHERE used_at IS NULL ORDER BY id DESC LIMIT 5;

-- Pending email verification
SELECT * FROM email_verification_tokens WHERE used_at IS NULL ORDER BY id DESC LIMIT 5;
```

---

## 11. Expected results summary

| Test ID | Expected result |
|---------|-----------------|
| TC-REG-01 | 201, user + profile + session + optional verify token; `role = users` |
| TC-REG-02 | 409, single user row |
| TC-REG-03 | 400, no row |
| TC-LOG-01 | 200, tokens issued |
| TC-LOG-02 | 401 |
| TC-OUT-01 | 200, tokens cleared, sessions revoked |
| TC-PRF-01 | 200, JSON matches DB |
| TC-PRF-02 | 200, DB updated |
| TC-PRF-03 | 401 without auth |
| TC-JWT-01 | 200 matches `users` |
| TC-JWT-02 | 403 users / 200 admin / 401 no token |
| TC-RFS-01 | New tokens; old refresh invalid |
| TC-RFS-02 | Silent refresh then success |
| TC-PWD-01 | 200 + row in `password_reset_tokens` |
| TC-PWD-02 | Password changed, token used, sessions revoked |
| TC-PWD-03 | 400 |
| TC-EMV-01 | `is_verified = 1`, token used |
| TC-EMV-02 | 200 + new verify token row |

---

*Document version: matches implementation with roles **`users`** and **`admin`** only.*
