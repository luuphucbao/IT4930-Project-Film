"use client";

import Link from "next/link";
import { Bell, Send, MessageSquare, Trash2, Loader2, Sparkles, Star } from "lucide-react";
import type { AdminCommentRow } from "./types";

interface EngagementTabProps {
  comments: AdminCommentRow[];
  loading: boolean;
  actionBusy: boolean;
  notifTitle: string;
  notifMessage: string;
  notifMovieSlug: string;
  onNotifTitleChange: (val: string) => void;
  onNotifMessageChange: (val: string) => void;
  onNotifMovieSlugChange: (val: string) => void;
  onBroadcastNotification: (e: React.FormEvent) => void;
  onDeleteComment: (comment: AdminCommentRow) => void;
}

export default function EngagementTab({
  comments,
  loading,
  actionBusy,
  notifTitle,
  notifMessage,
  notifMovieSlug,
  onNotifTitleChange,
  onNotifMessageChange,
  onNotifMovieSlugChange,
  onBroadcastNotification,
  onDeleteComment,
}: EngagementTabProps) {
  const inputClass =
    "w-full rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-900 px-3.5 py-2.5 text-xs text-zinc-900 dark:text-zinc-100 outline-none focus:ring-2 focus:ring-violet-500/30 focus:border-violet-500 transition-colors";

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      {/* Left 5 Cols: Broadcast Notification + Live Preview */}
      <div className="lg:col-span-5 space-y-4">
        <form
          onSubmit={onBroadcastNotification}
          className="rounded-3xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60 p-5 sm:p-6 space-y-4"
        >
          <div>
            <h3 className="text-base font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
              <Bell className="h-4 w-4 text-violet-600 dark:text-violet-400" />
              <span>Phát Thông Báo Hệ Thống</span>
            </h3>
            <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
              Gửi trực tiếp tới chuông thông báo trên Web và ứng dụng Android.
            </p>
          </div>

          <div className="space-y-3">
            <div className="space-y-1.5">
              <label className="block text-xs font-semibold text-zinc-700 dark:text-zinc-300">
                Tiêu đề thông báo
              </label>
              <input
                type="text"
                required
                value={notifTitle}
                onChange={(e) => onNotifTitleChange(e.target.value)}
                placeholder="VD: Cập nhật BXH Thịnh Hành mới!"
                className={inputClass}
              />
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs font-semibold text-zinc-700 dark:text-zinc-300">
                Nội dung chi tiết
              </label>
              <textarea
                rows={3}
                required
                value={notifMessage}
                onChange={(e) => onNotifMessageChange(e.target.value)}
                placeholder="Nhập nội dung thông báo gửi tới toàn bộ thành viên..."
                className={inputClass}
              />
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs font-semibold text-zinc-700 dark:text-zinc-300">
                Slug phim đính kèm (tùy chọn)
              </label>
              <input
                type="text"
                value={notifMovieSlug}
                onChange={(e) => onNotifMovieSlugChange(e.target.value)}
                placeholder="VD: tro-choi-con-muc"
                className={`${inputClass} font-mono`}
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={actionBusy || !notifTitle.trim() || !notifMessage.trim()}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-violet-600 hover:bg-violet-500 text-white font-bold py-2.5 text-xs shadow-md shadow-violet-600/25 transition-all cursor-pointer disabled:opacity-50"
          >
            {actionBusy ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Send className="h-3.5 w-3.5" />
            )}
            <span>Gửi Thông Báo Toàn Hệ Thống</span>
          </button>
        </form>

        {/* Live Dropdown Preview matching NotificationDropdown.tsx */}
        <div className="rounded-3xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60 p-5 space-y-3">
          <div className="flex items-center justify-between text-xs">
            <span className="font-semibold text-zinc-600 dark:text-zinc-400 flex items-center gap-1.5">
              <Sparkles className="h-3.5 w-3.5 text-violet-500" />
              Xem trước trên chuông thông báo
            </span>
            <span className="rounded-full bg-violet-600/10 px-2 py-0.5 text-[10px] font-semibold text-violet-600 dark:text-violet-400">
              1 mới
            </span>
          </div>

          <div className="overflow-hidden rounded-2xl bg-white dark:bg-zinc-900 ring-1 ring-zinc-200 dark:ring-zinc-800 shadow-sm">
            <div className="px-4 py-3 bg-violet-500/5 text-left">
              <div className="flex items-start justify-between gap-2">
                <h5 className="text-xs font-bold text-zinc-900 dark:text-zinc-100">
                  {notifTitle.trim() || "Tiêu đề thông báo sẽ hiển thị tại đây"}
                </h5>
                <span className="text-[10px] text-zinc-400 shrink-0">
                  Vừa xong
                </span>
              </div>
              <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400 line-clamp-2">
                {notifMessage.trim() ||
                  "Nội dung chi tiết gửi đến tất cả thành viên MyCíne."}
              </p>
              {notifMovieSlug.trim() && (
                <p className="mt-1.5 text-[10px] font-mono text-violet-600 dark:text-violet-400">
                  Liên kết:{" "}
                  {notifMovieSlug.trim().startsWith("/") || notifMovieSlug.trim().startsWith("http")
                    ? notifMovieSlug.trim()
                    : `/phim/${notifMovieSlug.trim().replace(/^phim\//i, "").replace(/^\/+|\/+$/g, "")}`}
                </p>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Right 7 Cols: Comments Moderation */}
      <section className="lg:col-span-7 rounded-3xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60 p-5 sm:p-6 space-y-4">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
              <MessageSquare className="h-4 w-4 text-violet-600 dark:text-violet-400" />
              <span>Kiểm Duyệt Bình Luận Gần Đây ({comments.length})</span>
            </h3>
            <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
              Theo dõi và xử lý bình luận không phù hợp từ trang chi tiết phim
            </p>
          </div>
        </div>

        {loading ? (
          <div className="space-y-2.5 animate-pulse">
            {Array.from({ length: 5 }).map((_, i) => (
              <div
                key={i}
                className="h-20 rounded-2xl bg-white dark:bg-zinc-900/80 border border-zinc-200/60 dark:border-zinc-800/60"
              />
            ))}
          </div>
        ) : comments.length === 0 ? (
          <div className="rounded-2xl bg-white dark:bg-zinc-900/70 border border-zinc-200/60 dark:border-zinc-800/60 py-14 text-center space-y-2">
            <MessageSquare className="h-8 w-8 mx-auto text-zinc-400 opacity-40" />
            <p className="text-xs font-semibold text-zinc-600 dark:text-zinc-300">
              Chưa có bình luận nào trong hệ thống
            </p>
          </div>
        ) : (
          <div className="space-y-2.5">
            {comments.map((c) => {
              const initial = (c.username || c.email || "U")
                .charAt(0)
                .toUpperCase();

              return (
                <div
                  key={c.id}
                  className="rounded-2xl bg-white dark:bg-zinc-900/80 border border-zinc-200/60 dark:border-zinc-800/60 p-4 flex items-start justify-between gap-3 hover:border-zinc-300 dark:hover:border-zinc-700 transition-colors"
                >
                  <div className="flex items-start gap-3 min-w-0">
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-violet-600/10 text-xs font-bold text-violet-600 dark:text-violet-400">
                      {initial}
                    </span>

                    <div className="space-y-1 text-xs min-w-0">
                      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                        <span className="font-bold text-zinc-900 dark:text-zinc-100">
                          {c.username || c.email}
                        </span>
                        <span className="text-zinc-400">•</span>
                        <Link
                          href={`/phim/${c.movie_slug}`}
                          className="rounded-md bg-violet-600/10 px-2 py-0.5 text-[11px] font-semibold text-violet-600 dark:text-violet-400 hover:underline truncate max-w-[220px]"
                        >
                          {c.movie_name || c.movie_slug}
                        </Link>
                        {typeof c.rating === "number" && (
                          <span className="inline-flex items-center gap-0.5 text-[11px] font-bold text-amber-500">
                            <Star className="h-3 w-3 fill-current" />
                            {c.rating}
                          </span>
                        )}
                        <span className="text-[11px] text-zinc-400 tabular-nums">
                          {new Date(c.created_at).toLocaleString("vi-VN")}
                        </span>
                      </div>
                      <p className="text-zinc-700 dark:text-zinc-300 leading-relaxed break-words">
                        {c.content}
                      </p>
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => onDeleteComment(c)}
                    className="rounded-lg bg-rose-500/10 hover:bg-rose-600 text-rose-600 dark:text-rose-400 hover:text-white p-2 transition-colors shrink-0 cursor-pointer"
                    title="Xóa bình luận"
                    aria-label="Xóa bình luận"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
