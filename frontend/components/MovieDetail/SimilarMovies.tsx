"use client";

import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { getMoviesByGenre, getLatestMovies } from "@/services/api";
import MovieCard from "@/components/MovieCard";
import { MovieCardSkeleton } from "@/components/Skeleton";
import { Sparkles } from "lucide-react";
import { GENRES, resolveGenreSlug } from "@/lib/taxonomy";

interface SimilarMoviesProps {
  genreName?: string;
  genreSlug?: string;
  currentSlug: string;
}

export default function SimilarMovies({
  genreName,
  genreSlug,
  currentSlug,
}: SimilarMoviesProps) {
  // Resolve valid taxonomy slug without diacritics
  const resolvedSlug = useMemo(() => {
    if (genreSlug) {
      const cleanSlug = genreSlug.trim().toLowerCase();
      if (GENRES.some((g) => g.slug === cleanSlug)) return cleanSlug;
      const bySlugOrName = resolveGenreSlug(cleanSlug.replace(/-/g, " ")) || resolveGenreSlug(cleanSlug);
      if (bySlugOrName) return bySlugOrName;
    }
    return resolveGenreSlug(genreName);
  }, [genreName, genreSlug]);

  const { data, isLoading } = useQuery({
    queryKey: ["similar-movies", resolvedSlug || "latest"],
    queryFn: async () => {
      if (resolvedSlug) {
        const res = await getMoviesByGenre(resolvedSlug, 1);
        return res.data;
      } else {
        const res = await getLatestMovies(1);
        return res.data;
      }
    },
    staleTime: 5 * 60 * 1000,
  });

  const similarList = useMemo(() => {
    const raw = data?.items || [];
    const seen = new Set<string>();
    const unique: typeof raw = [];
    for (const m of raw) {
      if (m.slug === currentSlug) continue;
      const id = m.id || m.slug;
      if (id && !seen.has(id)) {
        seen.add(id);
        unique.push(m);
      } else if (!id) {
        unique.push(m);
      }
    }
    return unique.slice(0, 5);
  }, [data?.items, currentSlug]);

  if (isLoading) {
    return (
      <section className="space-y-4">
        <h3 className="text-lg font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-violet-500" />
          Phim Tương Tự
        </h3>
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-4">
          {Array.from({ length: 5 }).map((_, i) => (
            <MovieCardSkeleton key={i} />
          ))}
        </div>
      </section>
    );
  }

  if (similarList.length === 0) return null;

  return (
    <section className="space-y-4">
      <h3 className="text-lg font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
        <Sparkles className="h-5 w-5 text-violet-500" />
        {genreName
          ? `Phim Cùng Thể Loại ${genreName}`
          : "Phim Cùng Thể Loại Có Thể Bạn Thích"}
      </h3>
      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-4 sm:gap-5">
        {similarList.map((movie) => (
          <MovieCard key={movie.slug} movie={movie} />
        ))}
      </div>
    </section>
  );
}
