-- =============================================================================
-- AI Communication Improvement Platform - MySQL Schema
-- Based on Technical Design Document (TDD)
-- Run this file after creating the database: mysql -u user -p dbname < schema.sql
-- =============================================================================

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- -----------------------------------------------------------------------------
-- 8.1 users
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `users` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `full_name` VARCHAR(255) NOT NULL,
  `email` VARCHAR(255) NOT NULL,
  `password_hash` VARCHAR(255) NOT NULL,
  `role` ENUM('users', 'admin') NOT NULL DEFAULT 'users',
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `is_verified` TINYINT(1) NOT NULL DEFAULT 0,
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_users_email` (`email`),
  KEY `ix_users_role` (`role`),
  KEY `ix_users_is_active` (`is_active`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 8.2 user_profiles
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `user_profiles` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NOT NULL,
  `phone` VARCHAR(50) DEFAULT NULL,
  `organization_name` VARCHAR(255) DEFAULT NULL,
  `goal_type` VARCHAR(100) DEFAULT NULL,
  `preferred_prompt_category` VARCHAR(100) DEFAULT NULL,
  `daily_practice_goal_minutes` INT UNSIGNED NOT NULL DEFAULT 15,
  `timezone` VARCHAR(50) DEFAULT 'UTC',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_user_profiles_user_id` (`user_id`),
  CONSTRAINT `fk_user_profiles_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 8.10 prompts (create before practice_sessions - referenced by prompt_id)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `prompts` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `title` VARCHAR(255) NOT NULL,
  `prompt_text` TEXT NOT NULL,
  `category` VARCHAR(100) DEFAULT NULL,
  `difficulty_level` ENUM('beginner', 'intermediate', 'advanced') DEFAULT 'intermediate',
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  KEY `ix_prompts_category` (`category`),
  KEY `ix_prompts_is_active` (`is_active`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 8.3 practice_sessions
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `practice_sessions` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NOT NULL,
  `session_date` DATE NOT NULL,
  `prompt_id` INT UNSIGNED DEFAULT NULL,
  `mode` ENUM('prompt', 'free') NOT NULL DEFAULT 'free',
  `video_file_path` VARCHAR(512) DEFAULT NULL,
  `audio_file_path` VARCHAR(512) DEFAULT NULL,
  `duration_seconds` INT UNSIGNED DEFAULT NULL,
  `transcript_status` ENUM('pending', 'processing', 'success', 'failed') NOT NULL DEFAULT 'pending',
  `analysis_status` ENUM('pending', 'processing', 'success', 'failed') NOT NULL DEFAULT 'pending',
  `overall_status` ENUM('draft', 'pending', 'processing', 'complete', 'failed') NOT NULL DEFAULT 'pending',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `updated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  KEY `ix_practice_sessions_user_id` (`user_id`),
  KEY `ix_practice_sessions_session_date` (`session_date`),
  KEY `ix_practice_sessions_overall_status` (`overall_status`),
  KEY `fk_practice_sessions_prompt_id` (`prompt_id`),
  CONSTRAINT `fk_practice_sessions_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_practice_sessions_prompt_id` FOREIGN KEY (`prompt_id`) REFERENCES `prompts` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 8.4 transcripts
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `transcripts` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `session_id` INT UNSIGNED NOT NULL,
  `full_text` LONGTEXT NOT NULL,
  `word_count` INT UNSIGNED DEFAULT NULL,
  `sentence_count` INT UNSIGNED DEFAULT NULL,
  `provider_name` VARCHAR(100) DEFAULT NULL,
  `provider_confidence` DECIMAL(5,4) DEFAULT NULL,
  `generated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_transcripts_session_id` (`session_id`),
  CONSTRAINT `fk_transcripts_session_id` FOREIGN KEY (`session_id`) REFERENCES `practice_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 8.5 transcript_sentences
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `transcript_sentences` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `transcript_id` INT UNSIGNED NOT NULL,
  `sequence_no` INT UNSIGNED NOT NULL,
  `sentence_text` TEXT NOT NULL,
  `start_time_seconds` DECIMAL(10,2) DEFAULT NULL,
  `end_time_seconds` DECIMAL(10,2) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_transcript_sentences_transcript_id` (`transcript_id`),
  CONSTRAINT `fk_transcript_sentences_transcript_id` FOREIGN KEY (`transcript_id`) REFERENCES `transcripts` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 8.6 sentence_analysis
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `sentence_analysis` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `session_id` INT UNSIGNED NOT NULL,
  `sentence_sequence_no` INT UNSIGNED NOT NULL,
  `original_sentence` TEXT NOT NULL,
  `issue_found` VARCHAR(500) DEFAULT NULL,
  `issue_category` VARCHAR(100) DEFAULT NULL,
  `reason_text` TEXT DEFAULT NULL,
  `corrected_sentence` TEXT DEFAULT NULL,
  `natural_sentence` TEXT DEFAULT NULL,
  `teacher_note` TEXT DEFAULT NULL,
  `severity` ENUM('low', 'medium', 'high') DEFAULT 'medium',
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  KEY `ix_sentence_analysis_session_id` (`session_id`),
  CONSTRAINT `fk_sentence_analysis_session_id` FOREIGN KEY (`session_id`) REFERENCES `practice_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 8.7 session_scores
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `session_scores` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `session_id` INT UNSIGNED NOT NULL,
  `grammar_score` DECIMAL(5,2) DEFAULT NULL,
  `fluency_score` DECIMAL(5,2) DEFAULT NULL,
  `vocabulary_score` DECIMAL(5,2) DEFAULT NULL,
  `clarity_score` DECIMAL(5,2) DEFAULT NULL,
  `confidence_score` DECIMAL(5,2) DEFAULT NULL,
  `naturalness_score` DECIMAL(5,2) DEFAULT NULL,
  `overall_score` DECIMAL(5,2) DEFAULT NULL,
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_session_scores_session_id` (`session_id`),
  CONSTRAINT `fk_session_scores_session_id` FOREIGN KEY (`session_id`) REFERENCES `practice_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 8.8 session_metrics
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `session_metrics` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `session_id` INT UNSIGNED NOT NULL,
  `grammar_issue_count` INT UNSIGNED DEFAULT 0,
  `tense_issue_count` INT UNSIGNED DEFAULT 0,
  `filler_word_count` INT UNSIGNED DEFAULT 0,
  `repeated_word_count` INT UNSIGNED DEFAULT 0,
  `incomplete_sentence_count` INT UNSIGNED DEFAULT 0,
  `unique_word_ratio` DECIMAL(5,4) DEFAULT NULL,
  `average_sentence_length` DECIMAL(6,2) DEFAULT NULL,
  `speaking_duration_seconds` INT UNSIGNED DEFAULT NULL,
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_session_metrics_session_id` (`session_id`),
  CONSTRAINT `fk_session_metrics_session_id` FOREIGN KEY (`session_id`) REFERENCES `practice_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 8.9 filler_word_instances
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `filler_word_instances` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `session_id` INT UNSIGNED NOT NULL,
  `word` VARCHAR(50) NOT NULL,
  `occurrence_count` INT UNSIGNED NOT NULL DEFAULT 1,
  `positions_json` JSON DEFAULT NULL,
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  KEY `ix_filler_word_instances_session_id` (`session_id`),
  KEY `ix_filler_word_instances_word` (`word`),
  CONSTRAINT `fk_filler_word_instances_session_id` FOREIGN KEY (`session_id`) REFERENCES `practice_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 8.11 user_recommendations
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `user_recommendations` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NOT NULL,
  `session_id` INT UNSIGNED DEFAULT NULL,
  `recommendation_type` VARCHAR(100) NOT NULL,
  `recommendation_text` TEXT NOT NULL,
  `priority` TINYINT UNSIGNED DEFAULT 0,
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  KEY `ix_user_recommendations_user_id` (`user_id`),
  KEY `ix_user_recommendations_session_id` (`session_id`),
  CONSTRAINT `fk_user_recommendations_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_user_recommendations_session_id` FOREIGN KEY (`session_id`) REFERENCES `practice_sessions` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 8.12 performance_daily_summary
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `performance_daily_summary` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NOT NULL,
  `summary_date` DATE NOT NULL,
  `sessions_count` INT UNSIGNED NOT NULL DEFAULT 0,
  `avg_grammar_score` DECIMAL(5,2) DEFAULT NULL,
  `avg_fluency_score` DECIMAL(5,2) DEFAULT NULL,
  `avg_vocabulary_score` DECIMAL(5,2) DEFAULT NULL,
  `avg_clarity_score` DECIMAL(5,2) DEFAULT NULL,
  `avg_confidence_score` DECIMAL(5,2) DEFAULT NULL,
  `avg_overall_score` DECIMAL(5,2) DEFAULT NULL,
  `total_filler_words` INT UNSIGNED DEFAULT 0,
  `total_grammar_issues` INT UNSIGNED DEFAULT 0,
  `speaking_time_seconds` INT UNSIGNED DEFAULT 0,
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_performance_daily_summary_user_date` (`user_id`, `summary_date`),
  KEY `ix_performance_daily_summary_summary_date` (`summary_date`),
  CONSTRAINT `fk_performance_daily_summary_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 8.13 weekly_reports
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `weekly_reports` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NOT NULL,
  `week_start_date` DATE NOT NULL,
  `week_end_date` DATE NOT NULL,
  `summary_text` TEXT DEFAULT NULL,
  `strengths_json` JSON DEFAULT NULL,
  `weaknesses_json` JSON DEFAULT NULL,
  `improvement_json` JSON DEFAULT NULL,
  `generated_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  KEY `ix_weekly_reports_user_id` (`user_id`),
  KEY `ix_weekly_reports_week_start` (`week_start_date`),
  CONSTRAINT `fk_weekly_reports_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 8.14 auth_sessions
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `auth_sessions` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NOT NULL,
  `refresh_token_hash` VARCHAR(255) NOT NULL,
  `device_info` VARCHAR(255) DEFAULT NULL,
  `ip_address` VARCHAR(45) DEFAULT NULL,
  `expires_at` DATETIME(6) NOT NULL,
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `revoked_at` DATETIME(6) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_auth_sessions_user_id` (`user_id`),
  KEY `ix_auth_sessions_expires_at` (`expires_at`),
  CONSTRAINT `fk_auth_sessions_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Password reset (one-time token, hashed at rest)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `password_reset_tokens` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NOT NULL,
  `token_hash` CHAR(64) NOT NULL,
  `expires_at` DATETIME(6) NOT NULL,
  `used_at` DATETIME(6) DEFAULT NULL,
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_password_reset_token_hash` (`token_hash`),
  KEY `ix_password_reset_user_id` (`user_id`),
  CONSTRAINT `fk_password_reset_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Email verification (one-time token, hashed at rest)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `email_verification_tokens` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `user_id` INT UNSIGNED NOT NULL,
  `token_hash` CHAR(64) NOT NULL,
  `expires_at` DATETIME(6) NOT NULL,
  `used_at` DATETIME(6) DEFAULT NULL,
  `created_at` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_email_verify_token_hash` (`token_hash`),
  KEY `ix_email_verify_user_id` (`user_id`),
  CONSTRAINT `fk_email_verify_user_id` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

SET FOREIGN_KEY_CHECKS = 1;

-- =============================================================================
-- Optional: Seed a few sample prompts (MVP)
-- =============================================================================
INSERT INTO `prompts` (`title`, `prompt_text`, `category`, `difficulty_level`) VALUES
('Tell us about your day', 'Describe what you did today in 1–2 minutes. Focus on clear sentences and past tense.', 'daily_vlog', 'beginner'),
('Introduce yourself', 'Introduce yourself in 1–2 minutes: name, background, and one thing you are passionate about.', 'self_introduction', 'beginner'),
('Describe a challenge', 'Describe a challenge you faced recently and how you dealt with it.', 'challenge', 'intermediate'),
('Explain your project', 'Explain a project you worked on in 2 minutes. Use clear, professional language.', 'project_explanation', 'intermediate'),
('Answer an interview question', 'Why do you want this role? Answer as you would in an interview.', 'interview', 'advanced');
