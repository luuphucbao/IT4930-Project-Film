"use client";

import { useTheme } from "next-themes";
import { useUserStore } from "@/hooks/useUserStore";
import type { AppSettings } from "@/types/movie";
import {
  Settings as SettingsIcon,
  Sun,
  Moon,
  Monitor,
  Volume2,
  Tv,
  Gauge,
  Layers,
  RotateCw,
  Sparkles,
} from "lucide-react";

export default function SettingsPage() {
  const { theme, setTheme } = useTheme();
  const { settings, updateSettings, mounted } = useUserStore();

  if (!mounted) return null;

  return (
    <main className="flex-1 pt-24 pb-16 px-4 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-3xl space-y-8">
        {/* Header */}
        <div className="border-b border-zinc-200/60 dark:border-zinc-800/60 pb-5">
          <h1 className="text-2xl sm:text-3xl font-extrabold text-zinc-900 dark:text-zinc-100 flex items-center gap-2.5">
            <SettingsIcon className="h-7 w-7 text-violet-500" />
            Cài Đặt Hệ Thống
          </h1>
          <p className="mt-1 text-xs sm:text-sm text-zinc-500">
            Tùy chỉnh giao diện, chế độ phát video và trải nghiệm xem phim của bạn
          </p>
        </div>

        {/* 1. Theme Configuration */}
        <section className="rounded-2xl bg-zinc-50 dark:bg-zinc-900/60 p-6 sm:p-8 border border-zinc-200/60 dark:border-zinc-800/60 space-y-4">
          <div>
            <h2 className="text-base font-bold text-zinc-900 dark:text-zinc-100">
              Giao Diện Ứng Dụng (Theme)
            </h2>
            <p className="text-xs text-zinc-500">
              Chọn chế độ hiển thị phù hợp với thị giác và môi trường ánh sáng của bạn.
            </p>
          </div>

          <div className="grid grid-cols-3 gap-3 pt-2">
            {/* Dark */}
            <button
              onClick={() => setTheme("dark")}
              className={`flex flex-col items-center justify-center p-4 rounded-2xl border transition-all text-center gap-2.5 ${
                theme === "dark"
                  ? "bg-violet-600/10 border-violet-600 text-violet-600 dark:text-violet-400 font-bold ring-2 ring-violet-500/20 shadow-md"
                  : "bg-white dark:bg-zinc-800/60 border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-400 hover:border-zinc-400"
              }`}
            >
              <Moon className="h-6 w-6" />
              <span className="text-xs">Chế độ tối (Dark)</span>
            </button>

            {/* Light */}
            <button
              onClick={() => setTheme("light")}
              className={`flex flex-col items-center justify-center p-4 rounded-2xl border transition-all text-center gap-2.5 ${
                theme === "light"
                  ? "bg-violet-600/10 border-violet-600 text-violet-600 dark:text-violet-400 font-bold ring-2 ring-violet-500/20 shadow-md"
                  : "bg-white dark:bg-zinc-800/60 border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-400 hover:border-zinc-400"
              }`}
            >
              <Sun className="h-6 w-6" />
              <span className="text-xs">Chế độ sáng (Light)</span>
            </button>

            {/* System */}
            <button
              onClick={() => setTheme("system")}
              className={`flex flex-col items-center justify-center p-4 rounded-2xl border transition-all text-center gap-2.5 ${
                theme === "system"
                  ? "bg-violet-600/10 border-violet-600 text-violet-600 dark:text-violet-400 font-bold ring-2 ring-violet-500/20 shadow-md"
                  : "bg-white dark:bg-zinc-800/60 border-zinc-200 dark:border-zinc-700 text-zinc-600 dark:text-zinc-400 hover:border-zinc-400"
              }`}
            >
              <Monitor className="h-6 w-6" />
              <span className="text-xs">Theo hệ thống (System)</span>
            </button>
          </div>
        </section>

        {/* 2. Video Playback Settings */}
        <section className="rounded-2xl bg-zinc-50 dark:bg-zinc-900/60 p-6 sm:p-8 border border-zinc-200/60 dark:border-zinc-800/60 space-y-6">
          <div>
            <h2 className="text-base font-bold text-zinc-900 dark:text-zinc-100">
              Trải Nghiệm Phát Video
            </h2>
            <p className="text-xs text-zinc-500">
              Thiết lập hành vi phát video tự động, tốc độ phát và máy chủ phát mặc định.
            </p>
          </div>

          <div className="space-y-4 divide-y divide-zinc-200/60 dark:divide-zinc-800/60">
            {/* Preferred Quality */}
            <div className="pt-4 first:pt-0 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-violet-600/10 text-violet-600">
                  <Tv className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="text-xs sm:text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                    Chất lượng phát ưu tiên
                  </h3>
                  <p className="text-[11px] text-zinc-500">
                    Tự động điều chỉnh theo tốc độ đường truyền hoặc chọn cố định.
                  </p>
                </div>
              </div>

              <select
                value={settings.preferredQuality}
                onChange={(e) =>
                  updateSettings({
                    preferredQuality: e.target.value as "auto" | "HD" | "FHD",
                  })
                }
                className="rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-800 px-3 py-1.5 text-xs text-zinc-900 dark:text-zinc-100 font-medium outline-none cursor-pointer"
              >
                <option value="auto">Tự động (Khuyên dùng)</option>
                <option value="HD">HD (720p)</option>
                <option value="FHD">Full HD (1080p)</option>
              </select>
            </div>

            {/* Default Playback Speed */}
            <div className="pt-4 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-500/10 text-indigo-600">
                  <Gauge className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="text-xs sm:text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                    Tốc độ phát mặc định
                  </h3>
                  <p className="text-[11px] text-zinc-500">
                    Tự động áp dụng tốc độ này mỗi khi bạn bắt đầu xem video.
                  </p>
                </div>
              </div>

              <select
                value={settings.playbackSpeed || 1}
                onChange={(e) =>
                  updateSettings({
                    playbackSpeed: parseFloat(e.target.value) || 1,
                  })
                }
                className="rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-800 px-3 py-1.5 text-xs text-zinc-900 dark:text-zinc-100 font-medium outline-none cursor-pointer"
              >
                <option value="0.5">0.5x</option>
                <option value="0.75">0.75x</option>
                <option value="1">1x (Mặc định)</option>
                <option value="1.25">1.25x</option>
                <option value="1.5">1.5x</option>
                <option value="1.75">1.75x</option>
                <option value="2">2x</option>
              </select>
            </div>

            {/* Default Playback Source */}
            <div className="pt-4 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-amber-500/10 text-amber-600">
                  <Layers className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="text-xs sm:text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                    Nguồn phát mặc định
                  </h3>
                  <p className="text-[11px] text-zinc-500">
                    Chọn nguồn phát ưu tiên khi bắt đầu xem phim. Bạn vẫn có thể đổi nguồn thủ công ngay trên trình phát.
                  </p>
                </div>
              </div>

              <select
                value={settings.preferredSource || "auto"}
                onChange={(e) =>
                  updateSettings({
                    preferredSource: e.target.value as AppSettings["preferredSource"],
                  })
                }
                className="rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-800 px-3 py-1.5 text-xs text-zinc-900 dark:text-zinc-100 font-medium outline-none cursor-pointer"
              >
                <option value="auto">Tự động</option>
                <option value="k20">K20</option>
                <option value="vsmov">VSMOV (Phụ đề)</option>
                <option value="phimhdcss">PhimHDCSS</option>
                <option value="chophim">ChoPhim</option>
                <option value="kkphim">KKPhim1</option>
                <option value="nguonc">NguonC</option>
              </select>
            </div>

            {/* Auto Switch Source On Error Toggle (Default: OFF) */}
            <div className="pt-4 flex items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-rose-500/10 text-rose-500">
                  <Sparkles className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="text-xs sm:text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                    Tự động chuyển nguồn khi lỗi
                  </h3>
                  <p className="text-[11px] text-zinc-500">
                    Mặc định tắt để giữ cố định nguồn phát bạn đang xem. Khi bật, trình phát sẽ tự chuyển sang nguồn khác nếu nguồn hiện tại không tải được.
                  </p>
                </div>
              </div>

              <button
                type="button"
                role="switch"
                aria-checked={Boolean(settings.autoSwitchSource)}
                onClick={() =>
                  updateSettings({ autoSwitchSource: !Boolean(settings.autoSwitchSource) })
                }
                className={`relative inline-flex h-6 w-11 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${
                  settings.autoSwitchSource ? "bg-violet-600" : "bg-zinc-300 dark:bg-zinc-700"
                }`}
              >
                <span
                  className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow ring-0 transition duration-200 ease-in-out ${
                    settings.autoSwitchSource ? "translate-x-5" : "translate-x-0"
                  }`}
                />
              </button>
            </div>

            {/* Skip Seconds */}
            <div className="pt-4 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-500/10 text-emerald-600">
                  <RotateCw className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="text-xs sm:text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                    Thời gian tua (phím J / L và double-tap)
                  </h3>
                  <p className="text-[11px] text-zinc-500">
                    Số giây tua tiến / lùi khi double-tap màn hình hoặc bấm phím J / L.
                  </p>
                </div>
              </div>

              <select
                value={settings.skipSeconds || 10}
                onChange={(e) =>
                  updateSettings({
                    skipSeconds: parseInt(e.target.value, 10) || 10,
                  })
                }
                className="rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-800 px-3 py-1.5 text-xs text-zinc-900 dark:text-zinc-100 font-medium outline-none cursor-pointer"
              >
                <option value="5">5 giây</option>
                <option value="10">10 giây (Mặc định)</option>
                <option value="15">15 giây</option>
                <option value="30">30 giây</option>
              </select>
            </div>

            {/* Sound Effects */}
            <div className="pt-4 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-500/10 text-sky-600">
                  <Volume2 className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="text-xs sm:text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                    Âm thanh giao diện
                  </h3>
                  <p className="text-[11px] text-zinc-500">
                    Phát hiệu ứng âm thanh nhẹ khi tương tác với các nút bấm.
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={() =>
                  updateSettings({ soundEnabled: !settings.soundEnabled })
                }
                className={`relative inline-flex h-6 w-11 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none ${
                  settings.soundEnabled ? "bg-violet-600" : "bg-zinc-300 dark:bg-zinc-700"
                }`}
              >
                <span
                  className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow ring-0 transition duration-200 ease-in-out ${
                    settings.soundEnabled ? "translate-x-5" : "translate-x-0"
                  }`}
                />
              </button>
            </div>
          </div>
        </section>
      </div>
    </main>
  );
}
