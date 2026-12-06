// ==============================================================================
// lib/repositories/movieRepository.ts
// Movie Database Access Layer with Relations and Cache Upsert
// ==============================================================================

import crypto from "node:crypto";
import type { RowDataPacket } from "mysql2/promise";
import { query, withTransaction } from "@/lib/db/client";
import {
  type MovieRow,
  type ServerRow,
  type EpisodeRow,
  type GenreRow,
  type CountryRow,
  mapMovieRowToDetail,
} from "@/lib/db/types";
import type { MovieDetail, Movie, EpisodeServer, Category, Country } from "@/types/movie";
import { extractCategoriesFromMovie } from "@/types/movie";
import { normalizeEpisodeLabel } from "@/lib/format";

export const movieRepository = {
  /**
   * Find a non-hidden movie by slug with full relations (genres, countries, servers, and episodes).
   */
  async findMovieBySlug(slug: string): Promise<MovieDetail | null> {
    const movieRes = await query<MovieRow>(
      "SELECT * FROM movies WHERE slug = ? AND COALESCE(is_hidden, 0) = 0 LIMIT 1",
      [slug]
    );

    if (!movieRes || movieRes.rows.length === 0) {
      return null;
    }

    const movie = movieRes.rows[0];

    // Fetch genres
    const genresRes = await query<GenreRow>(
      `SELECT g.* FROM genres g
       JOIN movie_genres mg ON g.id = mg.genre_id
       WHERE mg.movie_id = ?`,
      [movie.id]
    );
    const categories: Category[] = (genresRes?.rows ?? []).map((g) => ({
      id: g.id,
      name: g.name,
      slug: g.slug,
    }));

    // Fetch countries
    const countriesRes = await query<CountryRow>(
      `SELECT c.* FROM countries c
       JOIN movie_countries mc ON c.id = mc.country_id
       WHERE mc.movie_id = ?`,
      [movie.id]
    );
    const countries: Country[] = (countriesRes?.rows ?? []).map((c) => ({
      id: c.id,
      name: c.name,
      slug: c.slug,
    }));

    // Fetch servers
    const serversRes = await query<ServerRow>(
      "SELECT * FROM servers WHERE movie_id = ? ORDER BY created_at ASC",
      [movie.id]
    );
    const serverRows = serversRes?.rows ?? [];

    // Fetch episodes
    const episodesRes = await query<EpisodeRow>(
      "SELECT * FROM episodes WHERE movie_id = ? ORDER BY created_at ASC",
      [movie.id]
    );
    const episodeRows = episodesRes?.rows ?? [];

    // Group episodes under their respective servers
    const episodeServers: EpisodeServer[] = serverRows.map((srv) => {
      const items = episodeRows
        .filter((ep) => ep.server_id === srv.id)
        .map((ep) => ({
          name: normalizeEpisodeLabel(ep.name, ep.slug) || ep.name,
          slug: ep.slug,
          embed: ep.embed_url,
        }));

      return {
        server_name: srv.server_name,
        items,
      };
    });

    return mapMovieRowToDetail(movie, categories, countries, episodeServers);
  },

  /**
   * Upsert a movie fetched from NguonC into PostgreSQL cache in a single transaction.
   */
  async upsertMovieFromNguonC(detail: MovieDetail): Promise<string | null> {
    return withTransaction(async (client) => {
      // 1. Parse Year
      let parsedYear: number | null = null;
      const parsedCat = extractCategoriesFromMovie(detail);
      if (parsedCat.year) {
        const y = parseInt(parsedCat.year, 10);
        if (!isNaN(y)) parsedYear = y;
      }

      // 2. Upsert core Movie record
      const newMovieId = crypto.randomUUID();
      const movieUpsertSql = `
        INSERT INTO movies (
          id, slug, name, original_name, description, thumb_url, poster_url,
          year, total_episodes, current_episode, duration, quality, language,
          director, casts, source, metadata_status, cast_data, updated_at
        ) VALUES (
          ?, ?, ?, ?, ?, ?, ?,
          ?, ?, ?, ?, ?, ?,
          ?, ?, 'nguonc', 'ready', '[]', CURRENT_TIMESTAMP(3)
        )
        ON DUPLICATE KEY UPDATE
          name = IF(admin_edited = 1, name, VALUES(name)),
          original_name = IF(admin_edited = 1, original_name, VALUES(original_name)),
          description = VALUES(description),
          thumb_url = VALUES(thumb_url),
          poster_url = VALUES(poster_url),
          year = COALESCE(VALUES(year), year),
          total_episodes = VALUES(total_episodes),
          current_episode = VALUES(current_episode),
          duration = VALUES(duration),
          quality = VALUES(quality),
          language = VALUES(language),
          director = IF(admin_edited = 1, director, VALUES(director)),
          casts = IF(admin_edited = 1, casts, VALUES(casts)),
          updated_at = CURRENT_TIMESTAMP(3)
      `;

      const normalizedCurrentEpisode = detail.current_episode
        ? normalizeEpisodeLabel(detail.current_episode)
        : null;

      await client.query(movieUpsertSql, [
        newMovieId,
        detail.slug,
        detail.name,
        detail.original_name ?? null,
        detail.description ?? null,
        detail.thumb_url ?? null,
        detail.poster_url ?? null,
        parsedYear,
        detail.total_episodes || 0,
        normalizedCurrentEpisode,
        detail.time ?? null,
        detail.quality ?? null,
        detail.language ?? null,
        detail.director ?? null,
        detail.casts ?? null,
      ]);

      const [movieRows] = await client.query<RowDataPacket[]>(
        "SELECT id FROM movies WHERE slug = ? LIMIT 1",
        [detail.slug]
      );
      const movieId = String(movieRows[0].id);

      // 3. Upsert Genres & relations
      for (const genreName of parsedCat.genres) {
        const genreSlug = genreName
          .toLowerCase()
          .normalize("NFD")
          .replace(/[\u0300-\u036f]/g, "")
          .replace(/đ/g, "d")
          .replace(/[^a-z0-9]+/g, "-")
          .replace(/(^-|-$)/g, "");

        if (!genreSlug) continue;

        await client.query(
          `INSERT INTO genres (id, name, slug)
           VALUES (?, ?, ?)
           ON DUPLICATE KEY UPDATE name = VALUES(name)`,
          [crypto.randomUUID(), genreName, genreSlug]
        );
        const [genreRows] = await client.query<RowDataPacket[]>(
          "SELECT id FROM genres WHERE slug = ? LIMIT 1",
          [genreSlug]
        );
        const genreId = String(genreRows[0].id);

        await client.query(
          `INSERT IGNORE INTO movie_genres (movie_id, genre_id)
           VALUES (?, ?)`,
          [movieId, genreId]
        );
      }

      // 4. Upsert Countries & relations
      for (const countryName of parsedCat.countries) {
        const countrySlug = countryName
          .toLowerCase()
          .normalize("NFD")
          .replace(/[\u0300-\u036f]/g, "")
          .replace(/đ/g, "d")
          .replace(/[^a-z0-9]+/g, "-")
          .replace(/(^-|-$)/g, "");

        if (!countrySlug) continue;

        await client.query(
          `INSERT INTO countries (id, name, slug)
           VALUES (?, ?, ?)
           ON DUPLICATE KEY UPDATE name = VALUES(name)`,
          [crypto.randomUUID(), countryName, countrySlug]
        );
        const [countryRows] = await client.query<RowDataPacket[]>(
          "SELECT id FROM countries WHERE slug = ? LIMIT 1",
          [countrySlug]
        );
        const countryId = String(countryRows[0].id);

        await client.query(
          `INSERT IGNORE INTO movie_countries (movie_id, country_id)
           VALUES (?, ?)`,
          [movieId, countryId]
        );
      }

      // 5. Upsert Servers and Episodes
      if (Array.isArray(detail.episodes)) {
        for (const srv of detail.episodes) {
          await client.query(
            `INSERT INTO servers (id, movie_id, server_name)
             VALUES (?, ?, ?)
             ON DUPLICATE KEY UPDATE updated_at = CURRENT_TIMESTAMP(3)`,
            [crypto.randomUUID(), movieId, srv.server_name]
          );
          const [srvRows] = await client.query<RowDataPacket[]>(
            "SELECT id FROM servers WHERE movie_id = ? AND server_name = ? LIMIT 1",
            [movieId, srv.server_name]
          );
          const serverId = String(srvRows[0].id);

          if (Array.isArray(srv.items)) {
            for (const ep of srv.items) {
              const normalizedEpName = normalizeEpisodeLabel(ep.name, ep.slug) || ep.name;
              const epNumMatch = normalizedEpName.match(/\d+/) || ep.slug.match(/\d+/);
              const epNumber = epNumMatch ? parseInt(epNumMatch[0], 10) : null;

              await client.query(
                `INSERT INTO episodes (id, movie_id, server_id, name, slug, embed_url, episode_number)
                 VALUES (?, ?, ?, ?, ?, ?, ?)
                 ON DUPLICATE KEY UPDATE
                   name = VALUES(name),
                   embed_url = VALUES(embed_url),
                   episode_number = VALUES(episode_number),
                   updated_at = CURRENT_TIMESTAMP(3)`,
                [crypto.randomUUID(), movieId, serverId, normalizedEpName, ep.slug, ep.embed, epNumber]
              );
            }
          }
        }
      }

      return movieId;
    });
  },

  /**
   * List visible cached movies from MySQL (respects is_hidden, is_featured, pinned_rank).
   */
  async listCachedMovies(limit = 24, offset = 0): Promise<Movie[]> {
    const res = await query<MovieRow>(
      `SELECT * FROM movies
       WHERE COALESCE(is_hidden, 0) = 0
       ORDER BY COALESCE(is_featured, 0) DESC, (pinned_rank IS NULL) ASC, pinned_rank ASC, updated_at DESC
       LIMIT ? OFFSET ?`,
      [limit, offset]
    );

    if (!res) return [];

    return res.rows.map((row) => ({
      id: row.id,
      name: row.name,
      slug: row.slug,
      original_name: row.original_name ?? "",
      thumb_url: row.thumb_url ?? "",
      poster_url: row.poster_url ?? "",
      created: new Date(row.created_at).toISOString(),
      modified: new Date(row.updated_at).toISOString(),
      description: row.description ?? "",
      total_episodes: row.total_episodes,
      current_episode: row.current_episode ?? "",
      time: row.duration ?? "",
      quality: row.quality ?? "",
      language: row.language ?? "",
      director: row.director ?? "",
      casts: row.casts ?? "",
      year: row.year ?? undefined,
    }));
  },

  /**
   * Fast local MySQL lookup by exact or prefix title/original_name for playable catalog matching.
   */
  async findPlayableByTitle(title: string, year?: number | null): Promise<Movie | null> {
    const clean = title.trim();
    if (!clean) return null;
    const res = await query<MovieRow>(
      `SELECT * FROM movies
       WHERE COALESCE(is_hidden, 0) = 0
         AND (
           LOWER(name) = LOWER(?)
           OR LOWER(original_name) = LOWER(?)
           OR original_name LIKE ?
         )
         ${year ? "AND (year IS NULL OR ABS(year - ?) <= 2)" : ""}
       ORDER BY (LOWER(original_name) = LOWER(?) OR LOWER(name) = LOWER(?)) DESC,
                ${year ? "ABS(COALESCE(year, 0) - ?) ASC," : ""}
                internal_views DESC
       LIMIT 1`,
      year
        ? [clean, clean, `${clean}%`, year, clean, clean, year]
        : [clean, clean, `${clean}%`, clean, clean]
    );
    const row = res?.rows?.[0];
    if (!row) return null;
    return {
      id: row.id,
      name: row.name,
      slug: row.slug,
      original_name: row.original_name ?? "",
      thumb_url: row.thumb_url ?? "",
      poster_url: row.poster_url ?? "",
      created: new Date(row.created_at).toISOString(),
      modified: new Date(row.updated_at).toISOString(),
      description: row.description ?? "",
      total_episodes: row.total_episodes,
      current_episode: row.current_episode ?? "",
      time: row.duration ?? "",
      quality: row.quality ?? "",
      language: row.language ?? "",
      director: row.director ?? "",
      casts: row.casts ?? "",
      year: row.year ?? undefined,
    };
  },

  /**
   * List Admin-featured visible movies ordered by pinned_rank ASC, updated_at DESC.
   */
  async listFeaturedMovies(limit = 6): Promise<Movie[]> {
    const res = await query<MovieRow>(
      `SELECT * FROM movies
       WHERE COALESCE(is_hidden, 0) = 0 AND COALESCE(is_featured, 0) = 1
       ORDER BY (pinned_rank IS NULL) ASC, pinned_rank ASC, updated_at DESC
       LIMIT ?`,
      [limit]
    );
    if (!res) return [];
    return res.rows.map((row) => ({
      id: row.id,
      name: row.name,
      slug: row.slug,
      original_name: row.original_name ?? "",
      thumb_url: row.thumb_url ?? "",
      poster_url: row.poster_url ?? "",
      created: new Date(row.created_at).toISOString(),
      modified: new Date(row.updated_at).toISOString(),
      description: row.description ?? "",
      total_episodes: row.total_episodes,
      current_episode: row.current_episode ?? "",
      time: row.duration ?? "",
      quality: row.quality ?? "",
      language: row.language ?? "",
      director: row.director ?? "",
      casts: row.casts ?? "",
      year: row.year ?? undefined,
    }));
  },

  /**
   * Return a Set of hidden movie slugs (optionally scoped to a candidate slug list).
   */
  async getHiddenMovieSlugs(candidateSlugs?: string[]): Promise<Set<string>> {
    if (Array.isArray(candidateSlugs)) {
      const unique = Array.from(
        new Set(candidateSlugs.map((s) => s.trim().toLowerCase()).filter(Boolean))
      );
      if (unique.length === 0) return new Set();
      const placeholders = unique.map(() => "?").join(", ");
      const res = await query<{ slug: string }>(
        `SELECT slug FROM movies WHERE COALESCE(is_hidden, 0) = 1 AND LOWER(slug) IN (${placeholders})`,
        unique
      );
      return new Set((res?.rows ?? []).map((r) => r.slug.toLowerCase()));
    }
    const res = await query<{ slug: string }>(
      "SELECT slug FROM movies WHERE COALESCE(is_hidden, 0) = 1"
    );
    return new Set((res?.rows ?? []).map((r) => r.slug.toLowerCase()));
  },

  /**
   * Read Admin curation flags & edited metadata for a slug.
   */
  async getCuratedOverlayBySlug(slug: string): Promise<{
    is_hidden: boolean;
    is_featured: boolean;
    admin_edited: boolean;
    pinned_rank: number | null;
    name: string;
    original_name: string | null;
    director: string | null;
    casts: string | null;
    imdb_id: string | null;
    douban_id: string | null;
  } | null> {
    const res = await query<{
      is_hidden: number | boolean;
      is_featured: number | boolean;
      admin_edited: number | boolean;
      pinned_rank: number | null;
      name: string;
      original_name: string | null;
      director: string | null;
      casts: string | null;
      imdb_id: string | null;
      douban_id: string | null;
    }>(
      `SELECT is_hidden, is_featured, COALESCE(admin_edited, 0) AS admin_edited,
              pinned_rank, name, original_name, director, casts, imdb_id, douban_id
       FROM movies WHERE slug = ? LIMIT 1`,
      [slug]
    );
    const row = res?.rows[0];
    if (!row) return null;
    return {
      is_hidden: Boolean(row.is_hidden),
      is_featured: Boolean(row.is_featured),
      admin_edited: Boolean(row.admin_edited),
      pinned_rank: row.pinned_rank ?? null,
      name: row.name,
      original_name: row.original_name,
      director: row.director,
      casts: row.casts,
      imdb_id: row.imdb_id,
      douban_id: row.douban_id,
    };
  },
};
