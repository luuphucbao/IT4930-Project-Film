"use client";

import Link from "next/link";
import {
  Activity,
  Film,
  Users,
  Heart,
  MessageSquare,
  Server,
  Clock,
  ArrowUpRight,
  Sparkles,
  Flame,
  Bell,
  CheckCircle2,
  AlertCircle,
  XCircle,
  Play,
} from "lucide-react";
import type { AdminStatsPayload, AdminTab } from "./types";

interface OverviewTabProps {
  stats: AdminStatsPayload | null;
  loading: boolean;
  onNavigateTab: (tab: AdminTab) => void;
}

function getInitials(name?: string | null, email?: string) {
  const source = (name || email || "U").trim();
  return source.charAt(0).toUpperCase();
}

export default function OverviewTab({
  stats,
  loading,
  onNavigateTab,
}: OverviewTabProps) {
  if (loading && !stats) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div
              key={i}
              className="h-28 rounded-2xl bg-zinc-100 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60"
            />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-8 h-80 rounded-3xl bg-zinc-100 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60" />
          <div className="lg:col-span-4 h-80 rounded-3xl bg-zinc-100 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60" />
        </div>
      </div>
    );
  }

  const counts = stats?.counts;
  const totalSaved = (counts?.favorites || 0) + (counts?.watchlist || 0);
  const favShare =
    totalSaved > 0 ? Math.round(((counts?.favorites || 0) / totalSaved) * 100) : 50;

  const summaryTiles = [
    {
      label: "Kho Phim Lưu Trữ",
      value: counts?.movies ?? 0,
      sub: `${(counts?.episodes ?? 0).toLocaleString("vi-VN")} tập phim đã lập chỉ mục`,
      icon: <Film className="h-4 w-4" />,
      tab: "movies" as AdminTab,
    },
    {
      label: "Thành Viên",
      value: counts?.users ?? 0,
      sub: `${(counts?.watchHistory ?? 0).toLocaleString("vi-VN")} lượt xem đã đồng bộ`,
      icon: <Users className="h-4 w-4" />,
      tab: "users" as AdminTab,
    },
    {
      label: "Lưu Trữ Cá Nhân",
      value: totalSaved,
      sub: `${(counts?.favorites ?? 0).toLocaleString("vi-VN")} yêu thích • ${(counts?.watchlist ?? 0).toLocaleString("vi-VN")} xem sau`,
      icon: <Heart className="h-4 w-4" />,
      tab: "users" as AdminTab,
    },
    {
      label: "Cộng Đồng & BXH",
      value: counts?.comments ?? 0,
      sub: `${counts?.cachedPlatforms ?? 0} BXH nền tảng • ${(counts?.notifications ?? 0).toLocaleString("vi-VN")} thông báo`,
      icon: <MessageSquare className="h-4 w-4" />,
      tab: "engagement" as AdminTab,
    },
  ];

  return (
    <div className="space-y-6">
      {/* 4 Focused Summary Tiles */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {summaryTiles.map((tile) => (
          <button
            key={tile.label}
            type="button"
            onClick={() => onNavigateTab(tile.tab)}
            className="group text-left rounded-2xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60 hover:border-violet-500/40 p-5 transition-all cursor-pointer shadow-sm hover:shadow-md"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-zinc-500 dark:text-zinc-400">
                {tile.label}
              </span>
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-violet-600/10 text-violet-600 dark:text-violet-400 group-hover:bg-violet-600 group-hover:text-white transition-colors">
                {tile.icon}
              </span>
            </div>
            <p className="mt-2.5 text-2xl sm:text-3xl font-extrabold tracking-tight text-zinc-900 dark:text-zinc-100 tabular-nums">
              {tile.value.toLocaleString("vi-VN")}
            </p>
            <p className="mt-1 text-[11px] text-zinc-500 dark:text-zinc-400 flex items-center justify-between gap-2">
              <span className="truncate">{tile.sub}</span>
              <ArrowUpRight className="h-3.5 w-3.5 shrink-0 opacity-0 group-hover:opacity-100 text-violet-500 transition-opacity" />
            </p>
          </button>
        ))}
      </div>

      {/* 12-Column Studio Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left 8 Cols: Recent Watch Activity + Engagement Ratio */}
        <div className="lg:col-span-8 space-y-6">
          <section className="rounded-3xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60 p-5 sm:p-6 space-y-4">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
                  <Activity className="h-4 w-4 text-violet-600 dark:text-violet-400" />
                  <span>Hoạt Động Xem Phim Gần Đây</span>
                </h2>
                <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5">
                  Lịch sử xem mới nhất được đồng bộ từ tài khoản người dùng
                </p>
              </div>
              <span className="rounded-full bg-violet-600/10 px-2.5 py-1 text-[11px] font-semibold text-violet-600 dark:text-violet-400">
                {(stats?.recentActivity ?? []).length} lượt gần nhất
              </span>
            </div>

            {(stats?.recentActivity ?? []).length === 0 ? (
              <div className="rounded-2xl bg-white dark:bg-zinc-900/70 border border-zinc-200/60 dark:border-zinc-800/60 py-12 text-center text-xs text-zinc-500">
                Chưa có hoạt động xem phim nào được ghi nhận.
              </div>
            ) : (
              <div className="overflow-x-auto rounded-2xl bg-white dark:bg-zinc-900/80 border border-zinc-200/60 dark:border-zinc-800/60">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-zinc-200/70 dark:border-zinc-800/80 text-zinc-500 dark:text-zinc-400">
                      <th className="py-3 px-4 font-semibold">Người xem</th>
                      <th className="py-3 px-4 font-semibold">Bộ phim</th>
                      <th className="py-3 px-4 font-semibold">Tập đang xem</th>
                      <th className="py-3 px-4 font-semibold text-right">Thời gian</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/60">
                    {(stats?.recentActivity ?? []).map((act) => (
                      <tr
                        key={act.id}
                        className="hover:bg-zinc-50 dark:hover:bg-zinc-800/40 transition-colors"
                      >
                        <td className="py-3 px-4">
                          <div className="flex items-center gap-2.5">
                            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-gradient-to-tr from-violet-600 to-indigo-600 text-[11px] font-bold text-white">
                              {getInitials(act.username, act.email)}
                            </span>
                            <span className="font-semibold text-zinc-800 dark:text-zinc-200 truncate max-w-[160px]">
                              {act.username || act.email}
                            </span>
                          </div>
                        </td>
                        <td className="py-3 px-4">
                          <Link
                            href={`/phim/${act.movie_slug}`}
                            className="inline-flex items-center gap-1.5 font-semibold text-violet-600 dark:text-violet-400 hover:underline"
                          >
                            <Play className="h-3 w-3 fill-current shrink-0" />
                            <span className="line-clamp-1">
                              {act.movie_name || act.movie_slug}
                            </span>
                          </Link>
                        </td>
                        <td className="py-3 px-4">
                          <span className="inline-flex items-center rounded-md bg-zinc-100 dark:bg-zinc-800 px-2 py-0.5 text-[11px] font-medium text-zinc-700 dark:text-zinc-300">
                            {act.episode_name || act.episode_slug || "Full"}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-right text-[11px] text-zinc-500 dark:text-zinc-400 whitespace-nowrap tabular-nums">
                          <span className="inline-flex items-center gap-1">
                            <Clock className="h-3 w-3 opacity-60" />
                            {new Date(act.watched_at).toLocaleString("vi-VN", {
                              day: "2-digit",
                              month: "2-digit",
                              hour: "2-digit",
                              minute: "2-digit",
                            })}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* Catalog & Engagement Breakdown */}
          {counts && (
            <section className="rounded-3xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60 p-5 sm:p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
                  Cơ Cấu Lưu Trữ & Tương Tác Khán Giả
                </h3>
                <span className="text-xs text-zinc-500 dark:text-zinc-400 tabular-nums">
                  Trung bình{" "}
                  <strong className="text-zinc-800 dark:text-zinc-200">
                    {counts.movies > 0
                      ? (counts.episodes / counts.movies).toFixed(1)
                      : "0"}
                  </strong>{" "}
                  tập / phim
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="rounded-2xl bg-white dark:bg-zinc-900/80 border border-zinc-200/60 dark:border-zinc-800/60 p-4 space-y-2.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-zinc-700 dark:text-zinc-300">
                      Yêu thích vs Xem sau
                    </span>
                    <span className="text-zinc-500 tabular-nums">
                      {favShare}% / {100 - favShare}%
                    </span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800 flex">
                    <div
                      className="h-full bg-violet-600 transition-all duration-500"
                      style={{ width: `${favShare}%` }}
                    />
                    <div
                      className="h-full bg-indigo-400 transition-all duration-500"
                      style={{ width: `${100 - favShare}%` }}
                    />
                  </div>
                  <div className="flex items-center justify-between text-[11px] text-zinc-500">
                    <span className="flex items-center gap-1.5">
                      <span className="h-2 w-2 rounded-full bg-violet-600" />
                      Yêu thích ({counts.favorites.toLocaleString("vi-VN")})
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="h-2 w-2 rounded-full bg-indigo-400" />
                      Xem sau ({counts.watchlist.toLocaleString("vi-VN")})
                    </span>
                  </div>
                </div>

                <div className="rounded-2xl bg-white dark:bg-zinc-900/80 border border-zinc-200/60 dark:border-zinc-800/60 p-4 flex items-center justify-between gap-4">
                  <div>
                    <p className="text-xs font-semibold text-zinc-700 dark:text-zinc-300">
                      Thông báo đã phát
                    </p>
                    <p className="mt-1 text-xl font-extrabold text-zinc-900 dark:text-zinc-100 tabular-nums">
                      {counts.notifications.toLocaleString("vi-VN")}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => onNavigateTab("engagement")}
                    className="rounded-xl bg-violet-600/10 hover:bg-violet-600 text-violet-600 dark:text-violet-400 hover:text-white px-3.5 py-2 text-xs font-bold transition-colors cursor-pointer shrink-0"
                  >
                    Phát thông báo
                  </button>
                </div>
              </div>
            </section>
          )}
        </div>

        {/* Right 4 Cols: Infrastructure Telemetry & Quick Studio Actions */}
        <div className="lg:col-span-4 space-y-6">
          <section className="rounded-3xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60 p-5 sm:p-6 space-y-4">
            <div>
              <h2 className="text-base font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
                <Server className="h-4 w-4 text-emerald-500" />
                <span>Nguồn Dữ Liệu</span>
              </h2>
            </div>

            <div className="space-y-3">
              {(stats?.health ?? []).map((h) => {
                const isOnline = h.status === "online";
                const isDegraded = h.status === "degraded";
                const latencyPercent = Math.min(
                  100,
                  Math.max(8, Math.round((h.latencyMs / 1500) * 100))
                );

                return (
                  <div
                    key={h.name}
                    className="rounded-2xl bg-white dark:bg-zinc-900/80 border border-zinc-200/60 dark:border-zinc-800/60 p-3.5 space-y-2"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 min-w-0">
                        {isOnline ? (
                          <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                        ) : isDegraded ? (
                          <AlertCircle className="h-4 w-4 text-amber-500 shrink-0" />
                        ) : (
                          <XCircle className="h-4 w-4 text-rose-500 shrink-0" />
                        )}
                        <span className="text-xs font-bold text-zinc-900 dark:text-zinc-100 truncate">
                          {h.name}
                        </span>
                      </div>
                      <span className="text-[11px] font-mono font-semibold text-zinc-500 dark:text-zinc-400 shrink-0 tabular-nums">
                        {h.latencyMs}ms
                      </span>
                    </div>

                    <div className="h-1.5 w-full rounded-full bg-zinc-100 dark:bg-zinc-800 overflow-hidden">
                      <div
                        className={`h-full rounded-full transition-all duration-500 ${
                          isOnline
                            ? "bg-emerald-500"
                            : isDegraded
                              ? "bg-amber-500"
                              : "bg-rose-500"
                        }`}
                        style={{ width: `${latencyPercent}%` }}
                      />
                    </div>

                    <div className="flex items-center justify-between text-[11px] text-zinc-500 dark:text-zinc-400">
                      <span>{h.detail}</span>
                      <span
                        className={`font-semibold uppercase ${
                          isOnline
                            ? "text-emerald-600 dark:text-emerald-400"
                            : isDegraded
                              ? "text-amber-600 dark:text-amber-400"
                              : "text-rose-600 dark:text-rose-400"
                        }`}
                      >
                        {h.status}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          {/* Quick Studio Actions */}
          <section className="rounded-3xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60 p-5 sm:p-6 space-y-3">
            <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100">
              Thao Tác Nhanh
            </h3>
            <div className="space-y-2">
              <button
                type="button"
                onClick={() => onNavigateTab("movies")}
                className="w-full flex items-center justify-between rounded-xl bg-white dark:bg-zinc-900/80 border border-zinc-200/70 dark:border-zinc-800 hover:border-violet-500/40 px-3.5 py-2.5 text-xs font-semibold text-zinc-800 dark:text-zinc-200 transition-colors cursor-pointer"
              >
                <span className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-violet-500" />
                  Cào & làm giàu thông tin phim
                </span>
                <ArrowUpRight className="h-3.5 w-3.5 text-zinc-400" />
              </button>

              <button
                type="button"
                onClick={() => onNavigateTab("crawler")}
                className="w-full flex items-center justify-between rounded-xl bg-white dark:bg-zinc-900/80 border border-zinc-200/70 dark:border-zinc-800 hover:border-violet-500/40 px-3.5 py-2.5 text-xs font-semibold text-zinc-800 dark:text-zinc-200 transition-colors cursor-pointer"
              >
                <span className="flex items-center gap-2">
                  <Flame className="h-4 w-4 text-amber-500" />
                  Cập nhật BXH Đa Nền Tảng
                </span>
                <ArrowUpRight className="h-3.5 w-3.5 text-zinc-400" />
              </button>

              <button
                type="button"
                onClick={() => onNavigateTab("engagement")}
                className="w-full flex items-center justify-between rounded-xl bg-white dark:bg-zinc-900/80 border border-zinc-200/70 dark:border-zinc-800 hover:border-violet-500/40 px-3.5 py-2.5 text-xs font-semibold text-zinc-800 dark:text-zinc-200 transition-colors cursor-pointer"
              >
                <span className="flex items-center gap-2">
                  <Bell className="h-4 w-4 text-indigo-500" />
                  Phát thông báo toàn hệ thống
                </span>
                <ArrowUpRight className="h-3.5 w-3.5 text-zinc-400" />
              </button>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
