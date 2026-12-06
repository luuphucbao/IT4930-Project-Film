"use client";

import React from "react";
import type { AspectScore } from "@/types/intelligence";

interface AspectRadarSvgProps {
  aspects: AspectScore[];
  size?: number;
}

const SHORT_AXIS_LABELS: Record<string, string> = {
  "Kịch bản & Chiều sâu": "Kịch bản",
  "Kỹ xảo & Hình ảnh": "Kỹ xảo",
  "Diễn xuất & Đạo diễn": "Diễn xuất",
  "Âm nhạc & Không khí": "Âm nhạc",
  "Tính Giải trí": "Giải trí",
};

export default function AspectRadarSvg({ aspects, size = 240 }: AspectRadarSvgProps) {
  if (!aspects || aspects.length < 3) return null;

  const cx = size / 2;
  const cy = size / 2;
  const radius = size * 0.31;
  const n = aspects.length;

  const pointAt = (index: number, pct: number) => {
    const angle = -Math.PI / 2 + (index * 2 * Math.PI) / n;
    const r = radius * (Math.max(0, Math.min(100, pct)) / 100);
    return {
      x: cx + r * Math.cos(angle),
      y: cy + r * Math.sin(angle),
    };
  };

  const polygonPoints = (vals: number[]) =>
    vals
      .map((v, i) => {
        const pt = pointAt(i, v);
        return `${pt.x.toFixed(1)},${pt.y.toFixed(1)}`;
      })
      .join(" ");

  const rings = [25, 50, 75, 100];
  const movieVals = aspects.map((a) => a.score);
  const baseVals = aspects.map((a) => a.baseline);

  return (
    <div className="flex flex-col items-center">
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${size} ${size}`}
        className="overflow-visible select-none"
        role="img"
        aria-label="Biểu đồ 5 khía cạnh đánh giá phim"
      >
        {/* Concentric grid rings */}
        {rings.map((ring) => (
          <polygon
            key={ring}
            points={polygonPoints(Array(n).fill(ring))}
            fill="none"
            className="stroke-zinc-200 dark:stroke-zinc-800"
            strokeWidth={ring === 100 ? 1.2 : 0.8}
          />
        ))}

        {/* Radial axes */}
        {aspects.map((a, i) => {
          const end = pointAt(i, 100);
          const labelPt = pointAt(i, 124);
          const shortName = SHORT_AXIS_LABELS[a.axis] || a.axis;
          return (
            <g key={a.axis}>
              <line
                x1={cx}
                y1={cy}
                x2={end.x}
                y2={end.y}
                className="stroke-zinc-200 dark:stroke-zinc-800"
                strokeWidth={0.9}
              />
              <text
                x={labelPt.x}
                y={labelPt.y}
                textAnchor="middle"
                dominantBaseline="middle"
                className="fill-zinc-600 dark:fill-zinc-300 text-[10px] font-semibold"
              >
                {shortName}
              </text>
              <text
                x={labelPt.x}
                y={labelPt.y + 11}
                textAnchor="middle"
                dominantBaseline="middle"
                className="fill-violet-600 dark:fill-violet-400 text-[9px] font-bold"
              >
                {Math.round(a.score)}
              </text>
            </g>
          );
        })}

        {/* Baseline polygon */}
        <polygon
          points={polygonPoints(baseVals)}
          fill="none"
          className="stroke-zinc-400/70 dark:stroke-zinc-500/70"
          strokeWidth={1.2}
          strokeDasharray="3 3"
        />

        {/* Movie / User profile polygon */}
        <polygon
          points={polygonPoints(movieVals)}
          className="fill-violet-500/20 stroke-violet-600 dark:stroke-violet-400"
          strokeWidth={2}
        />

        {/* Vertex dots */}
        {movieVals.map((v, i) => {
          const pt = pointAt(i, v);
          return (
            <circle
              key={i}
              cx={pt.x}
              cy={pt.y}
              r={3}
              className="fill-violet-600 dark:fill-violet-400 stroke-white dark:stroke-zinc-950"
              strokeWidth={1.2}
            />
          );
        })}
      </svg>

      <div className="mt-1 flex items-center gap-4 text-[10px] text-zinc-500">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-2 w-2 rounded-full bg-violet-600 dark:bg-violet-400" />
          Hồ sơ hiện tại
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block w-3 border-t border-dashed border-zinc-400" />
          Trung bình chung
        </span>
      </div>
    </div>
  );
}
