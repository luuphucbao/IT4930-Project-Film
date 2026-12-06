// ==============================================================================
// lib/repositories/notificationRepository.ts
// User Notifications Database Repository Layer
// ==============================================================================

import crypto from "node:crypto";
import { query } from "@/lib/db/client";
import type { NotificationRow } from "@/lib/db/types";
import { userRepository } from "@/lib/repositories/userRepository";
import type { AppNotification } from "@/types/movie";

interface NotificationJoinedRow extends NotificationRow {
  effective_read?: number | boolean;
}

function normalizeNotificationLink(rawLink: string | null): string | undefined {
  if (!rawLink) return undefined;
  const trimmed = rawLink.trim();
  if (!trimmed) return undefined;
  if (trimmed.startsWith("/") || trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
    return trimmed;
  }
  const cleanSlug = trimmed.replace(/^phim\//i, "").replace(/^\/+|\/+$/g, "");
  return cleanSlug ? `/phim/${cleanSlug}` : undefined;
}

export const notificationRepository = {
  /**
   * Fetch personal + broadcast notifications with per-user read status.
   */
  async getNotificationsByUserId(userId?: string): Promise<AppNotification[]> {
    const realUserId = userId ? await userRepository.resolveUserId(userId) : null;
    if (!realUserId) {
      const res = await query<NotificationRow>(
        `SELECT * FROM notifications
         WHERE user_id IS NULL
         ORDER BY created_at DESC
         LIMIT 20`
      );
      if (!res) return [];
      return res.rows.map((row) => ({
        id: row.id,
        title: row.title,
        message: row.message,
        time: new Date(row.created_at).toLocaleDateString("vi-VN"),
        read: false,
        link: normalizeNotificationLink(row.link),
      }));
    }

    const res = await query<NotificationJoinedRow>(
      `SELECT n.*,
              CASE
                WHEN n.user_id IS NULL THEN (nr.notification_id IS NOT NULL)
                ELSE (n.is_read = 1 OR nr.notification_id IS NOT NULL)
              END AS effective_read
       FROM notifications n
       LEFT JOIN notification_reads nr
         ON nr.notification_id = n.id AND nr.user_id = ?
       WHERE n.user_id = ? OR n.user_id IS NULL
       ORDER BY n.created_at DESC
       LIMIT 50`,
      [realUserId, realUserId]
    );

    if (!res) return [];

    return res.rows.map((row) => ({
      id: row.id,
      title: row.title,
      message: row.message,
      time: new Date(row.created_at).toLocaleDateString("vi-VN"),
      read: Boolean(row.effective_read ?? row.is_read),
      link: normalizeNotificationLink(row.link),
    }));
  },

  async markAsRead(notificationId: string, userId?: string): Promise<boolean> {
    if (!userId) return false;
    const realUserId = await userRepository.resolveUserId(userId);
    if (!realUserId) return false;

    const notifRes = await query<{ user_id: string | null }>(
      "SELECT user_id FROM notifications WHERE id = ? LIMIT 1",
      [notificationId]
    );
    const notif = notifRes?.rows[0];
    if (!notif) return false;

    if (notif.user_id === null) {
      await query(
        "INSERT IGNORE INTO notification_reads (notification_id, user_id) VALUES (?, ?)",
        [notificationId, realUserId]
      );
      return true;
    }

    if (notif.user_id !== realUserId) {
      return false;
    }

    const res = await query(
      "UPDATE notifications SET is_read = TRUE WHERE id = ? AND user_id = ?",
      [notificationId, realUserId]
    );
    return (res?.rowCount ?? 0) > 0;
  },

  async markAllAsRead(userId?: string): Promise<void> {
    if (!userId) return;
    const realUserId = await userRepository.resolveUserId(userId);
    if (!realUserId) return;

    await query(
      "UPDATE notifications SET is_read = TRUE WHERE user_id = ?",
      [realUserId]
    );
    await query(
      `INSERT IGNORE INTO notification_reads (notification_id, user_id)
       SELECT id, ? FROM notifications WHERE user_id IS NULL`,
      [realUserId]
    );
  },

  async createNotification(data: {
    userId?: string;
    title: string;
    message: string;
    link?: string;
  }): Promise<AppNotification | null> {
    const realUserId = data.userId ? await userRepository.resolveUserId(data.userId) : null;
    const id = crypto.randomUUID();
    await query(
      `INSERT INTO notifications (id, user_id, title, message, link)
       VALUES (?, ?, ?, ?, ?)`,
      [id, realUserId, data.title, data.message, data.link ?? null]
    );
    const res = await query<NotificationRow>(
      "SELECT * FROM notifications WHERE id = ? LIMIT 1",
      [id]
    );

    if (!res || res.rows.length === 0) return null;
    const row = res.rows[0];

    return {
      id: row.id,
      title: row.title,
      message: row.message,
      time: new Date(row.created_at).toLocaleDateString("vi-VN"),
      read: Boolean(row.is_read),
      link: row.link ?? undefined,
    };
  },
};
