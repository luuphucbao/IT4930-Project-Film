import { NextRequest, NextResponse } from "next/server";
import { requireAdminUser } from "@/lib/auth/admin";
import { queryPg } from "@/lib/db";
import { enrichMovieData, invalidateEnrichRealtimeCache } from "@/services/movieEnricher";
import { normalizeEpisodeLabel } from "@/lib/format";
import {
  getUnifiedMovieDetail,
  invalidateUnifiedDetailCache,
} from "@/services/unifiedCatalog";
import { movieRepository } from "@/lib/repositories/movieRepository";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const auth = await requireAdminUser(request);
  if (auth.errorResponse) return auth.errorResponse;

  try {
    const { searchParams } = new URL(request.url);
    const q = (searchParams.get("q") || "").trim();
    const page = Math.max(1, parseInt(searchParams.get("page") || "1", 10) || 1);
    const limit = Math.min(50, Math.max(5, parseInt(searchParams.get("limit") || "20", 10) || 20));
    const offset = (page - 1) * limit;

    let whereSql = "";
    const params: unknown[] = [];

    if (q) {
      const pattern = `%${q}%`;
      params.push(pattern, pattern, pattern, pattern);
      whereSql = `WHERE LOWER(m.name) LIKE LOWER(?) OR LOWER(m.original_name) LIKE LOWER(?) OR LOWER(m.slug) LIKE LOWER(?) OR LOWER(m.casts) LIKE LOWER(?)`;
    }

    const totalRes = await queryPg<{ count: string }>(
      `SELECT COUNT(*) AS count FROM movies m ${whereSql}`,
      params
    );
    const totalItems = Number(totalRes.rows[0]?.count || 0);

    const listRes = await queryPg<{
      id: string;
      slug: string;
      name: string;
      original_name: string | null;
      thumb_url: string | null;
      poster_url: string | null;
      year: number | null;
      quality: string | null;
      current_episode: string | null;
      casts: string | null;
      director: string | null;
      imdb_id: string | null;
      douban_id: string | null;
      is_featured: boolean;
      is_hidden: boolean;
      pinned_rank: number | null;
      internal_views: number;
      updated_at: string;
      episode_count: string;
    }>(
      `SELECT
        m.id,
        m.slug,
        m.name,
        m.original_name,
        m.thumb_url,
        m.poster_url,
        m.year,
        m.quality,
        m.current_episode,
        m.casts,
        m.director,
        m.imdb_id,
        m.douban_id,
        COALESCE(m.is_featured, FALSE) AS is_featured,
        COALESCE(m.is_hidden, FALSE) AS is_hidden,
        m.pinned_rank,
        COALESCE(m.internal_views, 0) AS internal_views,
        m.updated_at,
        (SELECT COUNT(*) FROM episodes e WHERE e.movie_id = m.id) AS episode_count
      FROM movies m
      ${whereSql}
      ORDER BY COALESCE(m.is_featured, FALSE) DESC, m.updated_at DESC
      LIMIT ? OFFSET ?`,
      [...params, limit, offset]
    );

    return NextResponse.json({
      status: true,
      items: listRes.rows.map((r) => ({
        ...r,
        is_featured: Boolean(r.is_featured),
        is_hidden: Boolean(r.is_hidden),
        current_episode: normalizeEpisodeLabel(r.current_episode),
        episode_count: Number(r.episode_count || 0),
      })),
      paginate: {
        current_page: page,
        total_page: Math.max(1, Math.ceil(totalItems / limit)),
        total_items: totalItems,
      },
    });
  } catch (err) {
    console.error("[GET /api/admin/movies] Error:", err);
    return NextResponse.json(
      {
        status: false,
        message: err instanceof Error ? err.message : "Failed to fetch movies",
      },
      { status: 500 }
    );
  }
}

export async function POST(request: NextRequest) {
  const auth = await requireAdminUser(request);
  if (auth.errorResponse) return auth.errorResponse;

  try {
    const body = await request.json();
    const { action, slug } = body;

    if (action === "enrich" && slug) {
      // Ensure movie & episodes are persisted from unified 6-dataset catalog if missing
      const existing = await queryPg<{ id: string }>(
        `SELECT id FROM movies WHERE slug = ? LIMIT 1`,
        [slug]
      );
      let resolvedMovieTitle: string | undefined;
      let resolvedOrigTitle: string | undefined;
      let resolvedYear: string | number | undefined;
      if (existing.rows.length === 0) {
        try {
          const unified = await getUnifiedMovieDetail(slug);
          if (unified?.movie) {
            resolvedMovieTitle = unified.movie.name;
            resolvedOrigTitle = unified.movie.original_name;
            resolvedYear = unified.movie.year;
            await movieRepository.upsertMovieFromNguonC(unified.movie);
          }
        } catch {
          // Proceed with enricher
        }
      }
      invalidateEnrichRealtimeCache(slug);
      invalidateUnifiedDetailCache(slug);
      const enriched = await enrichMovieData(
        {
          slug,
          title: resolvedMovieTitle,
          originalTitle: resolvedOrigTitle,
          year: resolvedYear,
        },
        true,
        { incrementViews: false }
      );
      return NextResponse.json({
        status: true,
        message: `Đã tự động cào và cập nhật thông tin cho phim "${slug}"`,
        enriched,
      });
    }

    if (action === "update" && slug) {
      const {
        name,
        original_name,
        casts,
        director,
        imdb_id,
        douban_id,
        is_featured,
        is_hidden,
        pinned_rank,
        internal_views,
      } = body;

      const setClauses: string[] = ["updated_at = NOW()"];
      const updateParams: unknown[] = [];
      let touchedCuratedMetadata = false;

      if (typeof name === "string" && name.trim()) {
        setClauses.push("name = ?");
        updateParams.push(name.trim());
        touchedCuratedMetadata = true;
      }
      if (original_name !== undefined) {
        setClauses.push("original_name = ?");
        updateParams.push(typeof original_name === "string" && original_name.trim() ? original_name.trim() : null);
        touchedCuratedMetadata = true;
      }
      if (casts !== undefined) {
        const cleanCasts = typeof casts === "string" && casts.trim() ? casts.trim() : null;
        setClauses.push("casts = ?");
        updateParams.push(cleanCasts);
        const castMembers = cleanCasts
          ? cleanCasts
              .split(/[,;/|]+/)
              .map((c) => c.trim())
              .filter(Boolean)
              .map((c) => ({ name: c, role: "Diễn viên" }))
          : [];
        setClauses.push("cast_data = ?");
        updateParams.push(JSON.stringify(castMembers));
        touchedCuratedMetadata = true;
      }
      if (director !== undefined) {
        setClauses.push("director = ?");
        updateParams.push(typeof director === "string" && director.trim() ? director.trim() : null);
        touchedCuratedMetadata = true;
      }
      if (imdb_id !== undefined) {
        setClauses.push("imdb_id = ?");
        updateParams.push(typeof imdb_id === "string" && imdb_id.trim() ? imdb_id.trim() : null);
        touchedCuratedMetadata = true;
      }
      if (douban_id !== undefined) {
        setClauses.push("douban_id = ?");
        updateParams.push(typeof douban_id === "string" && douban_id.trim() ? douban_id.trim() : null);
        touchedCuratedMetadata = true;
      }
      if (typeof is_featured === "boolean") {
        setClauses.push("is_featured = ?");
        updateParams.push(is_featured ? 1 : 0);
      }
      if (typeof is_hidden === "boolean") {
        setClauses.push("is_hidden = ?");
        updateParams.push(is_hidden ? 1 : 0);
      }
      if (pinned_rank !== undefined) {
        const parsedRank =
          pinned_rank === null || pinned_rank === ""
            ? null
            : Number.isFinite(Number(pinned_rank))
              ? Number(pinned_rank)
              : null;
        setClauses.push("pinned_rank = ?");
        updateParams.push(parsedRank);
      }
      if (internal_views !== undefined) {
        const parsedViews = Math.max(0, Number(internal_views) || 0);
        setClauses.push("internal_views = ?");
        updateParams.push(parsedViews);
        touchedCuratedMetadata = true;
      }

      if (touchedCuratedMetadata) {
        setClauses.push("admin_edited = 1");
      }

      updateParams.push(slug);
      await queryPg(
        `UPDATE movies SET ${setClauses.join(", ")} WHERE slug = ?`,
        updateParams
      );

      invalidateEnrichRealtimeCache(slug);
      invalidateUnifiedDetailCache(slug);

      return NextResponse.json({
        status: true,
        message: `Đã cập nhật thông tin phim "${slug}" thành công.`,
      });
    }

    if (action === "delete" && slug) {
      const delRes = await queryPg(`DELETE FROM movies WHERE slug = ?`, [slug]);
      invalidateEnrichRealtimeCache(slug);
      invalidateUnifiedDetailCache(slug);
      if ((delRes.rowCount || 0) === 0) {
        return NextResponse.json(
          { status: false, message: `Không tìm thấy phim "${slug}" trong cơ sở dữ liệu.` },
          { status: 404 }
        );
      }
      return NextResponse.json({
        status: true,
        message: `Đã xóa phim "${slug}" khỏi cơ sở dữ liệu nội bộ.`,
      });
    }

    return NextResponse.json(
      { status: false, message: "Hành động không hợp lệ" },
      { status: 400 }
    );
  } catch (err) {
    console.error("[POST /api/admin/movies] Error:", err);
    return NextResponse.json(
      {
        status: false,
        message: err instanceof Error ? err.message : "Failed to process movie action",
      },
      { status: 500 }
    );
  }
}
