"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { MessageSquare, ThumbsUp, Send, User, AlertCircle } from "lucide-react";
import { useUserStore } from "@/hooks/useUserStore";

interface CommentItem {
  id: string;
  author: string;
  avatar?: string;
  content: string;
  createdAt: string;
  likes: number;
  liked?: boolean;
}

interface MovieCommentsProps {
  movieSlug: string;
}

export default function MovieComments({ movieSlug }: MovieCommentsProps) {
  const { user } = useUserStore();
  const [commentText, setCommentText] = useState("");
  const [comments, setComments] = useState<CommentItem[]>([]);
  const [loadedSlug, setLoadedSlug] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  const loading = Boolean(movieSlug && loadedSlug !== movieSlug);

  // Load comments from API / Database
  useEffect(() => {
    if (!movieSlug) return;
    let isCancelled = false;

    fetch(`/api/comments?slug=${encodeURIComponent(movieSlug)}`)
      .then((res) => res.json())
      .then((data) => {
        if (!isCancelled && data.status === "success" && Array.isArray(data.comments)) {
          setComments(data.comments);
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!isCancelled) setLoadedSlug(movieSlug);
      });

    return () => {
      isCancelled = true;
    };
  }, [movieSlug]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = commentText.trim();
    if (!trimmed || submitting) return;

    if (!user?.id) {
      setErrorMsg("Vui lòng đăng nhập để gửi bình luận.");
      return;
    }

    setErrorMsg("");
    setSubmitting(true);
    try {
      const res = await fetch("/api/comments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          movieSlug,
          content: trimmed,
        }),
      });
      const data = await res.json();
      if (!res.ok || data.status !== "success" || !data.comment) {
        setErrorMsg(
          res.status === 401
            ? "Phiên đăng nhập đã hết hạn hoặc tài khoản đã bị khóa."
            : data?.message || "Không thể gửi bình luận. Vui lòng thử lại."
        );
        return;
      }
      setComments((prev) => [data.comment as CommentItem, ...prev]);
      setCommentText("");
    } catch {
      setErrorMsg("Lỗi kết nối khi gửi bình luận.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleLike = (id: string) => {
    setComments((prev) =>
      prev.map((c) => {
        if (c.id === id) {
          const liked = !c.liked;
          return {
            ...c,
            liked,
            likes: liked ? c.likes + 1 : c.likes - 1,
          };
        }
        return c;
      })
    );
  };

  return (
    <section className="rounded-2xl bg-zinc-50 dark:bg-zinc-900/60 p-6 sm:p-8 border border-zinc-200/60 dark:border-zinc-800/60 space-y-6">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
          <MessageSquare className="h-5 w-5 text-violet-500" />
          Bình luận & Đánh giá ({comments.length})
        </h3>
        <span className="text-xs text-zinc-400">
          Chia sẻ cảm nghĩ của bạn về bộ phim
        </span>
      </div>

      {/* New comment input */}
      <form onSubmit={handleSubmit} className="space-y-3">
        <div className="flex items-start gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-violet-600/10 text-violet-600 dark:text-violet-400 flex-shrink-0">
            <User className="h-5 w-5" />
          </div>
          <div className="flex-1">
            <textarea
              rows={3}
              value={commentText}
              onChange={(e) => setCommentText(e.target.value)}
              placeholder="Viết bình luận của bạn về bộ phim..."
              className="w-full rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-950 p-3 text-xs sm:text-sm text-zinc-900 dark:text-zinc-100 placeholder-zinc-400 outline-none focus:ring-2 focus:ring-violet-500/30 focus:border-violet-500 transition-all resize-none"
            />
          </div>
        </div>
        <div className="flex items-center justify-between gap-3">
          {errorMsg ? (
            <p className="inline-flex items-center gap-1.5 text-xs font-semibold text-rose-500">
              <AlertCircle className="h-3.5 w-3.5 shrink-0" />
              <span>{errorMsg}</span>
            </p>
          ) : !user ? (
            <p className="text-xs text-zinc-500">
              <Link href="/dang-nhap" className="font-semibold text-violet-600 dark:text-violet-400 hover:underline">
                Đăng nhập
              </Link>{" "}
              để tham gia bình luận.
            </p>
          ) : (
            <span />
          )}
          <button
            type="submit"
            disabled={!commentText.trim() || submitting}
            className="inline-flex items-center gap-1.5 rounded-xl bg-violet-600 px-4 py-2 text-xs font-bold text-white shadow-md hover:bg-violet-500 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
          >
            <Send className="h-3.5 w-3.5" />
            {submitting ? "Đang gửi..." : "Gửi bình luận"}
          </button>
        </div>
      </form>

      {/* Comment list */}
      <div className="space-y-4 pt-4 divide-y divide-zinc-200/60 dark:divide-zinc-800/60">
        {loading ? (
          <div className="py-6 text-center text-xs text-zinc-500">
            Đang tải bình luận...
          </div>
        ) : comments.length === 0 ? (
          <div className="py-6 text-center text-xs text-zinc-500">
            Chưa có bình luận nào. Hãy là người đầu tiên chia sẻ cảm nghĩ về bộ phim!
          </div>
        ) : (
          comments.map((comment) => (
            <div key={comment.id} className="pt-4 first:pt-0 space-y-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-xs text-zinc-800 dark:text-zinc-200">
                    {comment.author}
                  </span>
                  <span className="text-[10px] text-zinc-400">
                    •{" "}
                    {(() => {
                      const d = new Date(comment.createdAt);
                      return Number.isNaN(d.getTime())
                        ? comment.createdAt
                        : d.toLocaleDateString("vi-VN", {
                            day: "2-digit",
                            month: "2-digit",
                            year: "numeric",
                            hour: "2-digit",
                            minute: "2-digit",
                          });
                    })()}
                  </span>
                </div>
                <button
                  onClick={() => handleLike(comment.id)}
                  className={`flex items-center gap-1 text-xs transition-colors ${
                    comment.liked
                      ? "text-violet-600 font-bold"
                      : "text-zinc-400 hover:text-zinc-600"
                  }`}
                >
                  <ThumbsUp className="h-3.5 w-3.5" />
                  <span>{comment.likes}</span>
                </button>
              </div>
              <p className="text-xs sm:text-sm text-zinc-600 dark:text-zinc-300 leading-relaxed">
                {comment.content}
              </p>
            </div>
          ))
        )}
      </div>
    </section>
  );
}
