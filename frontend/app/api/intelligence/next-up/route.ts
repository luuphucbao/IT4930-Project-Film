import { NextRequest, NextResponse } from "next/server";
import {
  fetchPythonBackend,
  resolvePlayableBatch,
} from "@/lib/intelligenceBackend";
import type { NextUpCandidate, NextUpResponse } from "@/types/intelligence";

export const dynamic = "force-dynamic";

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const { ok, data } = await fetchPythonBackend<NextUpResponse>(
      "/api/v1/recommend/next-up",
      { method: "POST", body, timeoutMs: 5500 }
    );

    if (!ok || !data) {
      return NextResponse.json({
        status: "offline",
        engine_source: "none",
        seed_matched: false,
        seed_match_method: "none",
        recommendations: [],
        latency_ms: 0,
        offline_fallback: true,
      } satisfies NextUpResponse);
    }

    // Resolve top candidates against MyCine playable catalog in bounded batches
    const recs = data.recommendations || [];
    const currentSlug = body?.seed?.slug ? String(body.seed.slug).toLowerCase() : "";
    const requestedTopK = Math.min(24, Math.max(1, Number(body?.top_k) || 10));

    const batchResolved = await resolvePlayableBatch(recs, {
      maxCandidates: Math.min(recs.length, Math.max(requestedTopK, 3)),
      concurrency: 7,
    });
    const enrichedRecs: NextUpCandidate[] = batchResolved.filter((rec) => {
      if (currentSlug && rec.playable_movie?.slug.toLowerCase() === currentSlug) {
        return false;
      }
      return true;
    });

    // Prioritize items playable directly on MyCine while preserving score order inside each group
    const playableItems = enrichedRecs.filter((r) => Boolean(r.playable_movie));
    const unplayableItems = enrichedRecs.filter((r) => !r.playable_movie);
    const ordered = [...playableItems, ...unplayableItems].slice(0, requestedTopK);

    return NextResponse.json({
      ...data,
      recommendations: ordered,
    });
  } catch (err) {
    console.error("[POST /api/intelligence/next-up] Error:", err);
    return NextResponse.json({
      status: "error",
      engine_source: "none",
      seed_matched: false,
      seed_match_method: "none",
      recommendations: [],
      latency_ms: 0,
      offline_fallback: true,
    } satisfies NextUpResponse);
  }
}
