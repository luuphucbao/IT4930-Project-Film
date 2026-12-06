// ==============================================================================
// types/intelligence.ts
// TypeScript contracts for the 5 Data & Recommendation Subsystems
// ==============================================================================

import type { Movie } from "./movie";

export interface MovieHint {
  slug?: string;
  title?: string;
  original_title?: string;
  year?: number;
  tmdb_id?: string;
  imdb_id?: string;
  genres?: string[];
  description?: string;
}

export interface ShapFeatureItem {
  group: string;
  label_vi: string;
  shap_value: number;
  pct?: number;
}

export interface NextUpCandidate {
  movie_key: number;
  title: string;
  release_year?: number | null;
  director?: string;
  top_cast?: string[];
  genres: string[];
  genres_vi: string[];
  collection_name?: string;
  imdb_id?: string | null;
  imdb_rating?: number | null;
  metascore?: number | null;
  bayesian_rating?: number;
  overview?: string;
  is_oscar_winner?: boolean;
  rank: number;
  predicted_score: number;
  group_percentages: Record<string, number>;
  feature_breakdown: ShapFeatureItem[];
  explanation_text?: string;
  reason_pills: string[];
  /** Matched playable movie in MyCine streaming catalog (when resolved) */
  playable_movie?: Movie | null;
}

export interface NextUpResponse {
  status: string;
  engine_source: string;
  seed_matched: boolean;
  seed_match_method: string;
  recommendations: NextUpCandidate[];
  latency_ms: number;
  offline_fallback?: boolean;
}

export interface SemanticSearchResponse {
  status: string;
  query: string;
  engine_source: string;
  items: Array<NextUpCandidate & { score?: number }>;
  latency_ms: number;
  offline_fallback?: boolean;
}

export interface AspectScore {
  axis: string;
  score: number;
  baseline: number;
}

export interface CommunityTag {
  tag: string;
  sentiment: "Positive" | "Negative" | "Neutral" | string;
  weight_pct: number;
  count: number;
}

export interface SentimentPrestigeProfile {
  movie_key: number;
  title: string;
  imdb_scaled: number;
  metascore: number | null;
  metascore_available: boolean;
  cpi_score: number | null;
  oscar_wins: number;
  oscar_noms: number;
  has_evidence: boolean;
  topic_label?: string | null;
  aspects: AspectScore[];
  top_tags: CommunityTag[];
  expectation_summary: string;
  paradox_badge: string | null;
  paradox_detail: string;
}

export interface FranchiseInstallment {
  movie_key: number | null;
  title: string;
  release_year: number | null;
  installment_number: number | null;
  gross_real_musd: number | null;
  imdb_id?: string | null;
  playable_slug?: string | null;
}

export interface FranchiseRoadmap {
  found: boolean;
  franchise_name: string | null;
  regime?: string | null;
  total_gross_busd?: number | null;
  installments: FranchiseInstallment[];
}

export interface MovieIntelligenceResponse {
  matched: boolean;
  match_method?: string;
  movie_key?: number;
  sentiment_prestige?: SentimentPrestigeProfile;
  franchise?: FranchiseRoadmap;
}

export interface CinemaDnaResponse {
  matched_count: number;
  total_submitted: number;
  aspects: AspectScore[];
  top_tags: Array<{ tag: string; sentiment: string; count: number }>;
  favorite_genres: Array<{ genre: string; count: number }>;
  summary: string;
}
