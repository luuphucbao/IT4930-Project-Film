// ==============================================================================
// app/api/movies/[slug]/route.ts
// Unified Multi-Dataset Movie Detail Endpoint
// Resolves across KKPhim1 + VSMOV + NguonC + ChoPhim + PhimHDCSS + PostgreSQL
// ==============================================================================

import { NextRequest, NextResponse } from "next/server";
import { isDbConfigured } from "@/lib/db/client";
import { movieRepository } from "@/lib/repositories/movieRepository";
import { getUnifiedMovieDetail } from "@/services/unifiedCatalog";

export const dynamic = "force-dynamic";

export async function GET(
  _request: NextRequest,
  { params }: { params: Promise<{ slug: string }> }
) {
  const { slug } = await params;

  if (!slug || slug.trim().length === 0) {
    return NextResponse.json(
      { status: "error", message: "Movie slug is required" },
      { status: 400 }
    );
  }

  try {
    // 0. Check Admin curation flags (is_hidden / admin_edited) in MySQL first
    let curated: Awaited<ReturnType<typeof movieRepository.getCuratedOverlayBySlug>> = null;
    if (isDbConfigured()) {
      try {
        curated = await movieRepository.getCuratedOverlayBySlug(slug);
        if (curated?.is_hidden) {
          return NextResponse.json(
            { status: "error", message: "Không tìm thấy thông tin phim trên hệ thống" },
            { status: 404 }
          );
        }
      } catch {
        // Non-fatal DB check error
      }
    }

    // 1. Resolve live from Unified 6-Dataset Catalog (KKPhim -> VSMOV/NguonC/ChoPhim/PhimHDCSS)
    const unified = await getUnifiedMovieDetail(slug);
    if (unified && unified.movie) {
      const mergedMovie = { ...unified.movie };
      if (curated) {
        if (curated.admin_edited) {
          if (curated.name) mergedMovie.name = curated.name;
          if (curated.original_name !== null) mergedMovie.original_name = curated.original_name;
          if (curated.director !== null) mergedMovie.director = curated.director;
          if (curated.casts !== null) mergedMovie.casts = curated.casts;
        }
        if (curated.imdb_id) mergedMovie.imdb_id = curated.imdb_id;
        if (curated.douban_id) mergedMovie.douban_id = curated.douban_id;
      }

      // Asynchronously persist to MySQL cache for enrichment & offline resilience
      if (isDbConfigured()) {
        movieRepository.upsertMovieFromNguonC(mergedMovie).catch((upsertErr) => {
          console.warn(
            `[MovieCache] Background upsert failed for ${slug}:`,
            upsertErr instanceof Error ? upsertErr.message : String(upsertErr)
          );
        });
      }
      return NextResponse.json({
        ...unified,
        movie: mergedMovie,
        cached: false,
      });
    }

    // 2. Fallback to PostgreSQL Persistent Cache if all upstream datasets failed
    if (isDbConfigured()) {
      try {
        const cachedMovie = await movieRepository.findMovieBySlug(slug);
        if (cachedMovie && cachedMovie.episodes && cachedMovie.episodes.length > 0) {
          return NextResponse.json({
            status: "success",
            movie: cachedMovie,
            cached: true,
          });
        }
      } catch (err) {
        console.warn(
          `[MovieCache] Failed to read from database for slug ${slug}:`,
          err instanceof Error ? err.message : String(err)
        );
      }
    }

    return NextResponse.json(
      { status: "error", message: "Không tìm thấy thông tin phim trên hệ thống" },
      { status: 404 }
    );
  } catch (error) {
    const isTimeout =
      error instanceof DOMException && error.name === "TimeoutError";
    return NextResponse.json(
      {
        status: "error",
        message: isTimeout
          ? "Movie service timed out"
          : "Could not connect to upstream movie service",
      },
      { status: isTimeout ? 504 : 502 }
    );
  }
}
