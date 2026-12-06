-- ==============================================================================
-- 002_admin_fixes.sql
-- Schema updates for Admin User Suspension, Broadcast Notification Reads,
-- and Admin-Curated Movie Metadata Preservation
-- ==============================================================================

-- 1. User account status for Admin lock/unlock enforcement
ALTER TABLE users
    ADD COLUMN status VARCHAR(20) NOT NULL DEFAULT 'active' AFTER role,
    ADD INDEX idx_users_status (status),
    ADD CONSTRAINT chk_users_status CHECK (status IN ('active', 'suspended'));

-- 2. Per-user read tracking for broadcast notifications (user_id IS NULL)
CREATE TABLE IF NOT EXISTS notification_reads (
    notification_id CHAR(36) NOT NULL,
    user_id CHAR(36) NOT NULL,
    read_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (notification_id, user_id),
    INDEX idx_notification_reads_user_id (user_id),
    CONSTRAINT fk_notification_reads_notif FOREIGN KEY (notification_id) REFERENCES notifications(id) ON DELETE CASCADE,
    CONSTRAINT fk_notification_reads_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Admin-edited metadata protection & catalog visibility indexes on movies
ALTER TABLE movies
    ADD COLUMN admin_edited TINYINT(1) NOT NULL DEFAULT 0 AFTER is_hidden,
    ADD INDEX idx_movies_is_hidden (is_hidden),
    ADD INDEX idx_movies_featured_pinned (is_featured, pinned_rank);
