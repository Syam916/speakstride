-- =============================================================================
-- Migration 001: Add account-lockout and MFA columns to users table
-- Run: mysql -u <user> -p speakstride < 001_add_lockout_mfa.sql
-- =============================================================================

-- Account lockout columns
ALTER TABLE `users`
  ADD COLUMN IF NOT EXISTS `failed_login_attempts` INT UNSIGNED NOT NULL DEFAULT 0
    COMMENT 'Cumulative failed login count since last reset'
    AFTER `is_verified`,
  ADD COLUMN IF NOT EXISTS `locked_until` DATETIME DEFAULT NULL
    COMMENT 'Account locked until this UTC timestamp (NULL = not locked)'
    AFTER `failed_login_attempts`;

-- MFA columns
ALTER TABLE `users`
  ADD COLUMN IF NOT EXISTS `mfa_enabled` TINYINT(1) NOT NULL DEFAULT 0
    COMMENT '1 = TOTP MFA is active for this user'
    AFTER `locked_until`,
  ADD COLUMN IF NOT EXISTS `mfa_secret` VARCHAR(64) DEFAULT NULL
    COMMENT 'Base32 TOTP secret (set during setup, NULL when MFA disabled)'
    AFTER `mfa_enabled`;

-- Index for quick lockout lookups
ALTER TABLE `users`
  ADD KEY IF NOT EXISTS `ix_users_locked_until` (`locked_until`);
