# SpeakStride Backend (Flask + MySQL)

Flask backend for the **AI Communication Improvement Platform**. This document covers database setup (MySQL), table creation, and how to run the app.

---

## 1. Prerequisites

- **Python 3.10+**
- **MySQL 8.0+** (or 5.7+ with JSON support)
- [MySQL Download](https://dev.mysql.com/downloads/mysql/)
- [MySQL Installer for Windows](https://dev.mysql.com/downloads/installer/)

---

## 2. MySQL Database Setup

### 2.1 Create database and user

Run these in **MySQL client** (e.g. MySQL Workbench, `mysql` CLI, or phpMyAdmin):

```sql
-- Create database
CREATE DATABASE IF NOT EXISTS speakstride
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

-- Create user and grant privileges (replace 'your_password' with a strong password)
CREATE USER IF NOT EXISTS 'speakstride'@'localhost' IDENTIFIED BY 'your_password';
GRANT ALL PRIVILEGES ON speakstride.* TO 'speakstride'@'localhost';
FLUSH PRIVILEGES;

-- Optional: remote access (e.g. from another machine)
-- CREATE USER IF NOT EXISTS 'speakstride'@'%' IDENTIFIED BY 'your_password';
-- GRANT ALL PRIVILEGES ON speakstride.* TO 'speakstride'@'%';
-- FLUSH PRIVILEGES;
```

### 2.2 Run table creation script

From the **project root** (`SpeakStride`):

```bash
# Windows (PowerShell)
Get-Content backend\database\schema.sql | mysql -u speakstride -p speakstride

# Windows (CMD)
mysql -u speakstride -p speakstride < backend\database\schema.sql

# Linux / macOS
mysql -u speakstride -p speakstride < backend/database/schema.sql
```

Or from **inside MySQL**:

```sql
USE speakstride;
SOURCE C:/Users/puttu/Downloads/SpeakStride/SpeakStride/backend/database/schema.sql;
```

(Adjust the path for your OS; use forward slashes in MySQL `SOURCE`.)

### 2.3 Verify tables

```sql
USE speakstride;
SHOW TABLES;
```

You should see: `users`, `user_profiles`, `prompts`, `practice_sessions`, `transcripts`, `transcript_sentences`, `sentence_analysis`, `session_scores`, `session_metrics`, `filler_word_instances`, `user_recommendations`, `performance_daily_summary`, `weekly_reports`, `auth_sessions`.

---

## 3. Table Reference (from Technical Design Document)

| Table | Purpose |
|-------|--------|
| **users** | User accounts (email, password hash, role) |
| **user_profiles** | Profile (phone, goal, timezone, etc.) |
| **prompts** | Speaking prompts for practice |
| **practice_sessions** | Daily practice session (video, status, prompt) |
| **transcripts** | Full transcript per session |
| **transcript_sentences** | Sentence-level transcript with optional timestamps |
| **sentence_analysis** | AI analysis: issue, correction, natural version, teacher note |
| **session_scores** | Grammar, fluency, vocabulary, clarity, confidence, overall |
| **session_metrics** | Counts: grammar issues, fillers, repeated words, etc. |
| **filler_word_instances** | Filler words and positions per session |
| **user_recommendations** | Recommendations linked to user/session |
| **performance_daily_summary** | Daily aggregates per user |
| **weekly_reports** | Weekly report (summary, strengths, weaknesses) |
| **auth_sessions** | Refresh tokens and session metadata |

---

## 4. Backend (Flask) Setup

### 4.1 Virtual environment and dependencies

From **project root** (`SpeakStride`):

```bash
cd backend
python -m venv venv
# Windows
venv\Scripts\activate
# Linux/macOS
# source venv/bin/activate
pip install -r requirements.txt
```

### 4.2 Environment variables

```bash
copy .env.example .env
# Edit .env and set at least:
# MYSQL_PASSWORD=your_password
# SECRET_KEY=your-secret-key
# JWT_SECRET_KEY=your-jwt-secret
```

### 4.3 Run Flask app

From **project root**:

```bash
# Option A: module run
python -m backend.run
```

From **backend** directory:

```bash
# Option B: set app and run with Flask CLI
set FLASK_APP=app.app:create_app
set FLASK_ENV=development
flask run --host=0.0.0.0 --port=5000
```

- **Health check:** [http://localhost:5000/api/health](http://localhost:5000/api/health)

---

## 5. Useful Links

| Resource | Link |
|----------|------|
| MySQL 8.0 Reference Manual | https://dev.mysql.com/doc/refman/8.0/en/ |
| MySQL Download | https://dev.mysql.com/downloads/mysql/ |
| PyMySQL (Python MySQL client) | https://pymysql.readthedocs.io/ |
| Flask Documentation | https://flask.palletsprojects.com/ |
| Flask-CORS | https://flask-cors.readthedocs.io/ |

---

## 6. Project Documentation (product context)

- `Documentation/AI Communication Improvement Platform.pdf` – Product idea
- `Documentation/AI_Communication_Workflow_Document.pdf` – Workflows
- `Documentation/Functional Requirements Document.pdf` – FRD
- `Documentation/Product Requirements Document.pdf` – PRD
- `Documentation/Technical Design Document.pdf` – TDD (architecture, DB design, APIs)

---

## 7. Next Steps

- Implement auth APIs (register, login, refresh, logout) using `users` and `auth_sessions`.
- Add session and media APIs (create session, upload video) using `practice_sessions`.
- Integrate transcript and AI analysis pipelines, then scoring and dashboard APIs.

Schema and table definitions align with the Technical Design Document; add indexes or columns as needed for your implementation.
