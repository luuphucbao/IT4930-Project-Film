"use client";

import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useUserStore } from "@/hooks/useUserStore";
import MovieRow from "@/components/MovieRow";
import { MovieRowSkeleton } from "@/components/Skeleton";
import type { NextUpResponse } from "@/types/intelligence";
import type { Movie } from "@/types/movie";

export default function RecommendedForYouRow() {
  const { history, favorites, watchlist, mounted } = useUserStore();
  const [idleReady, setIdleReady] = useState(false);

  // Brief defer so Hero paints first without delaying the shelf noticeably
  useEffect(() => {
    const timer = setTimeout(() => setIdleReady(true), 250);
    return () => clearTimeout(timer);
  }, []);

  const seedHints = useMemo(() => {
    if (!mounted) return [];
    const combined = [
      ...(history || []).slice(0, 4).map((h) => ({
        slug: h.slug,
        title: h.name,
        original_title: h.original_name,
      })),
      ...(favorites || []).slice(0, 3).map((f) => ({
        slug: f.slug,
        title: f.name,
        original_title: f.original_name,
      })),
      ...(watchlist || []).slice(0, 3).map((w) => {
        const y = Number(w.year);
        return {
          slug: w.slug,
          title: w.name,
          original_title: w.original_name,
          year: Number.isFinite(y) && y > 1900 ? y : undefined,
        };
      }),
    ];
    const seen = new Set<string>();
    return combined.filter((item) => {
      if (seen.has(item.slug)) return false;
      seen.add(item.slug);
      return true;
    });
  }, [mounted, history, favorites, watchlist]);

  const signature = seedHints.map((s) => s.slug).join("|");

  const { data, isLoading } = useQuery({
    queryKey: ["home-personalized-recs", signature],
    enabled: mounted && idleReady && seedHints.length > 0,
    queryFn: async () => {
      const res = await fetch("/api/intelligence/next-up", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          seed: seedHints[0],
          history: seedHints.slice(1),
          allow_history_seed_fallback: true,
          top_k: 14,
        }),
      });
      if (!res.ok) return null;
      return (await res.json()) as NextUpResponse;
    },
    staleTime: 10 * 60 * 1000,
  });

  const movies = useMemo(() => {
    const recs = data?.recommendations || [];
    const watchedSlugs = new Set((history || []).map((h) => h.slug));
    const seedSlug = seedHints[0]?.slug;
    const fresh: Movie[] = [];
    const fallbackPlayable: Movie[] = [];
    for (const r of recs) {
      if (!r.playable_movie) continue;
      if (!watchedSlugs.has(r.playable_movie.slug)) {
        fresh.push(r.playable_movie);
      } else if (r.playable_movie.slug !== seedSlug) {
        fallbackPlayable.push(r.playable_movie);
      }
    }
    return fresh.length > 0 ? fresh : fallbackPlayable;
  }, [data, history, seedHints]);

  if (!mounted || seedHints.length === 0) {
    return null;
  }

  if (!idleReady || isLoading) {
    return (
      <div className="px-4 sm:px-6 lg:px-8 my-8">
        <MovieRowSkeleton />
      </div>
    );
  }

  if (movies.length === 0) {
    return null;
  }

  return (
    <div className="cv-auto">
      <MovieRow
        title="Dành Riêng Cho Bạn"
        subtitle="Tổng hợp theo các phim bạn vừa xem và danh sách yêu thích gần đây"
        movies={movies}
      />
    </div>
  );
}
