-- =============================================================================
-- Migration 002: Create security_audit_log table
-- Run: mysql -u <user> -p speakstride < 002_create_security_audit_log.sql
-- =============================================================================

CREATE TABLE IF NOT EXISTS `security_audit_log` (
  `id`           BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `event_type`   VARCHAR(50)    NOT NULL
                   COMMENT 'e.g. login_success, login_failure, login_locked, token_refresh, password_reset_requested, password_reset_success, email_verified, mfa_enabled, register_success',
  `user_id`      INT UNSIGNED   DEFAULT NULL
                   COMMENT 'NULL for pre-auth events (e.g. failed login with unknown email)',
  `ip_address`   VARCHAR(45)    DEFAULT NULL,
  `device_info`  VARCHAR(255)   DEFAULT NULL,
  `details_json` JSON           DEFAULT NULL
                   COMMENT 'Arbitrary extra context (reason, locked status, etc.)',
  `created_at`   DATETIME(6)   NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  KEY `ix_sal_event_type`  (`event_type`),
  KEY `ix_sal_user_id`     (`user_id`),
  KEY `ix_sal_ip_address`  (`ip_address`),
  KEY `ix_sal_created_at`  (`created_at`),
  CONSTRAINT `fk_sal_user_id`
    FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
  COMMENT='Immutable security event log — never update or delete rows';
