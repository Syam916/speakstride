-- Replace learner/trainer/admin model with users/admin only.
-- Run after backups.

ALTER TABLE `users`
  MODIFY COLUMN `role` VARCHAR(32) NOT NULL DEFAULT 'users';

UPDATE `users` SET `role` = 'users' WHERE `role` IN ('learner', 'trainer', 'user');
UPDATE `users` SET `role` = 'admin' WHERE `role` = 'admin';

ALTER TABLE `users`
  MODIFY COLUMN `role` ENUM('users', 'admin') NOT NULL DEFAULT 'users';
