import axios, { type AxiosResponse } from "axios";
import type {
  Movie,
  PaginatedResponse,
  MovieDetailResponse,
} from "@/types/movie";
import {
  kkphimCatalogAdapter,
  mapCategorySlugToKKPhim,
  mapGenreSlugToKKPhim,
  type KKPhimRawLatestResponse,
  type KKPhimRawV1ListResponse,
  type KKPhimRawDetailResponse,
} from "./kkphimCatalogAdapter";

// ─── Axios Instance ─────────────────────────────────────────────────────────

const kkphimBaseUrl = (
  process.env.NEXT_PUBLIC_KKPHIM_API_URL ?? "https://phimapi.com"
).replace(/\/+$/, "");

const directApi = axios.create({
  baseURL: kkphimBaseUrl,
  timeout: 10_000,
  headers: { Accept: "application/json" },
});

export const api = directApi;

// ─── List Endpoints ──────────────────────────────────────────────────────────

/** Phim mới cập nhật (Hợp nhất đa nguồn, không lộ nguồn ngoài player) */
export const getLatestMovies = async (
  page = 1
): Promise<AxiosResponse<PaginatedResponse>> => {
  if (typeof window !== "undefined") {
    try {
      const res = await axios.get<PaginatedResponse>("/api/catalog/latest", {
        params: { page },
        timeout: 10_000,
      });
      if (res.data?.items && res.data.items.length > 0) {
        return res;
      }
    } catch {
      // Fall through to direct KKPhim API
    }
  }
  const res = await directApi.get<KKPhimRawLatestResponse>(
    "danh-sach/phim-moi-cap-nhat",
    { params: { page } }
  );
  return {
    ...res,
    data: kkphimCatalogAdapter.normalizeLatestResponse(res.data),
  };
};

/** Phim theo danh mục (dang-chieu | phim-bo | phim-le | tv-shows | hoat-hinh) */
export const getMoviesByCategory = async (
  slug: string,
  page = 1
): Promise<AxiosResponse<PaginatedResponse>> => {
  const mappedSlug = mapCategorySlugToKKPhim(slug);
  const res = await directApi.get<KKPhimRawV1ListResponse>(
    `v1/api/danh-sach/${mappedSlug}`,
    { params: { page } }
  );
  return {
    ...res,
    data: kkphimCatalogAdapter.normalizeV1ListResponse(res.data),
  };
};

/** Phim theo thể loại (hanh-dong, tinh-cam, phim-hai, kinh-di, v.v.) */
export const getMoviesByGenre = async (
  slug: string,
  page = 1
): Promise<AxiosResponse<PaginatedResponse>> => {
  const mappedSlug = mapGenreSlugToKKPhim(slug);
  const res = await directApi.get<KKPhimRawV1ListResponse>(
    `v1/api/the-loai/${mappedSlug}`,
    { params: { page } }
  );
  return {
    ...res,
    data: kkphimCatalogAdapter.normalizeV1ListResponse(res.data),
  };
};

/** Phim theo quốc gia (trung-quoc, han-quoc, au-my, nhat-ban, thai-lan, viet-nam, v.v.) */
export const getMoviesByCountry = async (
  slug: string,
  page = 1
): Promise<AxiosResponse<PaginatedResponse>> => {
  const res = await directApi.get<KKPhimRawV1ListResponse>(
    `v1/api/quoc-gia/${slug}`,
    { params: { page } }
  );
  return {
    ...res,
    data: kkphimCatalogAdapter.normalizeV1ListResponse(res.data),
  };
};

/** Phim theo năm phát hành */
export const getMoviesByYear = async (
  year: number,
  page = 1
): Promise<AxiosResponse<PaginatedResponse>> => {
  const res = await directApi.get<KKPhimRawV1ListResponse>(
    `v1/api/nam/${year}`,
    { params: { page } }
  );
  return {
    ...res,
    data: kkphimCatalogAdapter.normalizeV1ListResponse(res.data),
  };
};

export interface FilteredMoviesParams {
  category?: string; // phim-bo | phim-le | hoat-hinh | tv-shows | phim-moi-cap-nhat
  genre?: string | string[]; // single slug, comma-separated slugs, or array of slugs
  country?: string;  // han-quoc, trung-quoc, au-my, ...
  year?: number | string;
  sortField?: "modified.time" | "year" | "_id";
  sortType?: "desc" | "asc";
  page?: number;
  limit?: number;
}

function countMatchedGenres(movie: Movie, targetKKPhimSlugs: string[]): number {
  if (!movie.category || targetKKPhimSlugs.length === 0) return 0;
  const list = Array.isArray(movie.category)
    ? movie.category
    : movie.category["2"]?.list;
  if (!Array.isArray(list)) return 0;
  const movieSlugs = new Set(
    list.map((c) => mapGenreSlugToKKPhim(c.slug || c.name || ""))
  );
  let hits = 0;
  for (const s of targetKKPhimSlugs) {
    if (movieSlugs.has(s)) hits++;
  }
  return hits;
}

function sortAndDedupeMultiGenre(
  lists: PaginatedResponse[],
  targetSlugs: string[],
  limit: number
): PaginatedResponse {
  const base = lists[0];
  const seen = new Set<string>();
  const merged: Array<{ movie: Movie; hits: number; idx: number }> = [];
  let idx = 0;

  for (const resData of lists) {
    for (const m of resData.items || []) {
      if (!m.slug || seen.has(m.slug)) continue;
      seen.add(m.slug);
      merged.push({
        movie: m,
        hits: countMatchedGenres(m, targetSlugs),
        idx: idx++,
      });
    }
  }

  // Strict AND matches (all target genres) first, then partial OR matches ordered by overlap count
  merged.sort((a, b) => (b.hits !== a.hits ? b.hits - a.hits : a.idx - b.idx));

  return {
    ...base,
    items: merged.slice(0, limit).map((x) => x.movie),
  };
}

/**
 * Truy vấn phim kết hợp nhiều bộ lọc (Danh mục + Nhiều Thể loại AND->OR + Quốc gia + Năm)
 */
export const getMoviesFiltered = async ({
  category,
  genre,
  country,
  year,
  sortField = "modified.time",
  sortType = "desc",
  page = 1,
  limit = 24,
}: FilteredMoviesParams): Promise<AxiosResponse<PaginatedResponse>> => {
  const rawGenreList = Array.isArray(genre)
    ? genre
    : genre
      ? genre.split(",")
      : [];
  const genreSlugs = Array.from(
    new Set(
      rawGenreList
        .map((g) => g.trim())
        .filter(Boolean)
        .map((g) => mapGenreSlugToKKPhim(g))
    )
  );
  const yearParam = year ? Number(year) : undefined;

  const baseParams: Record<string, string | number> = {
    page,
    limit,
    sort_field: sortField,
    sort_type: sortType,
  };
  if (country) baseParams.country = country;
  if (yearParam && !isNaN(yearParam)) baseParams.year = yearParam;

  // Multi-genre handling: prioritize strict AND first, then backfill with OR
  if (genreSlugs.length >= 2) {
    if (category) {
      const mappedCat = mapCategorySlugToKKPhim(category);
      const res = await directApi.get<KKPhimRawV1ListResponse>(
        `v1/api/danh-sach/${mappedCat}`,
        {
          params: {
            ...baseParams,
            limit: Math.max(limit, 48),
            category: genreSlugs.join(","),
          },
        }
      );
      const normalized = kkphimCatalogAdapter.normalizeV1ListResponse(res.data);
      return {
        ...res,
        data: sortAndDedupeMultiGenre([normalized], genreSlugs, limit),
      };
    }

    // No category selected: v1/api/the-loai/{g0}?category={g1} performs strict AND on KKPhim
    const primaryRes = await directApi.get<KKPhimRawV1ListResponse>(
      `v1/api/the-loai/${genreSlugs[0]}`,
      {
        params: {
          ...baseParams,
          limit: genreSlugs.length >= 3 ? Math.max(limit, 48) : limit,
          category: genreSlugs[1],
        },
      }
    );
    const primaryData = kkphimCatalogAdapter.normalizeV1ListResponse(primaryRes.data);
    const pools: PaginatedResponse[] = [primaryData];

    // If 3+ genres OR strict AND returned too few on page 1, expand with OR backfill
    const needOrBackfill =
      page === 1 &&
      (genreSlugs.length >= 3 || (primaryData.items?.length || 0) < Math.min(8, limit));

    if (needOrBackfill) {
      try {
        const orRes = await directApi.get<KKPhimRawV1ListResponse>(
          "v1/api/danh-sach/phim-moi-cap-nhat",
          {
            params: {
              ...baseParams,
              page: 1,
              limit: Math.max(limit, 36),
              category: genreSlugs.join(","),
            },
          }
        );
        pools.push(kkphimCatalogAdapter.normalizeV1ListResponse(orRes.data));
      } catch {
        // Ignore backfill failure and return strict results
      }
    }

    return {
      ...primaryRes,
      data: sortAndDedupeMultiGenre(pools, genreSlugs, limit),
    };
  }

  const singleGenre = genreSlugs[0];
  const queryParams: Record<string, string | number> = { ...baseParams };
  if (singleGenre) queryParams.category = singleGenre;

  let endpoint = "v1/api/danh-sach/phim-moi-cap-nhat";
  if (category) {
    const mappedCat = mapCategorySlugToKKPhim(category);
    endpoint = `v1/api/danh-sach/${mappedCat}`;
  } else if (singleGenre) {
    endpoint = `v1/api/the-loai/${singleGenre}`;
    delete queryParams.category;
  } else if (country) {
    endpoint = `v1/api/quoc-gia/${country}`;
    delete queryParams.country;
  } else if (yearParam && !isNaN(yearParam)) {
    endpoint = `v1/api/nam/${yearParam}`;
    delete queryParams.year;
  }

  const res = await directApi.get<KKPhimRawV1ListResponse>(endpoint, {
    params: queryParams,
  });
  return {
    ...res,
    data: kkphimCatalogAdapter.normalizeV1ListResponse(res.data),
  };
};

// ─── Search Endpoint ─────────────────────────────────────────────────────────

/** Tìm kiếm phim hợp nhất trên toàn bộ 6 dataset (KKPhim, VSMOV, NguonC, ChoPhim, PhimHDCSS) */
export const searchMovies = async (
  keyword: string,
  page = 1
): Promise<AxiosResponse<PaginatedResponse>> => {
  if (typeof window !== "undefined") {
    try {
      const res = await axios.get<PaginatedResponse>("/api/catalog/search", {
        params: { q: keyword, page },
        timeout: 12_000,
      });
      if (res.data && Array.isArray(res.data.items)) {
        return res;
      }
    } catch {
      // Fallback to direct KKPhim API if backend route fails
    }
  }
  const res = await directApi.get<KKPhimRawV1ListResponse>(
    "v1/api/tim-kiem",
    { params: { keyword, page } }
  );
  return {
    ...res,
    data: kkphimCatalogAdapter.normalizeV1ListResponse(res.data),
  };
};

// ─── Movie Detail Endpoint ───────────────────────────────────────────────────

/** Chi tiết phim hợp nhất toàn bộ dataset (tự động fallback nếu phim không có trên KKPhim) */
export const getMovieDetail = async (
  slug: string
): Promise<AxiosResponse<MovieDetailResponse>> => {
  if (typeof window !== "undefined") {
    try {
      return await axios.get<MovieDetailResponse>(
        `/api/movies/${encodeURIComponent(slug)}`,
        { timeout: 12_000 }
      );
    } catch (err) {
      if (axios.isAxiosError(err) && err.response?.status === 404) {
        throw err;
      }
      // Fall back to direct KKPhim API on network/5xx failure
    }
  }

  // Direct KKPhim API fallback (or server-side)
  const res = await directApi.get<KKPhimRawDetailResponse>(
    `phim/${encodeURIComponent(slug)}`
  );
  return {
    ...res,
    data: kkphimCatalogAdapter.normalizeDetailResponse(res.data),
  };
};

export default api;
