"use client";

import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { BarChart3 } from "lucide-react";
import { useUserStore } from "@/hooks/useUserStore";
import AspectRadarSvg from "./AspectRadarSvg";
import type { CinemaDnaResponse } from "@/types/intelligence";

export default function UserTasteProfileCard() {
  const { history, favorites, mounted } = useUserStore();

  const items = useMemo(() => {
    if (!mounted) return [];
    const merged = [
      ...(history || []).slice(0, 15).map((h) => ({
        slug: h.slug,
        title: h.name,
        original_title: h.original_name,
      })),
      ...(favorites || []).slice(0, 15).map((f) => ({
        slug: f.slug,
        title: f.name,
        original_title: f.original_name,
      })),
    ];
    const seen = new Set<string>();
    return merged.filter((m) => {
      if (seen.has(m.slug)) return false;
      seen.add(m.slug);
      return true;
    });
  }, [mounted, history, favorites]);

  const { data, isLoading } = useQuery({
    queryKey: ["user-taste-profile", items.map((i) => i.slug).join("|")],
    enabled: mounted && items.length > 0,
    queryFn: async () => {
      const res = await fetch("/api/intelligence/cinema-dna", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ items }),
      });
      if (!res.ok) return null;
      return (await res.json()) as CinemaDnaResponse;
    },
    staleTime: 10 * 60 * 1000,
  });

  if (!mounted || items.length === 0) {
    return null;
  }

  return (
    <section className="rounded-3xl bg-white dark:bg-zinc-900/70 border border-zinc-200/70 dark:border-zinc-800/70 p-6 sm:p-7 space-y-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base sm:text-lg font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
            <BarChart3 className="h-5 w-5 text-violet-500" />
            <span>Gu Xem Phim Của Bạn</span>
          </h2>
          <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5">
            {isLoading
              ? "Đang tổng hợp từ lịch sử xem và phim yêu thích..."
              : data?.summary || "Tổng hợp theo 5 khía cạnh nội dung và cảm xúc"}
          </p>
        </div>
        {data && data.matched_count > 0 && (
          <span className="rounded-full bg-violet-500/10 text-violet-600 dark:text-violet-400 px-3 py-1 text-xs font-semibold">
            {data.matched_count} phim đối soát
          </span>
        )}
      </div>

      {data && data.matched_count > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-center">
          <div className="flex justify-center">
            <AspectRadarSvg aspects={data.aspects} size={235} />
          </div>

          <div className="space-y-4">
            {data.favorite_genres.length > 0 && (
              <div className="space-y-2">
                <div className="text-xs font-bold uppercase tracking-wider text-zinc-500">
                  Thể loại xem nhiều
                </div>
                <div className="flex flex-wrap gap-2">
                  {data.favorite_genres.map((g) => (
                    <span
                      key={g.genre}
                      className="rounded-xl bg-zinc-100 dark:bg-zinc-800 px-3 py-1.5 text-xs font-semibold text-zinc-800 dark:text-zinc-200"
                    >
                      {g.genre} ({g.count})
                    </span>
                  ))}
                </div>
              </div>
            )}

            {data.top_tags.length > 0 && (
              <div className="space-y-2">
                <div className="text-xs font-bold uppercase tracking-wider text-zinc-500">
                  Từ khóa sắc thái quen thuộc
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {data.top_tags.map((t) => (
                    <span
                      key={t.tag}
                      className="rounded-full border border-zinc-200 dark:border-zinc-700 bg-zinc-50 dark:bg-zinc-950/60 px-2.5 py-0.5 text-[11px] font-medium text-zinc-700 dark:text-zinc-300"
                    >
                      {t.tag}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
