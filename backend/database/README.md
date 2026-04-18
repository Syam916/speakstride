# Database scripts

## schema.sql

Creates all MySQL tables for the AI Communication Improvement Platform (see Technical Design Document).

**Order of creation** (respects foreign keys):

1. `users`
2. `user_profiles`
3. `prompts`
4. `practice_sessions`
5. `transcripts`
6. `transcript_sentences`
7. `sentence_analysis`
8. `session_scores`
9. `session_metrics`
10. `filler_word_instances`
11. `user_recommendations`
12. `performance_daily_summary`
13. `weekly_reports`
14. `auth_sessions`

Also inserts sample prompts for MVP.

## Quick run (from project root)

```bash
mysql -u speakstride -p speakstride < backend/database/schema.sql
```

Windows PowerShell:

```powershell
Get-Content backend\database\schema.sql | mysql -u speakstride -p speakstride
```
