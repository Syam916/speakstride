-- Add daily practice goal (minutes) to existing databases that predate this column.
ALTER TABLE `user_profiles`
  ADD COLUMN `daily_practice_goal_minutes` INT UNSIGNED NOT NULL DEFAULT 15
  AFTER `preferred_prompt_category`;
