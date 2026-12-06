import crypto from "node:crypto";
import { query } from "@/lib/db/client";
import { userRepository } from "@/lib/repositories/userRepository";
import {
  ensureMovieStub,
  isBrokenOrStalePosterUrl,
  normalizePosterUrl,
} from "@/lib/repositories/favoriteRepository";
import { getUnifiedMovieDetail } from "@/services/unifiedCatalog";
import { normalizeEpisodeLabel } from "@/lib/format";
import type { WatchHistoryItem } from "@/types/movie";

interface HistoryJoinedRow {
  slug: string;
  name: string;
  original_name: string | null;
  thumb_url: string | null;
  episode_slug: string | null;
  episode_name: string | null;
  last_position_seconds: number;
  duration_seconds: number | null;
  updated_at: Date;
}

export const historyRepository = {
  /**
   * Get watch history items for a user ordered by most recently updated.
   * Automatically heals any missing/stale posters or raw-slug titles from the unified 6-source catalog.
   */
  async getHistoryByUserId(userId: string, limit = 50): Promise<WatchHistoryItem[]> {
    const realUserId = await userRepository.resolveUserId(userId);
    if (!realUserId) return [];

    const res = await query<HistoryJoinedRow>(
      `SELECT m.slug, m.name, m.original_name, m.thumb_url,
              e.slug as episode_slug, e.name as episode_name,
              wh.last_position_seconds, wh.duration_seconds, wh.updated_at
       FROM watch_history wh
       JOIN movies m ON wh.movie_id = m.id
       LEFT JOIN episodes e ON wh.episode_id = e.id
       WHERE wh.user_id = ?
       ORDER BY wh.updated_at DESC, wh.id DESC
       LIMIT ?`,
      [realUserId, limit]
    );

    if (!res) return [];

    const items = await Promise.all(
      res.rows.map(async (row) => {
        let name = row.name;
        let originalName = row.original_name ?? undefined;
        let thumbUrl = normalizePosterUrl(row.thumb_url);

        if (!name || name === row.slug || isBrokenOrStalePosterUrl(thumbUrl)) {
          try {
            const detailResp = await getUnifiedMovieDetail(row.slug);
            const detail = detailResp?.movie;
            if (detail) {
              if ((!name || name === row.slug) && detail.name) {
                name = detail.name;
              }
              if (!originalName && detail.original_name) {
                originalName = detail.original_name;
              }
              const freshThumb = detail.thumb_url || detail.poster_url || "";
              if (!isBrokenOrStalePosterUrl(freshThumb)) {
                thumbUrl = normalizePosterUrl(freshThumb);
              }
              // Persist healed metadata back to movies table
              query(
                `UPDATE movies
                 SET name = ?,
                     original_name = COALESCE(?, original_name),
                     thumb_url = COALESCE(NULLIF(?, ''), thumb_url),
                     updated_at = CURRENT_TIMESTAMP(3)
                 WHERE slug = ?`,
                [name, originalName ?? null, thumbUrl, row.slug]
              ).catch(() => {});
            }
          } catch {
            // Ignore healing error
          }
        }

        return {
          slug: row.slug,
          name,
          original_name: originalName,
          thumb_url: thumbUrl,
          episodeSlug: row.episode_slug ?? undefined,
          episodeName: normalizeEpisodeLabel(row.episode_name, row.episode_slug) || undefined,
          currentTime: row.last_position_seconds ?? 0,
          duration: row.duration_seconds ?? 0,
          updatedAt: new Date(row.updated_at).toISOString(),
        };
      })
    );

    return items;
  },

  /**
   * Upsert a watch history record for a user and movie/episode.
   * Preserves validated client timestamp when available.
   */
  async upsertHistory(
    userId: string,
    movieInput:
      | string
      | {
          slug: string;
          name?: string;
          original_name?: string;
          thumb_url?: string;
        },
    episode?: { slug: string; name?: string } | string,
    lastPositionSeconds = 0,
    durationSeconds = 0,
    clientUpdatedAt?: string | Date
  ): Promise<boolean> {
    const realUserId = await userRepository.resolveUserId(userId);
    if (!realUserId) return false;

    const movieObj =
      typeof movieInput === "string" ? { slug: movieInput } : movieInput;
    const movieId = await ensureMovieStub(movieObj);
    if (!movieId) return false;

    const epSlug = (typeof episode === "string" ? episode : episode?.slug)?.trim();
    const rawEpName = (typeof episode === "string" ? undefined : episode?.name)?.trim();

    let epNumber: number | null = null;
    const numMatch = (rawEpName || epSlug || "").match(/\d+/);
    if (numMatch) {
      epNumber = parseInt(numMatch[0], 10);
    }

    const epName = normalizeEpisodeLabel(rawEpName, epSlug) || (epNumber !== null ? `Tập ${String(epNumber).padStart(2, "0")}` : epSlug || "Tập 01");

    let episodeId: string | null = null;
    if (epSlug) {
      const epRes = await query<{ id: string }>(
        `SELECT id FROM episodes
         WHERE movie_id = ?
           AND (
             slug = ?
             OR LOWER(slug) = LOWER(?)
             OR (? IS NOT NULL AND episode_number = ?)
             OR (? IS NOT NULL AND (slug = CONCAT('tap-', ?) OR slug = CONCAT('tap-0', ?)))
           )
         ORDER BY
           CASE
             WHEN slug = ? THEN 1
             WHEN LOWER(slug) = LOWER(?) THEN 2
             WHEN episode_number = ? THEN 3
             ELSE 4
           END
         LIMIT 1`,
        [
          movieId,
          epSlug,
          epSlug,
          epNumber,
          epNumber,
          epNumber,
          epNumber !== null ? String(epNumber) : null,
          epNumber !== null ? String(epNumber) : null,
          epSlug,
          epSlug,
          epNumber,
        ]
      );
      if (epRes?.rows[0]?.id) {
        episodeId = epRes.rows[0].id;
      } else {
        // Create server stub and episode stub if not exists
        try {
          const newSrvId = crypto.randomUUID();
          await query(
            `INSERT INTO servers (id, movie_id, server_name)
             VALUES (?, ?, 'Default')
             ON DUPLICATE KEY UPDATE updated_at = CURRENT_TIMESTAMP(3)`,
            [newSrvId, movieId]
          );
          const srvRes = await query<{ id: string }>(
            "SELECT id FROM servers WHERE movie_id = ? AND server_name = 'Default' LIMIT 1",
            [movieId]
          );
          const serverId = srvRes?.rows[0]?.id;
          if (serverId) {
            const newEpId = crypto.randomUUID();
            await query(
              `INSERT INTO episodes (id, movie_id, server_id, name, slug, embed_url, episode_number)
               VALUES (?, ?, ?, ?, ?, '', ?)
               ON DUPLICATE KEY UPDATE
                 name = VALUES(name),
                 episode_number = COALESCE(VALUES(episode_number), episode_number)`,
              [newEpId, movieId, serverId, epName, epSlug, epNumber]
            );
            const epLookup = await query<{ id: string }>(
              "SELECT id FROM episodes WHERE server_id = ? AND slug = ? LIMIT 1",
              [serverId, epSlug]
            );
            episodeId = epLookup?.rows[0]?.id ?? null;
          }
        } catch (err) {
          console.error("[historyRepository] Failed to create episode stub", err);
        }
      }
    }

    // Validate client timestamp safely: ensure valid Date, not NaN, not far future
    let validatedDate: Date | null = null;
    if (clientUpdatedAt) {
      const parsed = new Date(clientUpdatedAt);
      const time = parsed.getTime();
      const now = Date.now();
      if (!isNaN(time) && time > 0 && time <= now + 86400000) {
        validatedDate = parsed;
      }
    }

    const whId = crypto.randomUUID();
    await query(
      `INSERT INTO watch_history (id, user_id, movie_id, episode_id, last_position_seconds, duration_seconds, updated_at)
       VALUES (?, ?, ?, ?, ?, ?, COALESCE(?, CURRENT_TIMESTAMP(3)))
       ON DUPLICATE KEY UPDATE
         episode_id = IF(VALUES(episode_id) IS NOT NULL, VALUES(episode_id), episode_id),
         last_position_seconds = IF(
           VALUES(updated_at) >= DATE_SUB(watch_history.updated_at, INTERVAL 30 SECOND),
           VALUES(last_position_seconds),
           watch_history.last_position_seconds
         ),
         duration_seconds = IF(
           VALUES(updated_at) >= DATE_SUB(watch_history.updated_at, INTERVAL 30 SECOND),
           COALESCE(VALUES(duration_seconds), watch_history.duration_seconds),
           watch_history.duration_seconds
         ),
         updated_at = GREATEST(watch_history.updated_at, VALUES(updated_at))`,
      [whId, realUserId, movieId, episodeId, lastPositionSeconds, durationSeconds, validatedDate]
    );

    return true;
  },

  /**
   * Remove a single movie from watch history.
   */
  async removeHistory(userId: string, movieSlug: string): Promise<boolean> {
    const realUserId = await userRepository.resolveUserId(userId);
    if (!realUserId) return false;

    const res = await query(
      `DELETE wh FROM watch_history wh
       JOIN movies m ON wh.movie_id = m.id
       WHERE wh.user_id = ? AND LOWER(m.slug) = LOWER(?)`,
      [realUserId, movieSlug.trim()]
    );
    return (res?.rowCount ?? 0) > 0;
  },

  /**
   * Clear all watch history for a user.
   */
  async clearHistory(userId: string): Promise<void> {
    const realUserId = await userRepository.resolveUserId(userId);
    if (!realUserId) return;

    await query("DELETE FROM watch_history WHERE user_id = ?", [realUserId]);
  },

  /**
   * Bulk sync client history into Supabase PostgreSQL.
   */
  async bulkSyncHistory(
    userId: string,
    history: WatchHistoryItem[]
  ): Promise<WatchHistoryItem[]> {
    const realUserId = await userRepository.resolveUserId(userId);
    if (!realUserId) return [];

    for (const item of history) {
      try {
        await this.upsertHistory(
          realUserId,
          {
            slug: item.slug,
            name: item.name,
            original_name: item.original_name,
            thumb_url: item.thumb_url,
          },
          item.episodeSlug
            ? { slug: item.episodeSlug, name: normalizeEpisodeLabel(item.episodeName, item.episodeSlug) }
            : undefined,
          Math.floor(item.currentTime || 0),
          Math.floor(item.duration || 0),
          item.updatedAt
        );
      } catch (err) {
        console.warn("[History bulkSync item error]", err);
      }
    }

    return this.getHistoryByUserId(realUserId);
  },
};
