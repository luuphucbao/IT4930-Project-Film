export type AdminTab =
  | "overview"
  | "movies"
  | "crawler"
  | "users"
  | "engagement";

export interface HealthItem {
  name: string;
  status: "online" | "degraded" | "offline";
  latencyMs: number;
  detail: string;
}

export interface AdminStatsPayload {
  status: boolean;
  adminEmail: string;
  counts: {
    users: number;
    movies: number;
    episodes: number;
    watchHistory: number;
    favorites: number;
    watchlist: number;
    comments: number;
    notifications: number;
    cachedPlatforms: number;
  };
  health: HealthItem[];
  recentActivity: Array<{
    id: string;
    movie_slug: string;
    episode_slug: string;
    episode_name: string | null;
    watched_at: string;
    email: string;
    username: string | null;
    movie_name: string | null;
  }>;
}

export interface AdminMovieRow {
  id: string;
  slug: string;
  name: string;
  original_name: string | null;
  thumb_url: string | null;
  poster_url?: string | null;
  year: number | null;
  quality: string | null;
  current_episode: string | null;
  casts: string | null;
  director: string | null;
  imdb_id: string | null;
  douban_id: string | null;
  is_featured: boolean;
  is_hidden: boolean;
  pinned_rank: number | null;
  internal_views: number;
  episode_count: number;
  updated_at: string;
}

export interface CrawlerCacheRow {
  platformId: string;
  platformName: string;
  categoryLabel: string;
  itemCount: number;
  updatedAt: string;
}

export interface AdminUserRow {
  id: string;
  email: string;
  username: string | null;
  avatar_url?: string | null;
  role: string;
  status: string;
  created_at: string;
  historyCount: number;
  favoritesCount: number;
  watchlistCount: number;
  commentsCount: number;
}

export interface AdminCommentRow {
  id: string;
  movie_slug: string;
  content: string;
  rating: number | null;
  created_at: string;
  email: string;
  username: string | null;
  movie_name: string | null;
}

export interface AdminToast {
  message: string;
  type: "success" | "error";
}
