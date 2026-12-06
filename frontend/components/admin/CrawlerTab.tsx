"use client";

import Link from "next/link";
import { Flame, Sparkles, RefreshCw, ExternalLink, Database, Clock } from "lucide-react";
import type { CrawlerCacheRow } from "./types";

interface CrawlerTabProps {
  caches: CrawlerCacheRow[];
  loading: boolean;
  actionBusy: boolean;
  onRunCrawler: (action: "crawl_rankings" | "sync_latest_movies") => void;
}

const PLATFORM_ACCENTS: Record<string, string> = {
  netflix: "bg-red-500",
  douban: "bg-emerald-500",
  yunhe: "bg-sky-500",
  kuyun: "bg-fuchsia-500",
  vieon: "bg-lime-500",
  fptplay: "bg-orange-500",
  iqiyi: "bg-teal-500",
};

export default function CrawlerTab({
  caches,
  loading,
  actionBusy,
  onRunCrawler,
}: CrawlerTabProps) {
  return (
    <div className="space-y-6">
      {/* Crawler Control Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <section className="rounded-3xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60 p-6 flex flex-col justify-between gap-4">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-1.5 rounded-full bg-amber-500/10 border border-amber-500/20 px-2.5 py-0.5 text-[11px] font-bold text-amber-600 dark:text-amber-400">
              <Flame className="h-3.5 w-3.5 fill-current" />
              <span>BXH Đa Nền Tảng</span>
            </div>
            <h3 className="text-base font-bold text-zinc-900 dark:text-zinc-100">
              Cào Bảng Xếp Hạng Thịnh Hành
            </h3>
            <p className="text-xs text-zinc-500 dark:text-zinc-400 leading-relaxed">
              Thu thập dữ liệu BXH mới nhất từ Netflix, Douban, Vân Hợp, Khốc Vân, VieON, FPT Play và iQIYI.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 pt-1">
            <button
              type="button"
              disabled={actionBusy}
              onClick={() => onRunCrawler("crawl_rankings")}
              className="inline-flex items-center gap-2 rounded-xl bg-violet-600 hover:bg-violet-500 text-white font-bold px-4 py-2.5 text-xs shadow-md shadow-violet-600/25 transition-all cursor-pointer disabled:opacity-50"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${actionBusy ? "animate-spin" : ""}`}
              />
              <span>Cào Mới Toàn Bộ BXH</span>
            </button>
            <Link
              href="/thinh-hanh"
              className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-800 hover:bg-zinc-100 dark:hover:bg-zinc-700 px-4 py-2.5 text-xs font-semibold text-zinc-700 dark:text-zinc-200 transition-colors"
            >
              <span>Mở Trang Thịnh Hành</span>
              <ExternalLink className="h-3.5 w-3.5" />
            </Link>
          </div>
        </section>

        <section className="rounded-3xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60 p-6 flex flex-col justify-between gap-4">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-1.5 rounded-full bg-violet-600/10 border border-violet-500/20 px-2.5 py-0.5 text-[11px] font-bold text-violet-600 dark:text-violet-400">
              <Sparkles className="h-3.5 w-3.5" />
              <span>Auto-Enrich</span>
            </div>
            <h3 className="text-base font-bold text-zinc-900 dark:text-zinc-100">
              Đồng Bộ & Làm Giàu Phim Mới Cập Nhật
            </h3>
            <p className="text-xs text-zinc-500 dark:text-zinc-400 leading-relaxed">
              Lấy danh sách phim mới nhất từ KKPhim, lưu thông tin chi tiết và tự động cào thông tin Diễn viên, IMDb, Douban.
            </p>
          </div>

          <div className="pt-1">
            <button
              type="button"
              disabled={actionBusy}
              onClick={() => onRunCrawler("sync_latest_movies")}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold px-4 py-2.5 text-xs shadow-md shadow-indigo-600/25 transition-all cursor-pointer disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              <span>Đồng Bộ & Cào Phim Mới Nhất</span>
            </button>
          </div>
        </section>
      </div>

      {/* Cached Platform Status Grid */}
      <section className="rounded-3xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60 p-5 sm:p-6 space-y-4">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
              <Database className="h-4 w-4 text-violet-600 dark:text-violet-400" />
              <span>Trạng Thái Cache BXH</span>
            </h3>
          </div>
        </div>

        {loading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5 animate-pulse">
            {Array.from({ length: 4 }).map((_, i) => (
              <div
                key={i}
                className="h-28 rounded-2xl bg-white dark:bg-zinc-900/80 border border-zinc-200/60 dark:border-zinc-800/60"
              />
            ))}
          </div>
        ) : caches.length === 0 ? (
          <div className="rounded-2xl bg-white dark:bg-zinc-900/70 border border-zinc-200/60 dark:border-zinc-800/60 py-12 text-center text-xs text-zinc-500">
            Chưa có dữ liệu BXH nào trong cache. Hãy bấm &quot;Cào Mới Toàn Bộ BXH&quot; để khởi tạo.
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
            {caches.map((c) => {
              const baseKey = c.platformId.split(":")[0].toLowerCase();
              const dotClass = PLATFORM_ACCENTS[baseKey] || "bg-violet-500";
              return (
                <div
                  key={c.platformId}
                  className="rounded-2xl bg-white dark:bg-zinc-900/80 border border-zinc-200/60 dark:border-zinc-800/60 p-4 space-y-2 shadow-sm"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider text-zinc-500 dark:text-zinc-400">
                      <span className={`h-2 w-2 rounded-full ${dotClass}`} />
                      {c.platformId}
                    </span>
                    <span className="rounded-full bg-emerald-500/10 px-2 py-0.5 text-[10px] font-bold text-emerald-600 dark:text-emerald-400 tabular-nums">
                      {c.itemCount} phim
                    </span>
                  </div>
                  <p className="text-sm font-bold text-zinc-900 dark:text-zinc-100 line-clamp-1">
                    {c.platformName}
                  </p>
                  {c.categoryLabel && (
                    <p className="text-[11px] text-zinc-500 dark:text-zinc-400 line-clamp-1">
                      {c.categoryLabel}
                    </p>
                  )}
                  <p className="text-[11px] text-zinc-400 flex items-center gap-1 pt-1 border-t border-zinc-100 dark:border-zinc-800/60 tabular-nums">
                    <Clock className="h-3 w-3 shrink-0" />
                    {new Date(c.updatedAt).toLocaleString("vi-VN")}
                  </p>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
