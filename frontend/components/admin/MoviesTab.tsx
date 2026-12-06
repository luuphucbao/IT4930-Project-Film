"use client";

import Link from "next/link";
import {
  Sparkles,
  Search,
  Star,
  Eye,
  EyeOff,
  Edit3,
  Trash2,
  Film,
  Loader2,
  ExternalLink,
} from "lucide-react";
import Pagination from "@/components/Pagination";
import type { AdminMovieRow } from "./types";

interface MoviesTabProps {
  movies: AdminMovieRow[];
  loading: boolean;
  actionBusy: boolean;
  movieSearch: string;
  onSearchChange: (val: string) => void;
  onSearchSubmit: () => void;
  moviePage: number;
  movieTotalPages: number;
  onPageChange: (page: number) => void;
  enrichSlugInput: string;
  onEnrichSlugChange: (val: string) => void;
  onEnrichMovie: (slug: string) => void;
  onToggleFlag: (movie: AdminMovieRow, field: "is_featured" | "is_hidden") => void;
  onEditMovie: (movie: AdminMovieRow) => void;
  onDeleteMovie: (movie: AdminMovieRow) => void;
}

const FALLBACK_POSTER =
  "data:image/svg+xml;utf8," +
  encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="180" viewBox="0 0 120 180"><rect width="120" height="180" fill="#18181b"/><circle cx="60" cy="85" r="18" fill="#7c3aed" fill-opacity="0.25"/><path d="M55 77l14 8-14 8V77z" fill="#a78bfa"/></svg>'
  );

function resolvePosterUrl(raw?: string | null): string {
  if (!raw || raw.includes("phim.nguonc.com/public/images/")) return FALLBACK_POSTER;
  return raw.startsWith("http") ? raw : `https://phimimg.com/${raw.replace(/^\/+/, "")}`;
}

export default function MoviesTab({
  movies,
  loading,
  actionBusy,
  movieSearch,
  onSearchChange,
  onSearchSubmit,
  moviePage,
  movieTotalPages,
  onPageChange,
  enrichSlugInput,
  onEnrichSlugChange,
  onEnrichMovie,
  onToggleFlag,
  onEditMovie,
  onDeleteMovie,
}: MoviesTabProps) {
  return (
    <div className="space-y-6">
      {/* Toolbar: Auto-Enrich */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (enrichSlugInput.trim() && !actionBusy) {
            onEnrichMovie(enrichSlugInput);
          }
        }}
        className="rounded-2xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60 p-5 space-y-3"
      >
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-violet-600 dark:text-violet-400" />
            <span>Tự Động Cào & Gán Thông Tin Phim</span>
          </h3>
          <span className="hidden sm:inline text-[11px] text-zinc-500">
            IMDb • Douban • Diễn viên • Lượt xem
          </span>
        </div>
        <div className="flex flex-col sm:flex-row gap-2.5">
          <input
            type="text"
            value={enrichSlugInput}
            onChange={(e) => onEnrichSlugChange(e.target.value)}
            placeholder="Nhập slug phim (VD: tro-choi-con-muc, dau-pha-thuong-khung)..."
            className="flex-1 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-900 px-3.5 py-2.5 text-xs text-zinc-900 dark:text-zinc-100 outline-none focus:ring-2 focus:ring-violet-500/30 focus:border-violet-500"
          />
          <button
            type="submit"
            disabled={actionBusy || !enrichSlugInput.trim()}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-white font-bold px-4 py-2.5 text-xs shadow-md shadow-violet-600/25 transition-all cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed shrink-0"
          >
            {actionBusy ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Sparkles className="h-3.5 w-3.5" />
            )}
            <span>Cào & Lưu CSDL</span>
          </button>
        </div>
      </form>

      {/* Movie Directory Table */}
      <section className="rounded-3xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60 p-5 sm:p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
              <Film className="h-4 w-4 text-violet-600 dark:text-violet-400" />
              <span>Danh Sách Phim</span>
            </h2>
            <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5">
              Hiển thị {movies.length} phim ở trang {moviePage}/{movieTotalPages}
            </p>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              onSearchSubmit();
            }}
            className="flex items-center gap-2"
          >
            <div className="relative flex-1 sm:w-64">
              <Search className="h-3.5 w-3.5 text-zinc-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={movieSearch}
                onChange={(e) => onSearchChange(e.target.value)}
                placeholder="Tìm tên phim, diễn viên, slug..."
                className="w-full rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-900 pl-8 pr-3 py-2 text-xs text-zinc-900 dark:text-zinc-100 outline-none focus:ring-2 focus:ring-violet-500/30 focus:border-violet-500"
              />
            </div>
            <button
              type="submit"
              className="rounded-xl bg-violet-600 hover:bg-violet-500 text-white px-4 py-2 text-xs font-bold shadow-sm transition-colors cursor-pointer"
            >
              Tìm
            </button>
          </form>
        </div>

        {loading ? (
          <div className="space-y-2.5 animate-pulse">
            {Array.from({ length: 6 }).map((_, i) => (
              <div
                key={i}
                className="h-16 rounded-2xl bg-white dark:bg-zinc-900/80 border border-zinc-200/60 dark:border-zinc-800/60"
              />
            ))}
          </div>
        ) : movies.length === 0 ? (
          <div className="rounded-2xl bg-white dark:bg-zinc-900/70 border border-zinc-200/60 dark:border-zinc-800/60 py-14 text-center space-y-2">
            <Film className="h-8 w-8 mx-auto text-zinc-400 opacity-40" />
            <p className="text-xs font-semibold text-zinc-600 dark:text-zinc-300">
              Không tìm thấy phim phù hợp
            </p>
            <p className="text-[11px] text-zinc-500">
              Thử đổi từ khóa tìm kiếm hoặc cào phim mới bằng slug ở trên.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto rounded-2xl bg-white dark:bg-zinc-900/80 border border-zinc-200/60 dark:border-zinc-800/60">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-zinc-200/70 dark:border-zinc-800/80 text-zinc-500 dark:text-zinc-400">
                  <th className="py-3 px-4 font-semibold">Phim</th>
                  <th className="py-3 px-4 font-semibold">Tập / Năm</th>
                  <th className="py-3 px-4 font-semibold">Diễn viên & Đạo diễn</th>
                  <th className="py-3 px-4 font-semibold">IMDb / Douban</th>
                  <th className="py-3 px-4 font-semibold">Hiển thị</th>
                  <th className="py-3 px-4 font-semibold text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/60">
                {movies.map((m) => (
                  <tr
                    key={m.slug}
                    className="hover:bg-zinc-50/90 dark:hover:bg-zinc-800/40 transition-colors"
                  >
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-3">
                        <img
                          src={resolvePosterUrl(m.thumb_url || m.poster_url)}
                          alt={m.name}
                          onError={(e) => {
                            if (e.currentTarget.src !== FALLBACK_POSTER) {
                              e.currentTarget.src = FALLBACK_POSTER;
                            }
                          }}
                          className="h-14 w-10 rounded-lg object-cover shrink-0 bg-zinc-800 ring-1 ring-zinc-200/60 dark:ring-zinc-800"
                        />
                        <div className="min-w-0">
                          <Link
                            href={`/phim/${m.slug}`}
                            className="inline-flex items-center gap-1 font-bold text-zinc-900 dark:text-zinc-100 hover:text-violet-600 dark:hover:text-violet-400 transition-colors"
                          >
                            <span className="line-clamp-1">{m.name}</span>
                            <ExternalLink className="h-3 w-3 shrink-0 opacity-40" />
                          </Link>
                          {m.original_name && m.original_name !== m.name && (
                            <p className="text-[11px] text-zinc-500 dark:text-zinc-400 truncate max-w-[200px]">
                              {m.original_name}
                            </p>
                          )}
                          <p className="text-[10px] font-mono text-zinc-400 truncate max-w-[200px]">
                            {m.slug}
                          </p>
                        </div>
                      </div>
                    </td>

                    <td className="py-3 px-4 whitespace-nowrap">
                      <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                        {m.current_episode || `${m.episode_count} tập`}
                      </span>
                      <div className="mt-1 flex items-center gap-1.5 text-[11px] text-zinc-500">
                        <span>{m.year || "—"}</span>
                        <span>•</span>
                        <span className="rounded bg-violet-600/10 px-1.5 py-0.5 text-[10px] font-bold text-violet-600 dark:text-violet-400">
                          {m.quality || "HD"}
                        </span>
                      </div>
                    </td>

                    <td className="py-3 px-4 max-w-[220px]">
                      {m.casts ? (
                        <p className="text-[11px] text-zinc-700 dark:text-zinc-300 line-clamp-2">
                          {m.casts}
                        </p>
                      ) : (
                        <span className="text-[11px] text-zinc-400 italic">
                          Chưa cào diễn viên
                        </span>
                      )}
                      {m.director && (
                        <p className="mt-0.5 text-[10px] text-zinc-400 truncate">
                          ĐD: {m.director}
                        </p>
                      )}
                    </td>

                    <td className="py-3 px-4 whitespace-nowrap">
                      <div className="space-y-0.5 text-[11px] text-zinc-600 dark:text-zinc-400">
                        <div>
                          IMDb:{" "}
                          <span className="font-mono font-semibold text-zinc-800 dark:text-zinc-200">
                            {m.imdb_id || "Auto"}
                          </span>
                        </div>
                        <div>
                          Douban:{" "}
                          <span className="font-mono font-semibold text-zinc-800 dark:text-zinc-200">
                            {m.douban_id || "Auto"}
                          </span>
                        </div>
                      </div>
                    </td>

                    <td className="py-3 px-4">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => onToggleFlag(m, "is_featured")}
                          title="Đánh dấu nổi bật"
                          className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-bold transition-colors cursor-pointer ${
                            m.is_featured
                              ? "bg-amber-500/15 text-amber-600 dark:text-amber-400 ring-1 ring-amber-500/30"
                              : "bg-zinc-100 dark:bg-zinc-800 text-zinc-500 dark:text-zinc-400 hover:text-zinc-800 dark:hover:text-zinc-200"
                          }`}
                        >
                          <Star
                            className={`h-3 w-3 ${m.is_featured ? "fill-current" : ""}`}
                          />
                          {m.is_featured ? "Nổi bật" : "Thường"}
                        </button>

                        <button
                          type="button"
                          onClick={() => onToggleFlag(m, "is_hidden")}
                          title="Ẩn/Hiện phim"
                          className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-bold transition-colors cursor-pointer ${
                            m.is_hidden
                              ? "bg-rose-500/15 text-rose-600 dark:text-rose-400"
                              : "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                          }`}
                        >
                          {m.is_hidden ? (
                            <EyeOff className="h-3 w-3" />
                          ) : (
                            <Eye className="h-3 w-3" />
                          )}
                          {m.is_hidden ? "Đã ẩn" : "Hiển thị"}
                        </button>
                      </div>
                    </td>

                    <td className="py-3 px-4 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          disabled={actionBusy}
                          onClick={() => onEnrichMovie(m.slug)}
                          title="Tự động cào Diễn viên, IMDb, Douban, View"
                          className="rounded-lg bg-violet-600/10 hover:bg-violet-600 text-violet-600 dark:text-violet-400 hover:text-white p-2 transition-colors cursor-pointer disabled:opacity-50"
                        >
                          <Sparkles className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onEditMovie(m)}
                          title="Sửa thông tin"
                          className="rounded-lg bg-zinc-100 dark:bg-zinc-800 hover:bg-violet-600 text-zinc-600 dark:text-zinc-300 hover:text-white p-2 transition-colors cursor-pointer"
                        >
                          <Edit3 className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onDeleteMovie(m)}
                          title="Xóa khỏi DB"
                          className="rounded-lg bg-rose-500/10 hover:bg-rose-600 text-rose-600 dark:text-rose-400 hover:text-white p-2 transition-colors cursor-pointer"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <Pagination
          currentPage={moviePage}
          totalPage={movieTotalPages}
          onPageChange={onPageChange}
        />
      </section>
    </div>
  );
}
