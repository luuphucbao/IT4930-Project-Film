// ==============================================================================
// app/api/catalog/latest/route.ts
// Unified Latest Movies Endpoint (KKPhim1 + VSMOV + NguonC merged & deduplicated)
// ==============================================================================

import { NextRequest, NextResponse } from "next/server";
import { getUnifiedLatestMovies } from "@/services/unifiedCatalog";
import { isDbConfigured } from "@/lib/db/client";
import { movieRepository } from "@/lib/repositories/movieRepository";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const page = Math.max(1, parseInt(searchParams.get("page") || "1", 10) || 1);

    const result = await getUnifiedLatestMovies(page);
    let items = result.items || [];

    if (isDbConfigured()) {
      try {
        const hiddenSlugs = await movieRepository.getHiddenMovieSlugs(
          items.map((m) => m.slug)
        );
        if (hiddenSlugs.size > 0) {
          items = items.filter((m) => !hiddenSlugs.has(m.slug.toLowerCase()));
        }

        // Prepend Admin-featured / pinned movies on page 1 (HeroCarousel + Latest)
        if (page === 1) {
          const featured = await movieRepository.listFeaturedMovies(6);
          if (featured.length > 0) {
            const featuredSlugs = new Set(featured.map((f) => f.slug.toLowerCase()));
            items = [
              ...featured,
              ...items.filter((m) => !featuredSlugs.has(m.slug.toLowerCase())),
            ];
          }
        }
      } catch {
        // Non-fatal DB overlay error
      }
    }

    return NextResponse.json({ ...result, items });
  } catch (err) {
    console.error("[GET /api/catalog/latest] Error:", err);
    return NextResponse.json(
      {
        status: "error",
        message: err instanceof Error ? err.message : "Failed to load latest movies",
        items: [],
      },
      { status: 500 }
    );
  }
}
