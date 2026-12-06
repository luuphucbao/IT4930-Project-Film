"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import Link from "next/link";
import { useUserStore } from "@/hooks/useUserStore";
import {
  ShieldCheck,
  ShieldAlert,
  Activity,
  Film,
  Users,
  Bell,
  Flame,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  User,
  LogIn,
  X,
} from "lucide-react";
import OverviewTab from "@/components/admin/OverviewTab";
import MoviesTab from "@/components/admin/MoviesTab";
import CrawlerTab from "@/components/admin/CrawlerTab";
import UsersTab from "@/components/admin/UsersTab";
import EngagementTab from "@/components/admin/EngagementTab";
import EditMovieModal from "@/components/admin/EditMovieModal";
import ConfirmDialog from "@/components/admin/ConfirmDialog";
import type {
  AdminTab,
  AdminStatsPayload,
  AdminMovieRow,
  AdminUserRow,
  AdminCommentRow,
  CrawlerCacheRow,
  AdminToast,
} from "@/components/admin/types";

interface PendingConfirm {
  title: string;
  description: string;
  confirmLabel: string;
  variant: "danger" | "primary";
  onConfirm: () => Promise<void>;
}

export default function AdminPortalPage() {
  const { user, mounted, isAdmin } = useUserStore();
  const authLoading = !mounted;
  const [activeTab, setActiveTab] = useState<AdminTab>("overview");
  const [toast, setToast] = useState<AdminToast | null>(null);
  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Overview state
  const [stats, setStats] = useState<AdminStatsPayload | null>(null);
  const [loadingStats, setLoadingStats] = useState(false);

  // Movies state
  const [movies, setMovies] = useState<AdminMovieRow[]>([]);
  const [movieSearch, setMovieSearch] = useState("");
  const movieSearchRef = useRef("");
  const [moviePage, setMoviePage] = useState(1);
  const [movieTotalPages, setMovieTotalPages] = useState(1);
  const [loadingMovies, setLoadingMovies] = useState(false);
  const [enrichSlugInput, setEnrichSlugInput] = useState("");
  const [editingMovie, setEditingMovie] = useState<AdminMovieRow | null>(null);
  const [actionBusy, setActionBusy] = useState(false);

  // Crawler state
  const [crawlerCaches, setCrawlerCaches] = useState<CrawlerCacheRow[]>([]);
  const [loadingCrawler, setLoadingCrawler] = useState(false);

  // Users state
  const [usersList, setUsersList] = useState<AdminUserRow[]>([]);
  const [userSearch, setUserSearch] = useState("");
  const userSearchRef = useRef("");
  const [loadingUsers, setLoadingUsers] = useState(false);

  // Engagement state
  const [commentsList, setCommentsList] = useState<AdminCommentRow[]>([]);
  const [notifTitle, setNotifTitle] = useState("");
  const [notifMessage, setNotifMessage] = useState("");
  const [notifMovieSlug, setNotifMovieSlug] = useState("");
  const [loadingEngagement, setLoadingEngagement] = useState(false);

  // Confirmation modal state
  const [pendingConfirm, setPendingConfirm] = useState<PendingConfirm | null>(null);

  const showToast = useCallback(
    (message: string, type: "success" | "error" = "success") => {
      if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
      setToast({ message, type });
      toastTimerRef.current = setTimeout(() => {
        setToast(null);
      }, 4500);
    },
    []
  );

  useEffect(() => {
    return () => {
      if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    };
  }, []);

  const fetchStats = useCallback(async () => {
    if (!isAdmin) return;
    setLoadingStats(true);
    try {
      const res = await fetch("/api/admin/stats");
      const data = await res.json();
      if (data?.status) {
        setStats(data);
      } else {
        showToast(data?.message || "Không thể tải thống kê hệ thống", "error");
      }
    } catch {
      showToast("Lỗi kết nối khi tải thống kê hệ thống", "error");
    } finally {
      setLoadingStats(false);
    }
  }, [isAdmin, showToast]);

  const fetchMovies = useCallback(
    async (q = movieSearchRef.current, page = 1) => {
      if (!isAdmin) return;
      setLoadingMovies(true);
      try {
        const res = await fetch(
          `/api/admin/movies?q=${encodeURIComponent(q)}&page=${page}&limit=15`
        );
        const data = await res.json();
        if (data?.status) {
          setMovies(data.items || []);
          setMovieTotalPages(data.paginate?.total_page || 1);
        } else {
          showToast(data?.message || "Không thể tải danh sách phim", "error");
        }
      } catch {
        showToast("Lỗi kết nối khi tải danh sách phim", "error");
      } finally {
        setLoadingMovies(false);
      }
    },
    [isAdmin, showToast]
  );

  const fetchCrawlerStatus = useCallback(async () => {
    if (!isAdmin) return;
    setLoadingCrawler(true);
    try {
      const res = await fetch("/api/admin/crawler");
      const data = await res.json();
      if (data?.status) {
        setCrawlerCaches(data.caches || []);
      } else {
        showToast(data?.message || "Không thể tải trạng thái BXH", "error");
      }
    } catch {
      showToast("Lỗi kết nối khi tải trạng thái crawler", "error");
    } finally {
      setLoadingCrawler(false);
    }
  }, [isAdmin, showToast]);

  const fetchUsers = useCallback(
    async (q = userSearchRef.current) => {
      if (!isAdmin) return;
      setLoadingUsers(true);
      try {
        const res = await fetch(`/api/admin/users?q=${encodeURIComponent(q)}`);
        const data = await res.json();
        if (data?.status) {
          setUsersList(data.users || []);
        } else {
          showToast(data?.message || "Không thể tải danh sách người dùng", "error");
        }
      } catch {
        showToast("Lỗi kết nối khi tải danh sách người dùng", "error");
      } finally {
        setLoadingUsers(false);
      }
    },
    [isAdmin, showToast]
  );

  const fetchEngagement = useCallback(async () => {
    if (!isAdmin) return;
    setLoadingEngagement(true);
    try {
      const res = await fetch("/api/admin/comments");
      const data = await res.json();
      if (data?.status) {
        setCommentsList(data.comments || []);
      } else {
        showToast(data?.message || "Không thể tải bình luận", "error");
      }
    } catch {
      showToast("Lỗi kết nối khi tải bình luận", "error");
    } finally {
      setLoadingEngagement(false);
    }
  }, [isAdmin, showToast]);

  useEffect(() => {
    if (!isAdmin) return;
    let cancelled = false;

    const loadTab = async () => {
      await Promise.resolve();
      if (cancelled) return;
      if (activeTab === "overview") await fetchStats();
      if (activeTab === "movies") await fetchMovies(movieSearchRef.current, moviePage);
      if (activeTab === "crawler") await fetchCrawlerStatus();
      if (activeTab === "users") await fetchUsers(userSearchRef.current);
      if (activeTab === "engagement") await fetchEngagement();
    };

    void loadTab();
    return () => {
      cancelled = true;
    };
  }, [
    isAdmin,
    activeTab,
    moviePage,
    fetchStats,
    fetchMovies,
    fetchCrawlerStatus,
    fetchUsers,
    fetchEngagement,
  ]);

  // Actions
  const handleEnrichMovie = async (slugToEnrich: string) => {
    const cleanSlug = slugToEnrich
      .trim()
      .replace(/^\/+|\/+$/g, "")
      .replace(/^phim\//, "");
    if (!cleanSlug) return;
    setActionBusy(true);
    try {
      const res = await fetch("/api/admin/movies", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "enrich", slug: cleanSlug }),
      });
      const data = await res.json();
      if (data?.status) {
        showToast(data.message || "Đã cào dữ liệu phim thành công!");
        setEnrichSlugInput("");
        fetchMovies(movieSearchRef.current, moviePage);
        void fetchStats();
      } else {
        showToast(data?.message || "Lỗi khi cào thông tin phim", "error");
      }
    } catch {
      showToast("Lỗi kết nối khi cào dữ liệu phim", "error");
    } finally {
      setActionBusy(false);
    }
  };

  const handleToggleMovieFlag = async (
    movie: AdminMovieRow,
    field: "is_featured" | "is_hidden"
  ) => {
    const nextVal = !movie[field];
    try {
      const res = await fetch("/api/admin/movies", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "update",
          slug: movie.slug,
          [field]: nextVal,
        }),
      });
      const data = await res.json();
      if (data?.status) {
        showToast(data.message);
        setMovies((prev) =>
          prev.map((m) => (m.slug === movie.slug ? { ...m, [field]: nextVal } : m))
        );
      } else {
        showToast(data?.message || "Không thể cập nhật trạng thái phim", "error");
      }
    } catch {
      showToast("Lỗi kết nối khi cập nhật trạng thái phim", "error");
    }
  };

  const handleSaveMovieEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingMovie) return;
    setActionBusy(true);
    try {
      const res = await fetch("/api/admin/movies", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "update",
          slug: editingMovie.slug,
          name: editingMovie.name,
          original_name: editingMovie.original_name,
          casts: editingMovie.casts,
          director: editingMovie.director,
          imdb_id: editingMovie.imdb_id,
          douban_id: editingMovie.douban_id,
          pinned_rank: editingMovie.pinned_rank,
          internal_views: editingMovie.internal_views,
        }),
      });
      const data = await res.json();
      if (data?.status) {
        showToast(data.message);
        setEditingMovie(null);
        fetchMovies(movieSearchRef.current, moviePage);
      } else {
        showToast(data?.message || "Cập nhật thông tin phim thất bại", "error");
      }
    } catch {
      showToast("Lỗi kết nối khi lưu thông tin phim", "error");
    } finally {
      setActionBusy(false);
    }
  };

  const requestDeleteMovie = (movie: AdminMovieRow) => {
    setPendingConfirm({
      title: "Xóa phim khỏi cơ sở dữ liệu?",
      description: `Bạn có chắc muốn xóa "${movie.name}" (${movie.slug}) khỏi CSDL nội bộ? Thao tác này sẽ xóa kèm toàn bộ lịch sử xem, yêu thích, xem sau và bình luận của người dùng gắn với phim này (nên dùng "Ẩn phim" nếu chỉ muốn ẩn khỏi giao diện).`,
      confirmLabel: "Xóa phim",
      variant: "danger",
      onConfirm: async () => {
        setActionBusy(true);
        try {
          const res = await fetch("/api/admin/movies", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ action: "delete", slug: movie.slug }),
          });
          const data = await res.json();
          if (data?.status) {
            showToast(data.message);
            setPendingConfirm(null);
            const nextPage = movies.length <= 1 && moviePage > 1 ? moviePage - 1 : moviePage;
            if (nextPage !== moviePage) {
              setMoviePage(nextPage);
            } else {
              fetchMovies(movieSearchRef.current, nextPage);
            }
            void fetchStats();
          } else {
            showToast(data?.message || "Không thể xóa phim", "error");
          }
        } catch {
          showToast("Lỗi kết nối khi xóa phim", "error");
        } finally {
          setActionBusy(false);
        }
      },
    });
  };

  const handleRunCrawlerAction = async (
    action: "crawl_rankings" | "sync_latest_movies"
  ) => {
    setActionBusy(true);
    try {
      const res = await fetch("/api/admin/crawler", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, limit: 8 }),
      });
      const data = await res.json();
      if (data?.status) {
        showToast(data.message);
        fetchCrawlerStatus();
        void fetchStats();
      } else {
        showToast(data?.message || "Lỗi khi chạy Crawler", "error");
      }
    } catch {
      showToast("Lỗi kết nối khi chạy Crawler", "error");
    } finally {
      setActionBusy(false);
    }
  };

  const handleToggleUserStatus = (u: AdminUserRow) => {
    if (u.role === "admin") return;
    const nextStatus = u.status === "active" ? "suspended" : "active";
    const isLocking = nextStatus === "suspended";

    setPendingConfirm({
      title: isLocking ? "Khóa tài khoản người dùng?" : "Mở khóa tài khoản?",
      description: isLocking
        ? `Tài khoản ${u.email} sẽ bị tạm khóa truy cập trên hệ thống.`
        : `Khôi phục quyền truy cập cho tài khoản ${u.email}.`,
      confirmLabel: isLocking ? "Khóa tài khoản" : "Mở khóa",
      variant: isLocking ? "danger" : "primary",
      onConfirm: async () => {
        setActionBusy(true);
        try {
          const res = await fetch("/api/admin/users", {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ userId: u.id, status: nextStatus }),
          });
          const data = await res.json();
          if (data?.status) {
            showToast(data.message);
            setUsersList((prev) =>
              prev.map((item) =>
                item.id === u.id ? { ...item, status: nextStatus } : item
              )
            );
            setPendingConfirm(null);
          } else {
            showToast(data?.message || "Không thể cập nhật trạng thái", "error");
          }
        } catch {
          showToast("Lỗi kết nối khi cập nhật trạng thái", "error");
        } finally {
          setActionBusy(false);
        }
      },
    });
  };

  const requestDeleteComment = (comment: AdminCommentRow) => {
    setPendingConfirm({
      title: "Xóa bình luận?",
      description: `Bình luận của ${comment.username || comment.email} trên phim "${
        comment.movie_name || comment.movie_slug
      }" sẽ bị xóa vĩnh viễn.`,
      confirmLabel: "Xóa bình luận",
      variant: "danger",
      onConfirm: async () => {
        setActionBusy(true);
        try {
          const res = await fetch(
            `/api/admin/comments?id=${encodeURIComponent(comment.id)}`,
            { method: "DELETE" }
          );
          const data = await res.json();
          if (data?.status) {
            showToast(data.message);
            setCommentsList((prev) => prev.filter((c) => c.id !== comment.id));
            setPendingConfirm(null);
            void fetchStats();
          } else {
            showToast(data?.message || "Không thể xóa bình luận", "error");
          }
        } catch {
          showToast("Lỗi kết nối khi xóa bình luận", "error");
        } finally {
          setActionBusy(false);
        }
      },
    });
  };

  const handleBroadcastNotification = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!notifTitle.trim() || !notifMessage.trim()) return;
    setActionBusy(true);
    try {
      const res = await fetch("/api/admin/notifications", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: notifTitle,
          message: notifMessage,
          movieSlug: notifMovieSlug.trim() || null,
          targetUserId: "all",
        }),
      });
      const data = await res.json();
      if (data?.status) {
        showToast(data.message);
        setNotifTitle("");
        setNotifMessage("");
        setNotifMovieSlug("");
        void fetchStats();
      } else {
        showToast(data?.message || "Không thể phát thông báo", "error");
      }
    } catch {
      showToast("Lỗi kết nối khi phát thông báo", "error");
    } finally {
      setActionBusy(false);
    }
  };

  const handleRefreshCurrentTab = () => {
    if (activeTab === "overview") fetchStats();
    if (activeTab === "movies") fetchMovies(movieSearchRef.current, moviePage);
    if (activeTab === "crawler") fetchCrawlerStatus();
    if (activeTab === "users") fetchUsers(userSearchRef.current);
    if (activeTab === "engagement") fetchEngagement();
  };

  const isRefreshingCurrentTab =
    (activeTab === "overview" && loadingStats) ||
    (activeTab === "movies" && loadingMovies) ||
    (activeTab === "crawler" && loadingCrawler) ||
    (activeTab === "users" && loadingUsers) ||
    (activeTab === "engagement" && loadingEngagement);

  if (authLoading) {
    return (
      <main className="flex-1 pt-24 pb-16 px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-7xl space-y-6 animate-pulse">
          <div className="h-40 rounded-3xl bg-zinc-100 dark:bg-zinc-900" />
          <div className="h-12 w-full max-w-xl rounded-2xl bg-zinc-100 dark:bg-zinc-900" />
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="h-28 rounded-2xl bg-zinc-100 dark:bg-zinc-900" />
            ))}
          </div>
        </div>
      </main>
    );
  }

  // Strict Client Guard matching app/tai-khoan/page.tsx
  if (!user || !isAdmin) {
    return (
      <main className="flex-1 pt-24 pb-16 px-4 sm:px-6 lg:px-8 flex items-center justify-center">
        <div className="w-full max-w-lg overflow-hidden rounded-3xl bg-white dark:bg-zinc-900 border border-zinc-200/80 dark:border-zinc-800/80 shadow-2xl p-8 sm:p-10 text-center space-y-6">
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-rose-500/10 text-rose-600 dark:text-rose-400">
            <ShieldAlert className="h-8 w-8" />
          </div>
          <div className="space-y-2">
            <h1 className="text-xl sm:text-2xl font-bold text-zinc-900 dark:text-zinc-100">
              Khu Vực Quản Trị Viên
            </h1>
            <p className="text-xs sm:text-sm text-zinc-500 dark:text-zinc-400 leading-relaxed">
              Quyền truy cập Trung tâm Điều hành MyCíne chỉ được cấp cho tài khoản Quản trị viên.
            </p>
          </div>
          <div className="pt-2 flex flex-col sm:flex-row items-center justify-center gap-3">
            <Link
              href="/"
              className="w-full sm:w-auto flex items-center justify-center gap-2 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-800 px-5 py-2.5 text-xs font-semibold text-zinc-800 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors"
            >
              Về trang chủ
            </Link>
            {!user && (
              <Link
                href="/dang-nhap?redirect=/admin"
                className="w-full sm:w-auto flex items-center justify-center gap-2 rounded-xl bg-violet-600 hover:bg-violet-500 px-5 py-2.5 text-xs font-bold text-white shadow-lg shadow-violet-600/30 transition-all"
              >
                <LogIn className="h-4 w-4" />
                <span>Đăng nhập Admin</span>
              </Link>
            )}
          </div>
        </div>
      </main>
    );
  }

  const tabs: {
    key: AdminTab;
    label: string;
    icon: React.ReactNode;
    count?: number;
  }[] = [
    {
      key: "overview",
      label: "Tổng Quan",
      icon: <Activity className="h-4 w-4" />,
    },
    {
      key: "movies",
      label: "Kho Phim",
      icon: <Film className="h-4 w-4" />,
      count: stats?.counts?.movies,
    },
    {
      key: "crawler",
      label: "BXH & Crawler",
      icon: <Flame className="h-4 w-4" />,
      count: stats?.counts?.cachedPlatforms,
    },
    {
      key: "users",
      label: "Thành Viên",
      icon: <Users className="h-4 w-4" />,
      count: stats?.counts?.users,
    },
    {
      key: "engagement",
      label: "Cộng Đồng & Thông Báo",
      icon: <Bell className="h-4 w-4" />,
      count: stats?.counts?.comments,
    },
  ];

  return (
    <main className="flex-1 pt-24 pb-16 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl space-y-6">
        {/* Toast notification */}
        {toast && (
          <div
            role="status"
            className={`fixed bottom-6 right-6 z-50 flex items-center gap-2.5 rounded-2xl px-4 py-3 text-xs sm:text-sm font-bold shadow-2xl border animate-in fade-in slide-in-from-bottom-2 duration-200 ${
              toast.type === "error"
                ? "bg-rose-600 text-white border-rose-500"
                : "bg-zinc-900 dark:bg-zinc-100 text-white dark:text-zinc-900 border-zinc-800 dark:border-zinc-200"
            }`}
          >
            {toast.type === "error" ? (
              <AlertCircle className="h-4 w-4 shrink-0" />
            ) : (
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400 dark:text-emerald-600" />
            )}
            <span className="max-w-xs sm:max-w-sm">{toast.message}</span>
            <button
              type="button"
              onClick={() => setToast(null)}
              aria-label="Đóng thông báo"
              className="ml-1 opacity-70 hover:opacity-100 cursor-pointer"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {/* Cohesive Header Card matching AccountPage + CatalogPage */}
        <section className="rounded-3xl bg-gradient-to-r from-violet-600/10 via-indigo-600/10 to-purple-600/10 p-6 sm:p-8 border border-violet-500/20 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-1.5 rounded-full bg-violet-600/10 border border-violet-500/20 px-3 py-1 text-xs font-bold text-violet-600 dark:text-violet-400">
              <ShieldCheck className="h-3.5 w-3.5" />
              <span>Quản trị hệ thống • {user.email}</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight bg-gradient-to-r from-violet-600 via-indigo-600 to-purple-600 dark:from-violet-400 dark:via-indigo-300 dark:to-purple-400 bg-clip-text text-transparent">
              Trung Tâm Điều Hành MyCíne
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-2 self-start md:self-center">
            <Link
              href="/tai-khoan"
              className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-800 px-3.5 py-2.5 text-xs font-semibold text-zinc-700 dark:text-zinc-200 hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors shadow-sm"
            >
              <User className="h-3.5 w-3.5 text-violet-500" />
              <span>Tài khoản</span>
            </Link>
            <button
              type="button"
              onClick={handleRefreshCurrentTab}
              disabled={isRefreshingCurrentTab}
              className="inline-flex items-center gap-2 rounded-xl bg-violet-600 hover:bg-violet-500 text-white font-bold px-4 py-2.5 text-xs shadow-md shadow-violet-600/30 transition-all cursor-pointer disabled:opacity-60"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${isRefreshingCurrentTab ? "animate-spin" : ""}`}
              />
              <span>Làm mới dữ liệu</span>
            </button>
          </div>
        </section>

        {/* Tab Switcher matching AccountPage & TrendingPage */}
        <div
          role="tablist"
          aria-label="Phân khu quản trị"
          className="flex items-center gap-2 overflow-x-auto pb-3 border-b border-zinc-200/60 dark:border-zinc-800/60 scrollbar-none"
        >
          {tabs.map((t) => {
            const isActive = activeTab === t.key;
            return (
              <button
                key={t.key}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => setActiveTab(t.key)}
                className={`flex items-center gap-2 rounded-xl px-3.5 sm:px-4 py-2 text-xs font-bold transition-all shrink-0 cursor-pointer ${
                  isActive
                    ? "bg-violet-600 text-white shadow-md shadow-violet-600/30"
                    : "text-zinc-600 dark:text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800 hover:text-zinc-900 dark:hover:text-zinc-100"
                }`}
              >
                {t.icon}
                <span>{t.label}</span>
                {typeof t.count === "number" && (
                  <span
                    className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold tabular-nums ${
                      isActive
                        ? "bg-white/20 text-white"
                        : "bg-zinc-200/80 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-400"
                    }`}
                  >
                    {t.count.toLocaleString("vi-VN")}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {/* Active Tab Content */}
        {activeTab === "overview" && (
          <OverviewTab
            stats={stats}
            loading={loadingStats}
            onNavigateTab={setActiveTab}
          />
        )}

        {activeTab === "movies" && (
          <MoviesTab
            movies={movies}
            loading={loadingMovies}
            actionBusy={actionBusy}
            movieSearch={movieSearch}
            onSearchChange={(val) => {
              setMovieSearch(val);
              movieSearchRef.current = val;
            }}
            onSearchSubmit={() => {
              setMoviePage(1);
              fetchMovies(movieSearchRef.current, 1);
            }}
            moviePage={moviePage}
            movieTotalPages={movieTotalPages}
            onPageChange={(page) => {
              setMoviePage(page);
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
            enrichSlugInput={enrichSlugInput}
            onEnrichSlugChange={setEnrichSlugInput}
            onEnrichMovie={handleEnrichMovie}
            onToggleFlag={handleToggleMovieFlag}
            onEditMovie={setEditingMovie}
            onDeleteMovie={requestDeleteMovie}
          />
        )}

        {activeTab === "crawler" && (
          <CrawlerTab
            caches={crawlerCaches}
            loading={loadingCrawler}
            actionBusy={actionBusy}
            onRunCrawler={handleRunCrawlerAction}
          />
        )}

        {activeTab === "users" && (
          <UsersTab
            users={usersList}
            loading={loadingUsers}
            userSearch={userSearch}
            onSearchChange={(val) => {
              setUserSearch(val);
              userSearchRef.current = val;
            }}
            onSearchSubmit={() => fetchUsers(userSearchRef.current)}
            onToggleStatus={handleToggleUserStatus}
          />
        )}

        {activeTab === "engagement" && (
          <EngagementTab
            comments={commentsList}
            loading={loadingEngagement}
            actionBusy={actionBusy}
            notifTitle={notifTitle}
            notifMessage={notifMessage}
            notifMovieSlug={notifMovieSlug}
            onNotifTitleChange={setNotifTitle}
            onNotifMessageChange={setNotifMessage}
            onNotifMovieSlugChange={setNotifMovieSlug}
            onBroadcastNotification={handleBroadcastNotification}
            onDeleteComment={requestDeleteComment}
          />
        )}

      </div>

      {/* Centered Edit Movie Modal */}
      <EditMovieModal
        movie={editingMovie}
        busy={actionBusy}
        onChange={setEditingMovie}
        onClose={() => setEditingMovie(null)}
        onSubmit={handleSaveMovieEdit}
      />

      {/* Accessible Confirmation Modal */}
      <ConfirmDialog
        open={Boolean(pendingConfirm)}
        title={pendingConfirm?.title || ""}
        description={pendingConfirm?.description || ""}
        confirmLabel={pendingConfirm?.confirmLabel}
        variant={pendingConfirm?.variant || "danger"}
        busy={actionBusy}
        onConfirm={() => {
          if (pendingConfirm) pendingConfirm.onConfirm();
        }}
        onCancel={() => {
          if (!actionBusy) setPendingConfirm(null);
        }}
      />
    </main>
  );
}
