"use client";

import { useSyncExternalStore, useCallback, useEffect } from "react";
import {
  favoritesStore,
  watchlistStore,
  historyStore,
  authStore,
  notificationStore,
  settingsStore,
} from "@/services/userStore";
import { userSyncManager } from "@/services/userSyncManager";
import type {
  AppSettings,
  Movie,
  MovieDetail,
  FavoriteMovie,
  WatchlistItem,
} from "@/types/movie";

// Version counter for external store
let version = 0;
const listeners = new Set<() => void>();

function notify() {
  version++;
  listeners.forEach((listener) => listener());
}

if (typeof window !== "undefined") {
  window.addEventListener("mycine_storage_update", notify);
  window.addEventListener("storage", notify);
}

function subscribe(callback: () => void) {
  listeners.add(callback);
  return () => {
    listeners.delete(callback);
  };
}

const emptySubscribe = () => () => {};

// Singleton guard so mounting 200 MovieCards does not invoke userSyncManager.sync() 200 times
let lastSyncedUserEmail: string | null = null;
let lastSyncTimestamp = 0;

export function useUserStore() {
  // Subscribe to version changes in store
  useSyncExternalStore(subscribe, () => version, () => 0);

  // Safe client-mounted check without setState in effect
  const mounted = useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false
  );

  const favorites = mounted ? favoritesStore.getAll() : [];
  const watchlist = mounted ? watchlistStore.getAll() : [];
  const history = mounted ? historyStore.getAll() : [];
  const user = mounted ? authStore.getUser() : null;
  const notifications = mounted ? notificationStore.getAll() : [];
  const settings: AppSettings = mounted
    ? settingsStore.get()
    : {
        theme: "system",
        autoPlay: true,
        soundEnabled: true,
        preferredQuality: "auto",
      };

  // Background sync on mount and when user session is active (deferred + deduplicated globally)
  useEffect(() => {
    if (mounted && user?.email) {
      const now = Date.now();
      if (lastSyncedUserEmail !== user.email || now - lastSyncTimestamp > 30_000) {
        lastSyncedUserEmail = user.email;
        lastSyncTimestamp = now;
        const timer = setTimeout(() => {
          userSyncManager.sync();
        }, 1000);
        return () => clearTimeout(timer);
      }
    } else if (mounted && !user?.email) {
      lastSyncedUserEmail = null;
    }
  }, [mounted, user?.email]);

  const toggleFavorite = useCallback(
    (movie: Movie | MovieDetail | FavoriteMovie) => {
      const res = favoritesStore.toggle(movie);
      notify();
      userSyncManager.syncFavoriteToggle(movie, res);
      return res;
    },
    []
  );

  const isFavorite = useCallback(
    (slug: string) => favoritesStore.isFavorite(slug),
    []
  );

  const removeFavorite = useCallback((slug: string) => {
    favoritesStore.remove(slug);
    notify();
    userSyncManager.syncFavoriteRemove(slug);
  }, []);

  const clearFavorites = useCallback(() => {
    favoritesStore.clearForCurrentUser();
    notify();
    userSyncManager.syncFavoriteClear();
  }, []);

  const toggleWatchlist = useCallback(
    (movie: Movie | MovieDetail | WatchlistItem | FavoriteMovie) => {
      const res = watchlistStore.toggle(movie);
      notify();
      userSyncManager.syncWatchlistToggle(movie, res);
      return res;
    },
    []
  );

  const isWatchlist = useCallback(
    (slug: string) => watchlistStore.isWatchlist(slug),
    []
  );

  const addToWatchlist = useCallback(
    (movie: Movie | MovieDetail | WatchlistItem | FavoriteMovie) => {
      const res = watchlistStore.add(movie);
      notify();
      userSyncManager.syncWatchlistToggle(movie, true);
      return res;
    },
    []
  );

  const removeFromWatchlist = useCallback((slug: string) => {
    watchlistStore.remove(slug);
    notify();
    userSyncManager.syncWatchlistRemove(slug);
  }, []);

  const clearWatchlist = useCallback(() => {
    watchlistStore.clear();
    notify();
    userSyncManager.syncWatchlistClear();
  }, []);

  const addHistory = useCallback(
    (
      movie: { slug: string; name: string; original_name?: string; thumb_url: string },
      episode?: { slug: string; name: string },
      currentTime?: number,
      duration?: number
    ) => {
      historyStore.add(movie, episode, currentTime, duration);
      notify();
      userSyncManager.syncHistoryAdd(movie, episode, currentTime, duration);
    },
    []
  );

  const removeHistory = useCallback((slug: string) => {
    historyStore.remove(slug);
    notify();
    userSyncManager.syncHistoryRemove(slug);
  }, []);

  const clearHistory = useCallback(() => {
    historyStore.clear();
    notify();
    userSyncManager.syncHistoryClear();
  }, []);

  const login = useCallback(async (email: string, password?: string) => {
    const u = await authStore.login(email, password);
    notify();
    lastSyncedUserEmail = u.email;
    lastSyncTimestamp = Date.now();
    setTimeout(() => userSyncManager.sync(), 100);
    return u;
  }, []);

  const register = useCallback(
    async (email: string, password: string, username?: string) => {
      const u = await authStore.register(email, password, username);
      notify();
      lastSyncedUserEmail = u.email;
      lastSyncTimestamp = Date.now();
      setTimeout(() => userSyncManager.sync(), 100);
      return u;
    },
    []
  );

  const logout = useCallback(async () => {
    lastSyncedUserEmail = null;
    await authStore.logout();
    notify();
  }, []);

  const markNotificationAsRead = useCallback((id: string) => {
    notificationStore.markAsRead(id);
    notify();
    userSyncManager.syncNotificationRead(id, false);
  }, []);

  const markAllNotificationsAsRead = useCallback(() => {
    notificationStore.markAllAsRead();
    notify();
    userSyncManager.syncNotificationRead(undefined, true);
  }, []);

  const updateSettings = useCallback((partial: Partial<AppSettings>) => {
    const s = settingsStore.update(partial);
    notify();
    userSyncManager.syncSettings(partial);
    return s;
  }, []);

  const updateProfile = useCallback(
    async (data: { username?: string; avatarUrl?: string }) => {
      const u = await authStore.updateProfile(data);
      notify();
      return u;
    },
    []
  );

  const isAdmin = Boolean(mounted && user?.role === "admin");

  return {
    mounted,
    user,
    isAdmin,
    favorites,
    watchlist,
    history,
    notifications,
    settings,
    unreadNotificationsCount: notifications.filter((n) => !n.read).length,
    toggleFavorite,
    isFavorite,
    removeFavorite,
    clearFavorites,
    toggleWatchlist,
    isWatchlist,
    addToWatchlist,
    removeFromWatchlist,
    clearWatchlist,
    addHistory,
    removeHistory,
    clearHistory,
    login,
    register,
    logout,
    updateProfile,
    markNotificationAsRead,
    markAllNotificationsAsRead,
    updateSettings,
  };
}

/**
 * Lightweight hook for components that only need user playback/theme settings
 */
export function useUserSettings(): {
  settings: AppSettings;
  updateSettings: (partial: Partial<AppSettings>) => AppSettings;
} {
  useSyncExternalStore(subscribe, () => version, () => 0);
  const mounted = useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false
  );
  const settings: AppSettings = mounted
    ? settingsStore.get()
    : {
        theme: "system",
        autoPlay: true,
        soundEnabled: true,
        preferredQuality: "auto",
      };

  const updateSettings = useCallback((partial: Partial<AppSettings>) => {
    const s = settingsStore.update(partial);
    notify();
    userSyncManager.syncSettings(partial);
    return s;
  }, []);

  return { settings, updateSettings };
}
