import { NextRequest, NextResponse } from "next/server";
import { requireAdminUser, isAdminRole } from "@/lib/auth/admin";
import { queryPg } from "@/lib/db";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const auth = await requireAdminUser(request);
  if (auth.errorResponse) return auth.errorResponse;

  try {
    const { searchParams } = new URL(request.url);
    const q = (searchParams.get("q") || "").trim();

    let whereSql = "";
    const params: unknown[] = [];
    if (q) {
      params.push(`%${q}%`, `%${q}%`);
      whereSql = `WHERE LOWER(u.email) LIKE LOWER(?) OR LOWER(u.username) LIKE LOWER(?)`;
    }

    const res = await queryPg<{
      id: string;
      email: string;
      username: string | null;
      avatar_url: string | null;
      role: string;
      status: string;
      created_at: string;
      history_count: string;
      favorites_count: string;
      watchlist_count: string;
      comments_count: string;
    }>(
      `SELECT
        u.id,
        u.email,
        u.username,
        u.avatar_url,
        u.role,
        COALESCE(u.status, 'active') AS status,
        u.created_at,
        (SELECT COUNT(*) FROM watch_history wh WHERE wh.user_id = u.id) AS history_count,
        (SELECT COUNT(*) FROM favorites f WHERE f.user_id = u.id) AS favorites_count,
        (SELECT COUNT(*) FROM watchlist w WHERE w.user_id = u.id) AS watchlist_count,
        (SELECT COUNT(*) FROM comments c WHERE c.user_id = u.id) AS comments_count
      FROM users u
      ${whereSql}
      ORDER BY CASE WHEN u.role = 'admin' THEN 0 ELSE 1 END, u.created_at DESC
      LIMIT 100`,
      params
    );

    return NextResponse.json({
      status: true,
      users: res.rows.map((u) => ({
        ...u,
        historyCount: Number(u.history_count || 0),
        favoritesCount: Number(u.favorites_count || 0),
        watchlistCount: Number(u.watchlist_count || 0),
        commentsCount: Number(u.comments_count || 0),
      })),
    });
  } catch (err) {
    return NextResponse.json(
      {
        status: false,
        message: err instanceof Error ? err.message : "Failed to load users",
      },
      { status: 500 }
    );
  }
}

export async function PATCH(request: NextRequest) {
  const auth = await requireAdminUser(request);
  if (auth.errorResponse) return auth.errorResponse;

  try {
    const body = await request.json();
    const { userId, status, username } = body;

    if (!userId) {
      return NextResponse.json(
        { status: false, message: "Thiếu userId" },
        { status: 400 }
      );
    }

    const userRes = await queryPg<{ role: string }>(
      `SELECT role FROM users WHERE id = ? LIMIT 1`,
      [userId]
    );
    if (userRes.rows.length === 0) {
      return NextResponse.json(
        { status: false, message: "Không tìm thấy tài khoản người dùng." },
        { status: 404 }
      );
    }
    const targetRole = userRes.rows[0]?.role;

    const cleanStatus =
      typeof status === "string" ? status.trim().toLowerCase() : undefined;
    if (cleanStatus !== undefined && cleanStatus !== "active" && cleanStatus !== "suspended") {
      return NextResponse.json(
        { status: false, message: "Trạng thái tài khoản không hợp lệ (active | suspended)." },
        { status: 400 }
      );
    }

    if (isAdminRole(targetRole) && cleanStatus && cleanStatus !== "active") {
      return NextResponse.json(
        {
          status: false,
          message: "Không thể khóa tài khoản Quản trị viên của hệ thống!",
        },
        { status: 400 }
      );
    }

    const cleanUsername =
      typeof username === "string" && username.trim() ? username.trim() : null;

    await queryPg(
      `UPDATE users
       SET
         username = COALESCE(?, username),
         status = COALESCE(?, status),
         updated_at = NOW()
       WHERE id = ?`,
      [cleanUsername, cleanStatus ?? null, userId]
    );

    return NextResponse.json({
      status: true,
      message:
        cleanStatus === "suspended"
          ? "Đã khóa tài khoản người dùng."
          : cleanStatus === "active"
            ? "Đã mở khóa tài khoản người dùng."
            : "Cập nhật người dùng thành công.",
    });
  } catch (err: unknown) {
    const dbErr = err as { code?: string; message?: string };
    if (dbErr?.code === "ER_DUP_ENTRY" || dbErr?.message?.includes("Duplicate entry")) {
      return NextResponse.json(
        { status: false, message: "Tên người dùng đã tồn tại." },
        { status: 409 }
      );
    }
    return NextResponse.json(
      {
        status: false,
        message: err instanceof Error ? err.message : "Failed to update user",
      },
      { status: 500 }
    );
  }
}
