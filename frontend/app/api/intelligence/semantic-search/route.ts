import { NextRequest, NextResponse } from "next/server";
import {
  fetchPythonBackend,
  resolvePlayableBatch,
} from "@/lib/intelligenceBackend";
import type { SemanticSearchResponse } from "@/types/intelligence";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const { searchParams } = new URL(request.url);
  const q = (searchParams.get("q") || "").trim();
  const topK = Math.min(20, Math.max(1, parseInt(searchParams.get("top_k") || "12", 10) || 12));

  if (!q) {
    return NextResponse.json({
      status: "empty",
      query: "",
      engine_source: "none",
      items: [],
      latency_ms: 0,
    } satisfies SemanticSearchResponse);
  }

  const params = new URLSearchParams({ q, top_k: String(topK) });
  const genres = searchParams.getAll("genres");
  for (const g of genres) {
    if (g) params.append("genres", g);
  }
  const yMin = searchParams.get("year_min");
  const yMax = searchParams.get("year_max");
  if (yMin) params.set("year_min", yMin);
  if (yMax) params.set("year_max", yMax);

  const { ok, data } = await fetchPythonBackend<SemanticSearchResponse>(
    `/api/v1/search/semantic?${params.toString()}`,
    { method: "GET", timeoutMs: 5500 }
  );

  if (!ok || !data) {
    return NextResponse.json({
      status: "offline",
      query: q,
      engine_source: "none",
      items: [],
      latency_ms: 0,
      offline_fallback: true,
    } satisfies SemanticSearchResponse);
  }

  const resolvedItems = await resolvePlayableBatch(data.items || [], {
    maxCandidates: 8,
    concurrency: 3,
  });

  const playable = resolvedItems.filter((i) => Boolean(i.playable_movie));
  const others = resolvedItems.filter((i) => !i.playable_movie);

  return NextResponse.json({
    ...data,
    items: [...playable, ...others].slice(0, topK),
  });
}
