-- Add explicit account status for administrator activate/deactivate operations.
-- Run once against the Oracle database after backing up USERS.
ALTER TABLE users ADD (is_active NUMBER(1) DEFAULT 1 NOT NULL);

ALTER TABLE users
  ADD CONSTRAINT chk_users_active CHECK (is_active IN (0, 1));
