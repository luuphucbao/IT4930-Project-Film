"use client";

import { useState } from "react";
import Link from "next/link";
import {
  Award,
  BarChart2,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Layers,
} from "lucide-react";
import AspectRadarSvg from "./AspectRadarSvg";
import type { MovieIntelligenceResponse } from "@/types/intelligence";

interface MovieExpectationWidgetProps {
  intelligence: MovieIntelligenceResponse | null | undefined;
  watchedSlugs?: Set<string>;
  currentSlug: string;
}

export function SidebarExpectationCard({
  intelligence,
}: {
  intelligence: MovieIntelligenceResponse | null | undefined;
}) {
  const [expanded, setExpanded] = useState(false);

  if (!intelligence?.matched || !intelligence.sentiment_prestige) {
    return null;
  }

  const sp = intelligence.sentiment_prestige;

  return (
    <div className="rounded-2xl bg-zinc-50 dark:bg-zinc-900/60 p-5 border border-zinc-200/60 dark:border-zinc-800/60 space-y-3.5">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
          <BarChart2 className="h-4 w-4 text-violet-500" />
          <span>Cảm Nhận &amp; Đánh Giá</span>
        </h3>
        {sp.oscar_wins > 0 && (
          <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 text-amber-600 dark:text-amber-300 border border-amber-500/30 px-2 py-0.5 text-[10px] font-bold">
            <Award className="h-3 w-3" />
            {sp.oscar_wins} giải
          </span>
        )}
      </div>

      {/* Concise 1-line expectation summary */}
      <p className="text-xs text-zinc-600 dark:text-zinc-300 leading-relaxed bg-white dark:bg-zinc-950/60 rounded-xl px-3 py-2.5 border border-zinc-200/60 dark:border-zinc-800/60">
        {sp.expectation_summary}
      </p>

      {/* Paradox badge (Audience vs Critics) */}
      {sp.paradox_badge && (
        <div className="rounded-xl bg-amber-500/10 border border-amber-500/25 px-3 py-2 text-[11px] text-amber-700 dark:text-amber-300">
          <div className="font-bold">{sp.paradox_badge}</div>
          {sp.paradox_detail && (
            <div className="mt-0.5 opacity-90">{sp.paradox_detail}</div>
          )}
        </div>
      )}

      {/* Expandable 5-axis radar + Metascore/CPI + Community Tags */}
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        className="w-full flex items-center justify-between text-xs font-semibold text-violet-600 dark:text-violet-400 hover:underline pt-1 cursor-pointer"
      >
        <span>{expanded ? "Thu gọn biểu đồ & nhãn" : "Xem biểu đồ 5 khía cạnh & nhãn"}</span>
        {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
      </button>

      {expanded && (
        <div className="space-y-4 pt-2 border-t border-zinc-200/60 dark:border-zinc-800/60">
          <AspectRadarSvg aspects={sp.aspects} size={220} />

          {/* IMDb vs Metascore vs CPI */}
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="rounded-xl bg-white dark:bg-zinc-950/60 p-2 border border-zinc-200/60 dark:border-zinc-800">
              <div className="text-[10px] text-zinc-500">Đại chúng</div>
              <div className="text-xs font-bold text-zinc-900 dark:text-zinc-100 mt-0.5">
                {sp.imdb_scaled.toFixed(0)}/100
              </div>
            </div>
            <div className="rounded-xl bg-white dark:bg-zinc-950/60 p-2 border border-zinc-200/60 dark:border-zinc-800">
              <div className="text-[10px] text-zinc-500">Metascore</div>
              <div className="text-xs font-bold text-amber-600 dark:text-amber-400 mt-0.5">
                {sp.metascore_available && sp.metascore !== null
                  ? `${Math.round(sp.metascore)}/100`
                  : "N/A"}
              </div>
            </div>
            <div className="rounded-xl bg-white dark:bg-zinc-950/60 p-2 border border-zinc-200/60 dark:border-zinc-800">
              <div className="text-[10px] text-zinc-500">Uy tín CPI</div>
              <div className="text-xs font-bold text-emerald-600 dark:text-emerald-400 mt-0.5">
                {sp.cpi_score !== null ? `${sp.cpi_score.toFixed(0)}/100` : "N/A"}
              </div>
            </div>
          </div>

          {/* Community Tags */}
          {sp.top_tags.length > 0 && (
            <div className="space-y-1.5">
              <div className="text-[11px] font-semibold text-zinc-500">
                Nhãn cộng đồng nổi bật:
              </div>
              <div className="flex flex-wrap gap-1.5">
                {sp.top_tags.slice(0, 8).map((t) => {
                  const tone =
                    t.sentiment === "Positive"
                      ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/25"
                      : t.sentiment === "Negative"
                      ? "bg-rose-500/10 text-rose-700 dark:text-rose-300 border-rose-500/25"
                      : "bg-zinc-100 dark:bg-zinc-800 text-zinc-700 dark:text-zinc-300 border-zinc-200 dark:border-zinc-700";
                  return (
                    <span
                      key={t.tag}
                      className={`inline-block rounded-full border px-2.5 py-0.5 text-[10px] font-medium ${tone}`}
                    >
                      {t.tag}
                    </span>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      )}

    </div>
  );
}

export function FranchiseRoadmapBanner({
  intelligence,
  watchedSlugs,
  currentSlug,
}: MovieExpectationWidgetProps) {
  const fran = intelligence?.franchise;
  if (!fran?.found || !fran.installments || fran.installments.length < 2) {
    return null;
  }

  return (
    <section className="rounded-2xl bg-zinc-50 dark:bg-zinc-900/60 p-5 border border-zinc-200/60 dark:border-zinc-800/60 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
          <Layers className="h-4 w-4 text-violet-500" />
          <span>Vũ Trụ Điện Ảnh: {fran.franchise_name}</span>
        </h3>
        {fran.regime && (
          <span className="text-[11px] text-zinc-500 dark:text-zinc-400">
            {fran.regime}
          </span>
        )}
      </div>

      <div className="flex gap-2.5 overflow-x-auto pb-1 scrollbar-none">
        {fran.installments.map((inst, idx) => {
          const isCurrent =
            inst.playable_slug && inst.playable_slug === currentSlug;
          const isWatched =
            inst.playable_slug && watchedSlugs?.has(inst.playable_slug);
          const href = inst.playable_slug
            ? `/phim/${inst.playable_slug}`
            : `/tim-kiem?q=${encodeURIComponent(inst.title)}`;

          return (
            <Link
              key={`${inst.title}-${idx}`}
              href={href}
              className={`flex-shrink-0 rounded-xl px-3.5 py-2 border text-xs transition-all ${
                isCurrent
                  ? "bg-violet-600 text-white border-violet-500 shadow-md shadow-violet-600/20"
                  : "bg-white dark:bg-zinc-950/70 text-zinc-800 dark:text-zinc-200 border-zinc-200/70 dark:border-zinc-800 hover:border-violet-500/50"
              }`}
            >
              <div className="flex items-center gap-1.5 font-bold">
                <span>Phần {inst.installment_number || idx + 1}</span>
                {isWatched && !isCurrent && (
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                )}
              </div>
              <div className="max-w-[160px] truncate text-[11px] opacity-85 mt-0.5">
                {inst.title} {inst.release_year ? `(${inst.release_year})` : ""}
              </div>
            </Link>
          );
        })}
      </div>
    </section>
  );
}
