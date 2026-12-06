import { NextRequest, NextResponse } from "next/server";
import { requireAdminUser } from "@/lib/auth/admin";
import { isDbConfigured, query, queryPg } from "@/lib/db";

export const dynamic = "force-dynamic";

async function probeEndpoint(
  name: string,
  url: string,
  headers?: Record<string, string>
): Promise<{ name: string; status: "online" | "degraded" | "offline"; latencyMs: number; detail: string }> {
  const start = Date.now();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 4000);
  try {
    const res = await fetch(url, {
      signal: controller.signal,
      headers: {
        Accept: "application/json",
        "User-Agent": "Mozilla/5.0 MyCine-Admin-HealthCheck/1.0",
        ...headers,
      },
      cache: "no-store",
    });
    const latencyMs = Date.now() - start;
    return {
      name,
      status: res.ok ? "online" : "degraded",
      latencyMs,
      detail: `HTTP ${res.status}`,
    };
  } catch (err) {
    return {
      name,
      status: "offline",
      latencyMs: Date.now() - start,
      detail: err instanceof Error ? err.message : "Timeout",
    };
  } finally {
    clearTimeout(timer);
  }
}

export async function GET(request: NextRequest) {
  const auth = await requireAdminUser(request);
  if (auth.errorResponse) return auth.errorResponse;

  try {
    const dbStart = Date.now();
    const dbConfigured = isDbConfigured();
    const countsRaw = dbConfigured
      ? await query<{
          users_count: string;
          movies_count: string;
          episodes_count: string;
          history_count: string;
          favorites_count: string;
          watchlist_count: string;
          comments_count: string;
          notifications_count: string;
          rankings_count: string;
        }>(`
      SELECT
        (SELECT COUNT(*) FROM users) AS users_count,
        (SELECT COUNT(*) FROM movies) AS movies_count,
        (SELECT COUNT(*) FROM episodes) AS episodes_count,
        (SELECT COUNT(*) FROM watch_history) AS history_count,
        (SELECT COUNT(*) FROM favorites) AS favorites_count,
        (SELECT COUNT(*) FROM watchlist) AS watchlist_count,
        (SELECT COUNT(*) FROM comments) AS comments_count,
        (SELECT COUNT(*) FROM notifications) AS notifications_count,
        (SELECT COUNT(*) FROM platform_rankings_cache) AS rankings_count
    `)
      : null;
    const dbLatencyMs = Date.now() - dbStart;
    const dbConnected = Boolean(countsRaw);
    const row = countsRaw?.rows[0];

    // Recent watch activity
    const recentActivityRes = await queryPg<{
      id: string;
      movie_slug: string;
      episode_slug: string;
      episode_name: string | null;
      watched_at: string;
      email: string;
      username: string | null;
      movie_name: string | null;
    }>(`
      SELECT
        wh.id,
        m.slug AS movie_slug,
        COALESCE(e.slug, '') AS episode_slug,
        e.name AS episode_name,
        wh.updated_at AS watched_at,
        u.email,
        u.username,
        m.name AS movie_name
      FROM watch_history wh
      JOIN users u ON u.id = wh.user_id
      LEFT JOIN movies m ON m.id = wh.movie_id
      LEFT JOIN episodes e ON e.id = wh.episode_id
      ORDER BY wh.updated_at DESC
      LIMIT 8
    `);

    // Probe external services in parallel
    const [kkphimHealth, vsmovHealth, nguoncHealth, doubanHealth, cinemetaHealth] =
      await Promise.all([
        probeEndpoint(
          "KKPhim Upstream API",
          "https://phimapi.com/danh-sach/phim-moi-cap-nhat?page=1"
        ),
        probeEndpoint(
          "VSMOV Backup Stream API",
          "https://vsmov.com/api/danh-sach/phim-moi-cap-nhat?page=1"
        ),
        probeEndpoint(
          "NguonC Catalog API",
          "https://phim.nguonc.com/api/films/phim-moi-cap-nhat?page=1"
        ),
        probeEndpoint(
          "Douban Rexxar BXH API",
          "https://m.douban.com/rexxar/api/v2/subject_collection/tv_hot/items?start=0&count=1&for_mobile=1",
          {
            Referer: "https://m.douban.com/subject_collection/tv_hot",
          }
        ),
        probeEndpoint(
          "Cinemeta (IMDb) API",
          "https://v3-cinemeta.strem.io/catalog/movie/top.json"
        ),
      ]);

    return NextResponse.json({
      status: true,
      adminEmail: auth.user.email,
      counts: {
        users: Number(row?.users_count || 0),
        movies: Number(row?.movies_count || 0),
        episodes: Number(row?.episodes_count || 0),
        watchHistory: Number(row?.history_count || 0),
        favorites: Number(row?.favorites_count || 0),
        watchlist: Number(row?.watchlist_count || 0),
        comments: Number(row?.comments_count || 0),
        notifications: Number(row?.notifications_count || 0),
        cachedPlatforms: Number(row?.rankings_count || 0),
      },
      health: [
        {
          name: "Database",
          status: dbConnected ? "online" : "offline",
          latencyMs: dbLatencyMs,
          detail: dbConnected
            ? "Connected"
            : dbConfigured
              ? "Unreachable"
              : "Not configured",
        },
        kkphimHealth,
        vsmovHealth,
        nguoncHealth,
        doubanHealth,
        cinemetaHealth,
      ],
      recentActivity: recentActivityRes.rows,
    });
  } catch (err) {
    console.error("[GET /api/admin/stats] Error:", err);
    return NextResponse.json(
      {
        status: false,
        message: err instanceof Error ? err.message : "Failed to load admin stats",
      },
      { status: 500 }
    );
  }
}
