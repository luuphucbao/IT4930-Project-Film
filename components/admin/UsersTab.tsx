"use client";

import {
  Users,
  Search,
  ShieldCheck,
  Lock,
  Unlock,
  History,
  Heart,
  Bookmark,
  MessageSquare,
} from "lucide-react";
import type { AdminUserRow } from "./types";

interface UsersTabProps {
  users: AdminUserRow[];
  loading: boolean;
  userSearch: string;
  onSearchChange: (val: string) => void;
  onSearchSubmit: () => void;
  onToggleStatus: (user: AdminUserRow) => void;
}

export default function UsersTab({
  users,
  loading,
  userSearch,
  onSearchChange,
  onSearchSubmit,
  onToggleStatus,
}: UsersTabProps) {
  return (
    <section className="rounded-3xl bg-zinc-50 dark:bg-zinc-900/60 border border-zinc-200/60 dark:border-zinc-800/60 p-5 sm:p-6 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-zinc-900 dark:text-zinc-100 flex items-center gap-2">
            <Users className="h-4 w-4 text-violet-600 dark:text-violet-400" />
            <span>Quản Lý Tài Khoản Người Dùng ({users.length})</span>
          </h2>
          <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5">
            Theo dõi vai trò, lịch sử tương tác và trạng thái truy cập tài khoản
          </p>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            onSearchSubmit();
          }}
          className="flex items-center gap-2"
        >
          <div className="relative flex-1 sm:w-64">
            <Search className="h-3.5 w-3.5 text-zinc-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={userSearch}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Tìm email hoặc tên người dùng..."
              className="w-full rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-900 pl-8 pr-3 py-2 text-xs text-zinc-900 dark:text-zinc-100 outline-none focus:ring-2 focus:ring-violet-500/30 focus:border-violet-500"
            />
          </div>
          <button
            type="submit"
            className="rounded-xl bg-violet-600 hover:bg-violet-500 text-white px-4 py-2 text-xs font-bold shadow-sm transition-colors cursor-pointer"
          >
            Tìm
          </button>
        </form>
      </div>

      {loading ? (
        <div className="space-y-2.5 animate-pulse">
          {Array.from({ length: 5 }).map((_, i) => (
            <div
              key={i}
              className="h-16 rounded-2xl bg-white dark:bg-zinc-900/80 border border-zinc-200/60 dark:border-zinc-800/60"
            />
          ))}
        </div>
      ) : users.length === 0 ? (
        <div className="rounded-2xl bg-white dark:bg-zinc-900/70 border border-zinc-200/60 dark:border-zinc-800/60 py-14 text-center space-y-2">
          <Users className="h-8 w-8 mx-auto text-zinc-400 opacity-40" />
          <p className="text-xs font-semibold text-zinc-600 dark:text-zinc-300">
            Không tìm thấy người dùng phù hợp
          </p>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-2xl bg-white dark:bg-zinc-900/80 border border-zinc-200/60 dark:border-zinc-800/60">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-zinc-200/70 dark:border-zinc-800/80 text-zinc-500 dark:text-zinc-400">
                <th className="py-3 px-4 font-semibold">Tài khoản</th>
                <th className="py-3 px-4 font-semibold">Vai trò</th>
                <th className="py-3 px-4 font-semibold">Hoạt động</th>
                <th className="py-3 px-4 font-semibold">Trạng thái</th>
                <th className="py-3 px-4 font-semibold text-right">Hành động</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/60">
              {users.map((u) => {
                const isAdminRow = u.role === "admin";
                const initial = (u.username || u.email || "U").charAt(0).toUpperCase();

                return (
                  <tr
                    key={u.id}
                    className="hover:bg-zinc-50/90 dark:hover:bg-zinc-800/40 transition-colors"
                  >
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-3">
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-tr from-violet-600 to-indigo-600 text-xs font-black text-white shadow-sm">
                          {u.avatar_url ? (
                            <img
                              src={u.avatar_url}
                              alt={u.username || u.email}
                              className="h-full w-full rounded-xl object-cover"
                            />
                          ) : (
                            initial
                          )}
                        </div>
                        <div className="min-w-0">
                          <p className="font-bold text-zinc-900 dark:text-zinc-100 truncate">
                            {u.username || "Chưa đặt username"}
                          </p>
                          <p className="text-[11px] text-zinc-500 dark:text-zinc-400 truncate">
                            {u.email} • Tham gia{" "}
                            {new Date(u.created_at).toLocaleDateString("vi-VN")}
                          </p>
                        </div>
                      </div>
                    </td>

                    <td className="py-3 px-4 whitespace-nowrap">
                      {isAdminRow ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-violet-600/15 border border-violet-500/30 px-2.5 py-0.5 text-[10px] font-extrabold text-violet-600 dark:text-violet-400">
                          <ShieldCheck className="h-3 w-3" />
                          ADMIN
                        </span>
                      ) : u.role === "moderator" ? (
                        <span className="inline-flex items-center rounded-full bg-indigo-500/15 px-2.5 py-0.5 text-[10px] font-bold text-indigo-600 dark:text-indigo-400">
                          Điều hành viên
                        </span>
                      ) : (
                        <span className="inline-flex items-center rounded-full bg-zinc-100 dark:bg-zinc-800 px-2.5 py-0.5 text-[10px] font-semibold text-zinc-600 dark:text-zinc-400">
                          Thành viên
                        </span>
                      )}
                    </td>

                    <td className="py-3 px-4 whitespace-nowrap">
                      <div className="flex items-center gap-3 text-[11px] text-zinc-600 dark:text-zinc-400 tabular-nums">
                        <span
                          className="inline-flex items-center gap-1"
                          title="Lịch sử xem"
                        >
                          <History className="h-3 w-3 text-blue-500" />
                          <b className="text-zinc-800 dark:text-zinc-200">
                            {u.historyCount}
                          </b>
                        </span>
                        <span
                          className="inline-flex items-center gap-1"
                          title="Yêu thích"
                        >
                          <Heart className="h-3 w-3 text-rose-500" />
                          <b className="text-zinc-800 dark:text-zinc-200">
                            {u.favoritesCount}
                          </b>
                        </span>
                        <span
                          className="inline-flex items-center gap-1"
                          title="Xem sau"
                        >
                          <Bookmark className="h-3 w-3 text-amber-500" />
                          <b className="text-zinc-800 dark:text-zinc-200">
                            {u.watchlistCount}
                          </b>
                        </span>
                        <span
                          className="inline-flex items-center gap-1"
                          title="Bình luận"
                        >
                          <MessageSquare className="h-3 w-3 text-violet-500" />
                          <b className="text-zinc-800 dark:text-zinc-200">
                            {u.commentsCount}
                          </b>
                        </span>
                      </div>
                    </td>

                    <td className="py-3 px-4 whitespace-nowrap">
                      <span
                        className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                          u.status === "active"
                            ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                            : "bg-rose-500/15 text-rose-600 dark:text-rose-400"
                        }`}
                      >
                        {u.status === "active" ? "Đang hoạt động" : "Đã khóa"}
                      </span>
                    </td>

                    <td className="py-3 px-4 text-right whitespace-nowrap">
                      {!isAdminRow && (
                        <button
                          type="button"
                          onClick={() => onToggleStatus(u)}
                          className={`inline-flex items-center gap-1 rounded-xl px-3 py-1.5 text-[11px] font-bold transition-colors cursor-pointer ${
                            u.status === "active"
                              ? "bg-rose-500/10 text-rose-600 dark:text-rose-400 hover:bg-rose-600 hover:text-white"
                              : "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 hover:bg-emerald-600 hover:text-white"
                          }`}
                        >
                          {u.status === "active" ? (
                            <>
                              <Lock className="h-3 w-3" />
                              <span>Khóa</span>
                            </>
                          ) : (
                            <>
                              <Unlock className="h-3 w-3" />
                              <span>Mở khóa</span>
                            </>
                          )}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
