// ==============================================================================
// app/api/watchlist/route.ts
// User Watchlist (Xem Sau) API backed by MySQL `watchlist` table
// ==============================================================================

import { NextRequest, NextResponse } from "next/server";
import { getAuthenticatedUser } from "@/lib/auth/session";
import { isDbConfigured, query } from "@/lib/db/client";
import {
  ensureMovieStub,
  normalizePosterUrl,
} from "@/lib/repositories/favoriteRepository";
import type { WatchlistItem } from "@/types/movie";

interface WatchlistJoinedRow {
  slug: string;
  name: string;
  original_name: string | null;
  thumb_url: string | null;
  quality: string | null;
  current_episode: string | null;
  created_at: Date;
}

async function getWatchlistForUser(userId: string): Promise<WatchlistItem[]> {
  const res = await query<WatchlistJoinedRow>(
    `SELECT m.slug, m.name, m.original_name, m.thumb_url, m.quality, m.current_episode, w.created_at
     FROM watchlist w
     JOIN movies m ON w.movie_id = m.id
     WHERE w.user_id = ?
     ORDER BY w.created_at DESC
     LIMIT 100`,
    [userId]
  );
  if (!res) return [];
  return res.rows.map((r) => ({
    slug: r.slug,
    name: r.name,
    original_name: r.original_name ?? undefined,
    thumb_url: normalizePosterUrl(r.thumb_url),
    quality: r.quality ?? undefined,
    current_episode: r.current_episode ?? undefined,
    addedAt: new Date(r.created_at).toISOString(),
  }));
}

export async function GET(request: NextRequest) {
  const user = await getAuthenticatedUser(request);
  if (!user) {
    return NextResponse.json(
      { status: "error", message: "Unauthorized: Authentication required" },
      { status: 401 }
    );
  }

  if (!isDbConfigured()) {
    return NextResponse.json({ status: "success", watchlist: [] });
  }

  try {
    const watchlist = await getWatchlistForUser(user.id);
    return NextResponse.json({ status: "success", watchlist });
  } catch (err) {
    console.error("[Watchlist GET error]", err);
    return NextResponse.json(
      { status: "error", message: "Failed to fetch watchlist" },
      { status: 500 }
    );
  }
}

export async function POST(request: NextRequest) {
  const user = await getAuthenticatedUser(request);
  if (!user) {
    return NextResponse.json(
      { status: "error", message: "Unauthorized: Authentication required" },
      { status: 401 }
    );
  }

  if (!isDbConfigured()) {
    return NextResponse.json(
      { status: "error", message: "Database is not configured" },
      { status: 503 }
    );
  }

  try {
    const body = await request.json();
    const { action, watchlist, movie, slug } = body;

    if (action === "clear") {
      await query("DELETE FROM watchlist WHERE user_id = ?", [user.id]);
      return NextResponse.json({ status: "success", watchlist: [] });
    }

    if (action === "sync" && Array.isArray(watchlist)) {
      for (const item of watchlist) {
        if (!item?.slug) continue;
        const movieId = await ensureMovieStub(item);
        if (movieId) {
          const parsedDate = item.addedAt ? new Date(item.addedAt) : new Date();
          const addedAt = Number.isNaN(parsedDate.getTime()) ? new Date() : parsedDate;
          await query(
            "INSERT IGNORE INTO watchlist (user_id, movie_id, created_at) VALUES (?, ?, ?)",
            [user.id, movieId, addedAt]
          );
        }
      }
      const synced = await getWatchlistForUser(user.id);
      return NextResponse.json({ status: "success", watchlist: synced });
    }

    if (action === "remove" && slug) {
      await query(
        `DELETE w FROM watchlist w
         JOIN movies m ON w.movie_id = m.id
         WHERE w.user_id = ? AND m.slug = ?`,
        [user.id, slug]
      );
      const updated = await getWatchlistForUser(user.id);
      return NextResponse.json({ status: "success", watchlist: updated });
    }

    const targetMovie = movie || (slug ? { slug } : null);
    if (targetMovie?.slug) {
      const movieId = await ensureMovieStub(targetMovie);
      if (movieId) {
        const existsRes = await query<{ cnt: number }>(
          "SELECT COUNT(*) AS cnt FROM watchlist WHERE user_id = ? AND movie_id = ?",
          [user.id, movieId]
        );
        const exists = Number(existsRes?.rows[0]?.cnt || 0) > 0;
        if (action === "toggle" && exists) {
          await query("DELETE FROM watchlist WHERE user_id = ? AND movie_id = ?", [
            user.id,
            movieId,
          ]);
        } else {
          await query(
            "INSERT IGNORE INTO watchlist (user_id, movie_id) VALUES (?, ?)",
            [user.id, movieId]
          );
        }
      }
      const updated = await getWatchlistForUser(user.id);
      return NextResponse.json({ status: "success", watchlist: updated });
    }

    return NextResponse.json(
      { status: "error", message: "Invalid watchlist action" },
      { status: 400 }
    );
  } catch (err) {
    console.error("[Watchlist POST error]", err);
    return NextResponse.json(
      { status: "error", message: "Failed to update watchlist" },
      { status: 500 }
    );
  }
}
