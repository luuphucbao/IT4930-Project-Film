"use client";

import { useEffect } from "react";
import { Edit3, X, Check, Loader2 } from "lucide-react";
import type { AdminMovieRow } from "./types";

interface EditMovieModalProps {
  movie: AdminMovieRow | null;
  busy: boolean;
  onChange: (updated: AdminMovieRow) => void;
  onClose: () => void;
  onSubmit: (e: React.FormEvent) => void;
}

/**
 * Centered modal for editing movie metadata in the admin directory.
 */
export default function EditMovieModal({
  movie,
  busy,
  onChange,
  onClose,
  onSubmit,
}: EditMovieModalProps) {
  useEffect(() => {
    if (!movie) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busy) onClose();
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [movie, busy, onClose]);

  if (!movie) return null;

  const inputClass =
    "w-full rounded-xl border border-zinc-200 dark:border-zinc-800 bg-zinc-50 dark:bg-zinc-950 py-2.5 px-3 text-xs sm:text-sm text-zinc-900 dark:text-zinc-100 outline-none focus:ring-2 focus:ring-violet-500/30 focus:border-violet-500 transition-colors";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-in fade-in duration-150"
      role="dialog"
      aria-modal="true"
      aria-labelledby="edit-movie-title"
      onClick={() => {
        if (!busy) onClose();
      }}
    >
      <form
        onSubmit={onSubmit}
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-3xl bg-white dark:bg-zinc-900 border border-zinc-200 dark:border-zinc-800 shadow-2xl p-6 sm:p-8 space-y-5"
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-zinc-100 dark:border-zinc-800 pb-4">
          <div className="min-w-0">
            <h3
              id="edit-movie-title"
              className="text-base font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2"
            >
              <Edit3 className="h-4 w-4 text-violet-500 shrink-0" />
              <span className="truncate">Chỉnh sửa thông tin phim</span>
            </h3>
            <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400 truncate">
              {movie.name} • <span className="font-mono">{movie.slug}</span>
            </p>
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={onClose}
            aria-label="Đóng"
            className="p-1.5 rounded-lg text-zinc-400 hover:text-zinc-600 dark:hover:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Fields */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">
              Tên phim
            </label>
            <input
              type="text"
              required
              value={movie.name}
              onChange={(e) => onChange({ ...movie, name: e.target.value })}
              className={inputClass}
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">
              Tên gốc
            </label>
            <input
              type="text"
              value={movie.original_name || ""}
              onChange={(e) =>
                onChange({ ...movie, original_name: e.target.value })
              }
              className={inputClass}
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">
              Đạo diễn
            </label>
            <input
              type="text"
              value={movie.director || ""}
              onChange={(e) => onChange({ ...movie, director: e.target.value })}
              className={inputClass}
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">
              Lượt xem nội bộ
            </label>
            <input
              type="number"
              min={0}
              value={movie.internal_views ?? 0}
              onChange={(e) =>
                onChange({
                  ...movie,
                  internal_views: Math.max(0, parseInt(e.target.value, 10) || 0),
                })
              }
              className={inputClass}
            />
          </div>

          <div className="sm:col-span-2 space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">
              Diễn viên (phân cách bằng dấu phẩy)
            </label>
            <input
              type="text"
              value={movie.casts || ""}
              onChange={(e) => onChange({ ...movie, casts: e.target.value })}
              placeholder="VD: Lee Jung-jae, Park Hae-soo..."
              className={inputClass}
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">
              IMDb ID
            </label>
            <input
              type="text"
              value={movie.imdb_id || ""}
              onChange={(e) => onChange({ ...movie, imdb_id: e.target.value })}
              placeholder="VD: tt10919420"
              className={`${inputClass} font-mono`}
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">
              Douban ID
            </label>
            <input
              type="text"
              value={movie.douban_id || ""}
              onChange={(e) =>
                onChange({ ...movie, douban_id: e.target.value })
              }
              placeholder="VD: 34812928"
              className={`${inputClass} font-mono`}
            />
          </div>

          <div className="sm:col-span-2 space-y-1.5">
            <label className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">
              Thứ tự ghim nổi bật (tùy chọn — số nhỏ hiển thị trước trên Trang chủ)
            </label>
            <input
              type="number"
              min={1}
              value={movie.pinned_rank ?? ""}
              onChange={(e) => {
                const raw = e.target.value.trim();
                onChange({
                  ...movie,
                  pinned_rank: raw === "" ? null : Math.max(1, parseInt(raw, 10) || 1),
                });
              }}
              placeholder="Để trống nếu không ghim vị trí"
              className={inputClass}
            />
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-2 pt-2 border-t border-zinc-100 dark:border-zinc-800">
          <button
            type="button"
            disabled={busy}
            onClick={onClose}
            className="rounded-xl px-4 py-2 text-xs font-semibold text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800 transition-colors cursor-pointer"
          >
            Hủy
          </button>
          <button
            type="submit"
            disabled={busy}
            className="inline-flex items-center gap-1.5 rounded-xl bg-violet-600 hover:bg-violet-500 px-5 py-2 text-xs font-bold text-white shadow-md shadow-violet-600/25 transition-all cursor-pointer disabled:opacity-50"
          >
            {busy ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Check className="h-3.5 w-3.5" />
            )}
            <span>{busy ? "Đang lưu..." : "Lưu thay đổi"}</span>
          </button>
        </div>
      </form>
    </div>
  );
}
