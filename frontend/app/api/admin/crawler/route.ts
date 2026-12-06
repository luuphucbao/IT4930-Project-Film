import { NextRequest, NextResponse } from "next/server";
import { requireAdminUser } from "@/lib/auth/admin";
import { crawlAllPlatformRankings } from "@/services/trendingCrawler";
import {
  getUnifiedLatestMovies,
  getUnifiedMovieDetail,
} from "@/services/unifiedCatalog";
import { movieRepository } from "@/lib/repositories/movieRepository";
import { enrichMovieData } from "@/services/movieEnricher";
import { queryPg } from "@/lib/db";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const auth = await requireAdminUser(request);
  if (auth.errorResponse) return auth.errorResponse;

  try {
    const res = await queryPg<{
      platform: string;
      title: string;
      subtitle: string | null;
      items: unknown;
      updated_at: string;
    }>(
      `SELECT platform, title, subtitle, items, updated_at
       FROM platform_rankings_cache
       ORDER BY platform ASC`
    );

    return NextResponse.json({
      status: true,
      caches: res.rows.map((r) => {
        const list = Array.isArray(r.items)
          ? r.items
          : r.items && typeof r.items === "object" && "items" in r.items && Array.isArray((r.items as { items: unknown[] }).items)
            ? (r.items as { items: unknown[] }).items
            : [];
        return {
          platformId: r.platform,
          platformName: r.title,
          categoryLabel: r.subtitle || "",
          itemCount: list.length,
          updatedAt: r.updated_at,
        };
      }),
    });
  } catch (err) {
    return NextResponse.json(
      {
        status: false,
        message: err instanceof Error ? err.message : "Failed to load crawler status",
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
    const { action } = body;

    if (action === "crawl_rankings") {
      // Remove legacy unversioned Douban cache rows so cache list reflects active keys
      await queryPg(
        `DELETE FROM platform_rankings_cache WHERE platform LIKE 'douban:%'`
      ).catch(() => {});

      const [payload] = await Promise.all([
        crawlAllPlatformRankings({ forceRefresh: true }),
        crawlAllPlatformRankings({
          forceRefresh: true,
          platform: "netflix",
          netflixCountry: "vn",
          netflixType: "films",
        }).catch(() => null),
        crawlAllPlatformRankings({
          forceRefresh: true,
          platform: "douban",
          doubanCategory: "tv_cn",
        }).catch(() => null),
        crawlAllPlatformRankings({
          forceRefresh: true,
          platform: "douban",
          doubanCategory: "movie",
        }).catch(() => null),
      ]);
      return NextResponse.json({
        status: true,
        message: `Đã cào mới BXH từ ${payload.platforms.length} nền tảng (Netflix TV/Films, Douban, Vân Hợp, Khốc Vân, VieON, FPT Play, iQIYI/WeTV)!`,
        updatedAt: payload.updatedAt,
        platformsCount: payload.platforms.length,
      });
    }

    if (action === "sync_latest_movies") {
      const limitCount = Math.min(12, Math.max(1, Number(body.limit || 6)));
      const latestRes = await getUnifiedLatestMovies(1);
      const items = (latestRes.items || []).slice(0, limitCount);
      const syncedSlugs: string[] = [];

      for (const item of items) {
        try {
          const detailRes = await getUnifiedMovieDetail(item.slug);
          if (detailRes?.movie) {
            await movieRepository.upsertMovieFromNguonC(detailRes.movie);
            await enrichMovieData(
              {
                slug: item.slug,
                title: item.name,
                originalTitle: item.original_name,
                year: item.year,
              },
              false,
              { incrementViews: false }
            );
            syncedSlugs.push(item.slug);
          }
        } catch {
          // Continue with next movie
        }
      }

      if (items.length > 0 && syncedSlugs.length === 0) {
        return NextResponse.json(
          {
            status: false,
            message: "Không thể đồng bộ phim mới từ các nguồn dữ liệu (upstream timeout hoặc lỗi).",
          },
          { status: 502 }
        );
      }

      return NextResponse.json({
        status: true,
        message: `Đã đồng bộ và làm giàu dữ liệu (Diễn viên, IMDb, Douban, Lượt xem) cho ${syncedSlugs.length} phim mới nhất!`,
        syncedSlugs,
      });
    }

    return NextResponse.json(
      { status: false, message: "Hành động crawler không hợp lệ" },
      { status: 400 }
    );
  } catch (err) {
    console.error("[POST /api/admin/crawler] Error:", err);
    return NextResponse.json(
      {
        status: false,
        message: err instanceof Error ? err.message : "Crawler execution error",
      },
      { status: 500 }
    );
  }
}
