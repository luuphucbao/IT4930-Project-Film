import crypto from "node:crypto";
import { NextRequest, NextResponse } from "next/server";
import { requireAdminUser } from "@/lib/auth/admin";
import { queryPg } from "@/lib/db";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const auth = await requireAdminUser(request);
  if (auth.errorResponse) return auth.errorResponse;

  try {
    const res = await queryPg<{
      id: string;
      user_id: string;
      title: string;
      message: string;
      type: string;
      movie_slug: string | null;
      is_read: boolean;
      created_at: string;
      email: string;
    }>(
      `SELECT
        n.id,
        n.user_id,
        n.title,
        n.message,
        'system' AS type,
        n.link AS movie_slug,
        n.is_read,
        n.created_at,
        u.email
       FROM notifications n
       LEFT JOIN users u ON u.id = n.user_id
       ORDER BY n.created_at DESC
       LIMIT 60`
    );

    return NextResponse.json({
      status: true,
      notifications: res.rows,
    });
  } catch (err) {
    return NextResponse.json(
      {
        status: false,
        message: err instanceof Error ? err.message : "Failed to load notifications",
      },
      { status: 500 }
    );
  }
}

function buildNotificationLink(rawSlug?: string | null): string | null {
  const trimmed = (rawSlug || "").trim();
  if (!trimmed) return null;
  if (trimmed.startsWith("/") || trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
    return trimmed;
  }
  const cleanSlug = trimmed.replace(/^phim\//i, "").replace(/^\/+|\/+$/g, "");
  return cleanSlug ? `/phim/${cleanSlug}` : null;
}

export async function POST(request: NextRequest) {
  const auth = await requireAdminUser(request);
  if (auth.errorResponse) return auth.errorResponse;

  try {
    const body = await request.json();
    const { title, message, movieSlug = null, targetUserId = "all" } = body;

    if (!title?.trim() || !message?.trim()) {
      return NextResponse.json(
        { status: false, message: "Vui lòng nhập đầy đủ tiêu đề và nội dung thông báo." },
        { status: 400 }
      );
    }

    const normalizedLink = buildNotificationLink(movieSlug);

    if (targetUserId === "all") {
      await queryPg(
        `INSERT INTO notifications (id, user_id, title, message, link)
         VALUES (?, NULL, ?, ?, ?)`,
        [crypto.randomUUID(), title.trim(), message.trim(), normalizedLink]
      );
      return NextResponse.json({
        status: true,
        message: "Đã phát thông báo hệ thống tới toàn bộ người dùng!",
      });
    } else {
      const existingUser = await queryPg<{ id: string }>(
        `SELECT id FROM users WHERE id = ? LIMIT 1`,
        [targetUserId]
      );
      if (existingUser.rows.length === 0) {
        return NextResponse.json(
          { status: false, message: "Không tìm thấy người dùng mục tiêu." },
          { status: 404 }
        );
      }
      await queryPg(
        `INSERT INTO notifications (id, user_id, title, message, link)
         VALUES (?, ?, ?, ?, ?)`,
        [crypto.randomUUID(), targetUserId, title.trim(), message.trim(), normalizedLink]
      );
      return NextResponse.json({
        status: true,
        message: "Đã gửi thông báo tới người dùng.",
      });
    }
  } catch (err) {
    return NextResponse.json(
      {
        status: false,
        message: err instanceof Error ? err.message : "Failed to broadcast notification",
      },
      { status: 500 }
    );
  }
}
