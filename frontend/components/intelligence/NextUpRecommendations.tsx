"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Award, Check, Compass, Film, Info, Layers, Star, User, X } from "lucide-react";
import { getMoviesFiltered, getLatestMovies, getMovieDetail } from "@/services/api";
import { useUserStore } from "@/hooks/useUserStore";
import MovieCard from "@/components/MovieCard";
import { MovieCardSkeleton } from "@/components/Skeleton";
import { resolveGenreSlug } from "@/lib/taxonomy";
import type {
  NextUpCandidate,
  NextUpResponse,
} from "@/types/intelligence";
import type { Movie } from "@/types/movie";

interface NextUpRecommendationsProps {
  currentSlug: string;
  title: string;
  originalTitle?: string;
  year?: number | string;
  tmdbId?: string;
  imdbId?: string;
  genres: string[];
  description?: string;
}

export default function NextUpRecommendations({
  currentSlug,
  title,
  originalTitle,
  year,
  tmdbId,
  imdbId,
  genres,
  description,
}: NextUpRecommendationsProps) {
  const { history, mounted } = useUserStore();
  const [selectedReason, setSelectedReason] = useState<{
    rec: NextUpCandidate;
    movie: Movie;
  } | null>(null);
  const [showAll, setShowAll] = useState(false);

  useEffect(() => {
    if (!selectedReason) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSelectedReason(null);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [selectedReason]);

  const parsedYear = useMemo(() => {
    const n = Number(year);
    return Number.isFinite(n) && n > 1900 ? n : undefined;
  }, [year]);

  const historyHints = useMemo(() => {
    if (!mounted || !history) return [];
    return history
      .filter((h) => h.slug !== currentSlug)
      .slice(0, 5)
      .map((h) => ({
        slug: h.slug,
        title: h.name,
        original_title: h.original_name,
      }));
  }, [mounted, history, currentSlug]);

  // 1. Primary: Hybrid Next-Up from FastAPI Lakehouse + TreeSHAP
  const { data: hybridData, isLoading: hybridLoading } = useQuery({
    queryKey: ["next-up-hybrid", currentSlug, tmdbId || "", imdbId || ""],
    queryFn: async () => {
      const res = await fetch("/api/intelligence/next-up", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          seed: {
            slug: currentSlug,
            title,
            original_title: originalTitle,
            year: parsedYear,
            tmdb_id: tmdbId,
            imdb_id: imdbId,
            genres,
            description: description?.replace(/<[^>]+>/g, " ").slice(0, 300),
          },
          history: historyHints,
          top_k: 16,
          allow_history_seed_fallback: false,
        }),
      });
      if (!res.ok) return null;
      return (await res.json()) as NextUpResponse;
    },
    staleTime: 10 * 60 * 1000,
  });

  const playableHybrid = useMemo(() => {
    const recs = hybridData?.recommendations || [];
    const seen = new Set<string>();
    const out: Array<{ rec: NextUpCandidate; movie: Movie }> = [];
    for (const rec of recs) {
      if (rec.playable_movie && rec.playable_movie.slug !== currentSlug) {
        const key = rec.playable_movie.slug;
        if (!seen.has(key)) {
          seen.add(key);
          out.push({ rec, movie: rec.playable_movie });
        }
      }
      if (out.length >= 15) break;
    }
    return out;
  }, [hybridData, currentSlug]);

  const visibleHybrid = useMemo(
    () => (showAll ? playableHybrid : playableHybrid.slice(0, 10)),
    [playableHybrid, showAll]
  );

  // 2. Fallback: Multi-genre (AND-first, then OR) catalog list if backend offline or < 5 playable matches
  const fallbackGenreSlugs = useMemo(() => {
    const seen = new Set<string>();
    const out: string[] = [];
    for (const g of genres) {
      const s = resolveGenreSlug(g);
      if (s && !seen.has(s)) {
        seen.add(s);
        out.push(s);
      }
    }
    return out;
  }, [genres]);

  const needGenreFallback = !hybridLoading && playableHybrid.length < 5;
  const { data: genreData, isLoading: genreLoading } = useQuery({
    queryKey: ["similar-movies-fallback", fallbackGenreSlugs.join(",") || "latest"],
    enabled: needGenreFallback,
    queryFn: async () => {
      if (fallbackGenreSlugs.length > 0) {
        return (await getMoviesFiltered({ genre: fallbackGenreSlugs, page: 1, limit: 24 })).data;
      }
      return (await getLatestMovies(1)).data;
    },
    staleTime: 5 * 60 * 1000,
  });

  const fallbackMovies = useMemo(() => {
    const raw = genreData?.items || [];
    const usedSlugs = new Set(playableHybrid.map((p) => p.movie.slug));
    usedSlugs.add(currentSlug);
    const out: Movie[] = [];
    for (const m of raw) {
      if (!usedSlugs.has(m.slug)) {
        usedSlugs.add(m.slug);
        out.push(m);
      }
      if (out.length >= Math.max(0, 10 - playableHybrid.length)) break;
    }
    return out;
  }, [genreData, playableHybrid, currentSlug]);

  const isLoading = hybridLoading && playableHybrid.length === 0;
  if (isLoading) {
    return (
      <section className="space-y-4">
        <h3 className="text-lg font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
          <Compass className="h-5 w-5 text-violet-500" />
          Có Thể Bạn Muốn Xem Tiếp
        </h3>
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-4">
          {Array.from({ length: 10 }).map((_, i) => (
            <MovieCardSkeleton key={i} />
          ))}
        </div>
      </section>
    );
  }

  if (playableHybrid.length === 0 && (genreLoading || fallbackMovies.length === 0)) {
    return null;
  }

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-lg font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
          <Compass className="h-5 w-5 text-violet-500" />
          <span>Có Thể Bạn Muốn Xem Tiếp</span>
        </h3>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-4 sm:gap-5">
        {visibleHybrid.map(({ rec, movie }) => {
          const isOpen = selectedReason?.rec.movie_key === rec.movie_key;
          return (
            <div key={movie.slug} className="flex flex-col gap-1.5">
              <MovieCard movie={movie} />
              <div className="px-0.5 flex items-center justify-between gap-1.5">
                <span className="text-[11px] text-zinc-500 dark:text-zinc-400 truncate">
                  {rec.reason_pills?.[0] || "Phù hợp gu phim"}
                </span>
                {(rec.feature_breakdown?.length > 0 ||
                  Object.keys(rec.group_percentages || {}).length > 0) && (
                  <button
                    type="button"
                    onClick={() =>
                      setSelectedReason(isOpen ? null : { rec, movie })
                    }
                    className={`shrink-0 inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[10px] font-semibold transition-colors cursor-pointer ${
                      isOpen
                        ? "bg-violet-600 text-white"
                        : "bg-zinc-100 dark:bg-zinc-800/90 text-zinc-600 dark:text-zinc-300 hover:text-violet-600 dark:hover:text-violet-400"
                    }`}
                    title="Xem lý do gợi ý phim này"
                  >
                    <Info className="h-3 w-3" />
                    <span>Lý do</span>
                  </button>
                )}
              </div>
            </div>
          );
        })}

        {fallbackMovies.map((movie) => {
          const catList = Array.isArray(movie.category)
            ? movie.category
            : movie.category?.["2"]?.list;
          const movieSlugs = new Set(
            (catList || []).map((c) => resolveGenreSlug(c.slug || c.name || ""))
          );
          const matchedNames = genres.filter((g) => {
            const s = resolveGenreSlug(g);
            return Boolean(s && movieSlugs.has(s));
          });
          const label =
            matchedNames.length > 0
              ? `Cùng thể loại ${matchedNames.slice(0, 2).join(", ")}`
              : genres[0]
                ? `Cùng thể loại ${genres[0]}`
                : "Phim đề xuất thêm";
          return (
            <div key={movie.slug} className="flex flex-col gap-1.5">
              <MovieCard movie={movie} />
              <span className="px-0.5 text-[11px] text-zinc-500 dark:text-zinc-400 truncate">
                {label}
              </span>
            </div>
          );
        })}
      </div>

      {playableHybrid.length > 10 && (
        <div className="flex justify-center pt-1">
          <button
            type="button"
            onClick={() => setShowAll((prev) => !prev)}
            className="rounded-xl border border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-900/70 px-4 py-1.5 text-xs font-semibold text-zinc-700 dark:text-zinc-300 hover:border-violet-500/50 hover:text-violet-600 dark:hover:text-violet-400 transition-colors cursor-pointer"
          >
            {showAll
              ? "Thu gọn danh sách"
              : `Xem thêm ${playableHybrid.length - 10} phim gợi ý`}
          </button>
        </div>
      )}

      {/* Focused Reason Modal (avoids scrolling far below multi-row grid) */}
      {selectedReason && (
        <ReasonDetailModal
          candidate={selectedReason.rec}
          movie={selectedReason.movie}
          seedTitle={title}
          seedGenres={genres}
          onClose={() => setSelectedReason(null)}
        />
      )}
    </section>
  );
}

function getGroupLabel(key: string, candidate: NextUpCandidate): string {
  if (key === "director_cast_genre") {
    const pillsText = (candidate.reason_pills || []).join(" ");
    if (pillsText.includes("Cùng đạo diễn") || pillsText.includes("Chung diễn viên")) {
      return "Đạo diễn, diễn viên & thể loại";
    }
    return "Thể loại tương đồng";
  }
  const map: Record<string, string> = {
    plot_semantics: "Nội dung & chủ đề",
    cowatch_franchise: "Xem nối tiếp & cùng vũ trụ",
    collaborative_svd: "Khán giả cùng gu chọn xem",
    quality_prestige: "Chất lượng & điểm cộng đồng",
    community_tags: "Nhãn cảm xúc cộng đồng",
  };
  return map[key] || key;
}

const GENRE_EQUIVALENTS: Record<string, string[]> = {
  "tâm lý": ["tâm lý", "chính kịch"],
  "chính kịch": ["chính kịch", "tâm lý"],
  "khoa học": ["khoa học", "viễn tưởng", "khoa học viễn tưởng"],
  "viễn tưởng": ["viễn tưởng", "khoa học", "khoa học viễn tưởng"],
  "khoa học viễn tưởng": ["khoa học viễn tưởng", "viễn tưởng", "khoa học"],
  "âm nhạc": ["âm nhạc", "nhạc kịch"],
  "nhạc kịch": ["nhạc kịch", "âm nhạc"],
  "võ thuật": ["võ thuật", "hành động"],
  "hành động": ["hành động", "võ thuật"],
  "cổ trang": ["cổ trang", "lịch sử", "thần thoại"],
  "lịch sử": ["lịch sử", "cổ trang", "tiểu sử"],
  "trẻ em": ["trẻ em", "gia đình", "hoạt hình"],
};

function expandGenreTokens(genres: string[]): Set<string> {
  const out = new Set<string>();
  for (const g of genres) {
    const low = g.trim().toLowerCase();
    if (!low) continue;
    out.add(low);
    const eq = GENRE_EQUIVALENTS[low];
    if (eq) {
      for (const alias of eq) out.add(alias);
    }
  }
  return out;
}

function stripHtmlText(raw?: string | null): string {
  if (!raw) return "";
  return raw
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;/gi, " ")
    .replace(/&amp;/gi, "&")
    .replace(/&quot;/gi, "\"")
    .replace(/&#39;/gi, "'")
    .replace(/\s+/g, " ")
    .trim();
}

function ReasonDetailModal({
  candidate,
  movie,
  seedTitle,
  seedGenres,
  onClose,
}: {
  candidate: NextUpCandidate;
  movie: Movie;
  seedTitle: string;
  seedGenres: string[];
  onClose: () => void;
}) {
  const seedGenreSet = useMemo(() => expandGenreTokens(seedGenres), [seedGenres]);
  const initialDesc = useMemo(() => stripHtmlText(movie.description), [movie.description]);

  const { data: fetchedDetailDesc, isLoading: descLoading } = useQuery({
    queryKey: ["reason-movie-detail", movie.slug],
    enabled: !initialDesc && Boolean(movie.slug),
    queryFn: async () => {
      const res = await getMovieDetail(movie.slug);
      return res.data?.movie?.description || "";
    },
    staleTime: 10 * 60 * 1000,
  });

  const vietnameseDesc = useMemo(
    () => initialDesc || stripHtmlText(fetchedDetailDesc),
    [initialDesc, fetchedDetailDesc]
  );

  const displayGenres = candidate.genres_vi?.length
    ? candidate.genres_vi
    : candidate.genres || [];

  const matchedGenres = displayGenres.filter((g) =>
    seedGenreSet.has(g.trim().toLowerCase())
  );

  const gpEntries = Object.entries(candidate.group_percentages || {})
    .filter(([, pct]) => pct >= 5)
    .sort((a, b) => b[1] - a[1]);

  const poster = movie.thumb_url || movie.poster_url;
  const displayName = movie.name || candidate.title;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-xs p-4"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label={`Vì sao gợi ý ${displayName}`}
    >
      <div
        className="w-full max-w-lg rounded-2xl bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header with thumbnail & metadata */}
        <div className="p-5 flex items-start gap-4 border-b border-zinc-200/70 dark:border-zinc-800/80">
          {poster ? (
            <img
              src={poster}
              alt={displayName}
              referrerPolicy="no-referrer"
              className="w-16 aspect-[2/3] rounded-xl object-cover shrink-0 ring-1 ring-zinc-200 dark:ring-zinc-700"
            />
          ) : (
            <div className="w-16 aspect-[2/3] rounded-xl bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center shrink-0">
              <Film className="h-6 w-6 text-zinc-400" />
            </div>
          )}

          <div className="flex-1 min-w-0">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-violet-600 dark:text-violet-400">
                  Lý do gợi ý từ &ldquo;{seedTitle}&rdquo;
                </p>
                <h4 className="text-base font-bold text-zinc-900 dark:text-zinc-100 mt-0.5 truncate">
                  {displayName}
                </h4>
                {(movie.original_name || candidate.release_year || movie.year) && (
                  <p className="text-xs text-zinc-500 dark:text-zinc-400 truncate">
                    {[
                      movie.original_name && movie.original_name !== displayName
                        ? movie.original_name
                        : candidate.title !== displayName
                          ? candidate.title
                          : "",
                      movie.year || candidate.release_year || "",
                    ]
                      .filter(Boolean)
                      .join(" • ")}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={onClose}
                className="rounded-lg p-1.5 text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 cursor-pointer shrink-0"
                aria-label="Đóng"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
              {candidate.imdb_rating && (
                <span className="inline-flex items-center gap-1 rounded-md bg-amber-500/15 px-2 py-0.5 text-[11px] font-bold text-amber-600 dark:text-amber-400">
                  <Star className="h-3 w-3 fill-current" />
                  IMDb {candidate.imdb_rating.toFixed(1)}
                </span>
              )}
              {candidate.is_oscar_winner && (
                <span className="inline-flex items-center gap-1 rounded-md bg-amber-500/15 px-2 py-0.5 text-[11px] font-bold text-amber-600 dark:text-amber-300">
                  <Award className="h-3 w-3" />
                  Đoạt giải Oscar
                </span>
              )}
              {candidate.collection_name && (
                <span className="inline-flex items-center gap-1 rounded-md bg-violet-500/15 px-2 py-0.5 text-[11px] font-semibold text-violet-700 dark:text-violet-300">
                  <Layers className="h-3 w-3" />
                  {candidate.collection_name}
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Body: Concrete matching signals + factor weights */}
        <div className="p-5 space-y-4">
          {/* Matched genres & crew */}
          <div className="space-y-2.5">
            {displayGenres.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-xs font-medium text-zinc-500 dark:text-zinc-400 mr-1">
                  {matchedGenres.length > 0 ? "Trùng thể loại:" : "Thể loại:"}
                </span>
                {displayGenres.map((g) => {
                  const isShared = seedGenreSet.has(g.trim().toLowerCase());
                  return (
                    <span
                      key={g}
                      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                        isShared
                          ? "bg-violet-600/15 text-violet-700 dark:text-violet-300 border border-violet-500/30"
                          : "bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300"
                      }`}
                    >
                      {isShared && <Check className="h-3 w-3" />}
                      {g}
                    </span>
                  );
                })}
              </div>
            )}

            {(candidate.director && candidate.director !== "Unknown") ||
            (candidate.top_cast && candidate.top_cast.length > 0) ? (
              <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-zinc-600 dark:text-zinc-400">
                {candidate.director && candidate.director !== "Unknown" && (
                  <span className="inline-flex items-center gap-1">
                    <User className="h-3.5 w-3.5 text-zinc-400" />
                    <span>
                      Đạo diễn:{" "}
                      <strong className="text-zinc-800 dark:text-zinc-200 font-semibold">
                        {candidate.director}
                      </strong>
                    </span>
                  </span>
                )}
                {candidate.top_cast && candidate.top_cast.length > 0 && (
                  <span className="truncate max-w-full">
                    Diễn viên:{" "}
                    <span className="text-zinc-800 dark:text-zinc-200 font-medium">
                      {candidate.top_cast.slice(0, 3).join(", ")}
                    </span>
                  </span>
                )}
              </div>
            ) : null}

            {descLoading && !vietnameseDesc ? (
              <div className="space-y-1.5 animate-pulse">
                <div className="h-3 w-full rounded bg-zinc-200 dark:bg-zinc-800" />
                <div className="h-3 w-4/5 rounded bg-zinc-200 dark:bg-zinc-800" />
              </div>
            ) : vietnameseDesc ? (
              <p className="text-xs leading-relaxed text-zinc-600 dark:text-zinc-400 line-clamp-3">
                {vietnameseDesc}
              </p>
            ) : null}
          </div>

          {/* Factor contribution bars */}
          {gpEntries.length > 0 && (
            <div className="pt-3 border-t border-zinc-200/70 dark:border-zinc-800/80 space-y-2.5">
              <div className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">
                Mức độ đóng góp của các yếu tố:
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {gpEntries.map(([key, pct]) => (
                  <div key={key} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="text-zinc-600 dark:text-zinc-400">
                        {getGroupLabel(key, candidate)}
                      </span>
                      <span className="font-bold text-violet-600 dark:text-violet-400">
                        {pct.toFixed(0)}%
                      </span>
                    </div>
                    <div className="h-1.5 w-full rounded-full bg-zinc-200 dark:bg-zinc-800 overflow-hidden">
                      <div
                        className="h-full rounded-full bg-violet-600 dark:bg-violet-500"
                        style={{ width: `${Math.min(100, Math.max(6, pct))}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Footer CTA */}
        <div className="px-5 py-3.5 bg-zinc-50 dark:bg-zinc-950/60 border-t border-zinc-200/70 dark:border-zinc-800/80 flex items-center justify-end gap-2.5">
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl px-4 py-2 text-xs font-semibold text-zinc-600 dark:text-zinc-400 hover:bg-zinc-200/60 dark:hover:bg-zinc-800 cursor-pointer"
          >
            Đóng
          </button>
          <Link
            href={`/phim/${movie.slug}`}
            onClick={onClose}
            className="rounded-xl bg-violet-600 hover:bg-violet-500 text-white px-4 py-2 text-xs font-bold shadow-sm transition-colors"
          >
            Xem phim ngay →
          </Link>
        </div>
      </div>
    </div>
  );
}
