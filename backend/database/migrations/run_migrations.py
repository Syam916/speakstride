import pymysql

conn = pymysql.connect(
    host='localhost', port=3306,
    user='root', password='root',
    database='speakstride', autocommit=True
)
cur = conn.cursor()

def safe_add(col, ddl):
    cur.execute(
        'SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS '
        'WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND COLUMN_NAME=%s',
        ('speakstride', 'users', col)
    )
    if cur.fetchone()[0] == 0:
        cur.execute(ddl)
        print(f'Added: {col}')
    else:
        print(f'Already exists: {col}')

safe_add('failed_login_attempts',
    'ALTER TABLE users ADD COLUMN failed_login_attempts INT UNSIGNED NOT NULL DEFAULT 0 AFTER is_verified')
safe_add('locked_until',
    'ALTER TABLE users ADD COLUMN locked_until DATETIME DEFAULT NULL AFTER failed_login_attempts')
safe_add('mfa_enabled',
    'ALTER TABLE users ADD COLUMN mfa_enabled TINYINT(1) NOT NULL DEFAULT 0 AFTER locked_until')
safe_add('mfa_secret',
    'ALTER TABLE users ADD COLUMN mfa_secret VARCHAR(64) DEFAULT NULL AFTER mfa_enabled')

cur.execute("""
CREATE TABLE IF NOT EXISTS mfa_email_challenges (
  user_id INT UNSIGNED NOT NULL,
  challenge_type VARCHAR(32) NOT NULL,
  code_hash CHAR(64) NOT NULL,
  expires_at DATETIME(6) NOT NULL,
  PRIMARY KEY (user_id, challenge_type),
  CONSTRAINT fk_mfa_email_challenges_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""")
print('Ensured table: mfa_email_challenges')

cur.execute('SHOW COLUMNS FROM users')
cols = [r[0] for r in cur.fetchall()]
print('Users columns:', cols)

cur.execute('SHOW TABLES LIKE "security_audit_log"')
print('security_audit_log exists:', bool(cur.fetchone()))

conn.close()
print('Migration complete!')
