import { NextRequest, NextResponse } from "next/server";
import {
  fetchPythonBackend,
  resolvePlayableBatch,
} from "@/lib/intelligenceBackend";
import type {
  FranchiseRoadmap,
  MovieIntelligenceResponse,
  SentimentPrestigeProfile,
} from "@/types/intelligence";

export const dynamic = "force-dynamic";

interface CachedIntelEntry {
  expiresAt: number;
  payload: MovieIntelligenceResponse;
}

const intelCache = new Map<string, CachedIntelEntry>();
const INTEL_TTL_MS = 10 * 60 * 1000;
const MAX_INTEL_CACHE = 500;

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const cacheKey = `${body?.slug || ""}::${body?.tmdb_id || ""}::${body?.imdb_id || ""}::${body?.original_title || body?.title || ""}::${body?.year || ""}`;
    const cached = intelCache.get(cacheKey);
    if (cached && cached.expiresAt > Date.now()) {
      return NextResponse.json(cached.payload);
    }

    const resolved = await fetchPythonBackend<{
      matched: boolean;
      match_method: string;
      movie_key: number | null;
    }>("/api/v1/resolve-entity", {
      method: "POST",
      body,
      timeoutMs: 3500,
    });

    if (!resolved.ok || !resolved.data?.matched || !resolved.data.movie_key) {
      // Try franchise roadmap by title hint even if exact movie didn't match
      let franchise: FranchiseRoadmap | undefined;
      if (body?.original_title || body?.title) {
        const franRes = await fetchPythonBackend<FranchiseRoadmap>(
          `/api/v1/benchmarks/franchise?title=${encodeURIComponent(
            body.original_title || body.title
          )}`,
          { method: "GET", timeoutMs: 2500 }
        );
        if (franRes.ok && franRes.data?.found) {
          franchise = franRes.data;
        }
      }
      return NextResponse.json({
        matched: false,
        match_method: resolved.data?.match_method || "unmatched",
        franchise,
      } satisfies MovieIntelligenceResponse);
    }

    const mk = resolved.data.movie_key;
    const intel = await fetchPythonBackend<{
      sentiment_prestige: SentimentPrestigeProfile;
      franchise: FranchiseRoadmap;
    }>(`/api/v1/movies/${mk}/intelligence`, { method: "GET", timeoutMs: 4500 });

    if (!intel.ok || !intel.data) {
      return NextResponse.json({
        matched: false,
        match_method: "error",
      } satisfies MovieIntelligenceResponse);
    }

    // Resolve playable slugs in bounded batches
    let franchise = intel.data.franchise;
    if (franchise?.found && franchise.installments.length > 0) {
      const batch = await resolvePlayableBatch(franchise.installments, {
        maxCandidates: 20,
        concurrency: 4,
      });
      franchise = {
        ...franchise,
        installments: batch.map((inst) => ({
          ...inst,
          playable_slug: inst.playable_movie?.slug || null,
        })),
      };
    }

    const payload: MovieIntelligenceResponse = {
      matched: true,
      match_method: resolved.data.match_method,
      movie_key: mk,
      sentiment_prestige: intel.data.sentiment_prestige,
      franchise,
    };

    if (intelCache.size >= MAX_INTEL_CACHE) {
      const oldestKey = intelCache.keys().next().value;
      if (oldestKey) intelCache.delete(oldestKey);
    }
    intelCache.set(cacheKey, {
      expiresAt: Date.now() + INTEL_TTL_MS,
      payload,
    });

    return NextResponse.json(payload);
  } catch (err) {
    console.error("[POST /api/intelligence/movie] Error:", err);
    return NextResponse.json({
      matched: false,
      match_method: "error",
    } satisfies MovieIntelligenceResponse);
  }
}
