// ==============================================================================
// lib/intelligenceBackend.ts
// Server-only client for the Python FastAPI Lakehouse & Recommendation service
// ==============================================================================

import { isDbConfigured } from "@/lib/db/client";
import { movieRepository } from "@/lib/repositories/movieRepository";
import {
  kkphimCatalogAdapter,
  type KKPhimRawV1ListResponse,
} from "@/services/kkphimCatalogAdapter";
import type { Movie } from "@/types/movie";

const PYTHON_API_URL = (
  process.env.MYCINE_PY_API_URL ||
  process.env.NEXT_PUBLIC_PY_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/+$/, "");

const KKPHIM_BASE = (
  process.env.NEXT_PUBLIC_KKPHIM_API_URL ?? "https://phimapi.com"
).replace(/\/+$/, "");

export async function fetchPythonBackend<T>(
  path: string,
  options: {
    method?: "GET" | "POST";
    body?: unknown;
    timeoutMs?: number;
  } = {}
): Promise<{ ok: boolean; data: T | null; error?: string }> {
  const { method = "GET", body, timeoutMs = 4500 } = options;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const res = await fetch(`${PYTHON_API_URL}${path}`, {
      method,
      signal: controller.signal,
      headers: {
        Accept: "application/json",
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      cache: "no-store",
    });

    if (!res.ok) {
      return { ok: false, data: null, error: `HTTP ${res.status}` };
    }
    const json = (await res.json()) as T;
    return { ok: true, data: json };
  } catch (err) {
    return {
      ok: false,
      data: null,
      error: err instanceof Error ? err.message : "Backend unavailable",
    };
  } finally {
    clearTimeout(timer);
  }
}

// ─── Playable Catalog Resolution Cache (bridges Lakehouse titles -> MyCine slugs) ──

interface CatalogMatchCacheEntry {
  expiresAt: number;
  movie: Movie | null;
}

const catalogMatchCache = new Map<string, CatalogMatchCacheEntry>();
const MATCH_TTL_MS = 15 * 60 * 1000;

function normalizeMatchKey(title: string, year?: number | null): string {
  return `${title.trim().toLowerCase()}::${year || ""}`;
}

function normalizeTitleForMatch(title?: string | null): string {
  if (!title) return "";
  return title
    .toLowerCase()
    .normalize("NFKC")
    .replace(/['’`]/g, "")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function isYearCompatible(
  candidateYear?: number | string | null,
  targetYear?: number | null,
  tolerance = 2
): boolean {
  if (!targetYear || !candidateYear) return true;
  const parsed = Number(candidateYear);
  if (!Number.isFinite(parsed) || parsed < 1900) return true;
  return Math.abs(parsed - targetYear) <= tolerance;
}

function isPhraseMatch(candidateNorm: string, targetNorm: string): boolean {
  if (!candidateNorm || !targetNorm) return false;
  if (candidateNorm === targetNorm) return true;
  // Require word boundaries so short titles like "Up" or "Her" don't match unrelated words
  const padded = ` ${candidateNorm} `;
  if (!padded.includes(` ${targetNorm} `)) return false;
  // Avoid matching long sequel/spinoff titles when target is much shorter
  return candidateNorm.length <= targetNorm.length * 1.8 + 8;
}

async function searchKKPhimFast(keyword: string): Promise<Movie[]> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 1500);
  try {
    const res = await fetch(
      `${KKPHIM_BASE}/v1/api/tim-kiem?keyword=${encodeURIComponent(keyword)}&page=1`,
      {
        signal: controller.signal,
        headers: { Accept: "application/json" },
        cache: "no-store",
      }
    );
    if (!res.ok) return [];
    const raw = (await res.json()) as KKPhimRawV1ListResponse;
    return kkphimCatalogAdapter.normalizeV1ListResponse(raw).items || [];
  } catch {
    return [];
  } finally {
    clearTimeout(timer);
  }
}

export async function resolvePlayableCatalogMovie(
  title: string,
  year?: number | null
): Promise<Movie | null> {
  const cleanTitle = (title || "").trim();
  if (!cleanTitle) return null;

  const key = normalizeMatchKey(cleanTitle, year);
  const cached = catalogMatchCache.get(key);
  if (cached && cached.expiresAt > Date.now()) {
    return cached.movie;
  }

  // 1. Check local MySQL cache first (< 2ms, zero external network)
  if (isDbConfigured()) {
    try {
      const localHit = await movieRepository.findPlayableByTitle(cleanTitle, year);
      if (localHit) {
        catalogMatchCache.set(key, {
          expiresAt: Date.now() + MATCH_TTL_MS,
          movie: localHit,
        });
        return localHit;
      }
    } catch {
      // Fall through to lightweight upstream JSON lookup
    }
  }

  // 2. Single lightweight JSON API query (avoids 5-site HTML scraping fan-out)
  try {
    const items = await searchKKPhimFast(cleanTitle);
    const normTarget = normalizeTitleForMatch(cleanTitle);

    const exactYearMatch = items.find((m) => {
      const nOrig = normalizeTitleForMatch(m.original_name);
      const nName = normalizeTitleForMatch(m.name);
      return (nOrig === normTarget || nName === normTarget) && isYearCompatible(m.year, year, 1);
    });

    const exactRelaxedYear =
      exactYearMatch ||
      items.find((m) => {
        const nOrig = normalizeTitleForMatch(m.original_name);
        const nName = normalizeTitleForMatch(m.name);
        return (nOrig === normTarget || nName === normTarget) && isYearCompatible(m.year, year, 2);
      });

    const phraseMatch =
      exactRelaxedYear ||
      items.find((m) => {
        if (!isYearCompatible(m.year, year, 2)) return false;
        const nOrig = normalizeTitleForMatch(m.original_name);
        const nName = normalizeTitleForMatch(m.name);
        return isPhraseMatch(nOrig, normTarget) || isPhraseMatch(nName, normTarget);
      }) ||
      null;

    catalogMatchCache.set(key, {
      expiresAt: Date.now() + MATCH_TTL_MS,
      movie: phraseMatch,
    });
    return phraseMatch;
  } catch {
    return null;
  }
}

/**
 * Resolve playable matches in small sequential batches to avoid saturating sockets.
 */
export async function resolvePlayableBatch<
  T extends { title: string; release_year?: number | null },
>(
  items: T[],
  options: { maxCandidates?: number; concurrency?: number } = {}
): Promise<Array<T & { playable_movie: Movie | null }>> {
  const { maxCandidates = 8, concurrency = 7 } = options;
  const head = items.slice(0, maxCandidates);
  const tail = items.slice(maxCandidates).map((item) => ({
    ...item,
    playable_movie: null as Movie | null,
  }));

  const resolved: Array<T & { playable_movie: Movie | null }> = [];
  for (let i = 0; i < head.length; i += concurrency) {
    const chunk = head.slice(i, i + concurrency);
    const chunkOut = await Promise.all(
      chunk.map(async (item) => ({
        ...item,
        playable_movie: await resolvePlayableCatalogMovie(
          item.title,
          item.release_year
        ),
      }))
    );
    resolved.push(...chunkOut);
  }
  return [...resolved, ...tail];
}
