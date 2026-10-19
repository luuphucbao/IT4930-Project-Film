"""OMDb Awards parsing, Oscar reconciliation and prestige."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .contracts import AwardsResult
from ...shared.contracts import require_columns

if TYPE_CHECKING:
    from pandas import DataFrame


@dataclass(frozen=True)
class AwardsConfig:
    # Proposed heuristic, aligned with P02; validate with sensitivity analysis.
    nomination_weight: float = 0.25
    base_score: float = 10.0
    oscar_weight: float = 10.0
    other_weight: float = 1.0


class AwardsKnowledgeExtractor:
    def __init__(self, config: AwardsConfig | None = None):
        self.config = config or AwardsConfig()

    def parse_awards(self, awards: "DataFrame") -> "DataFrame":
        """Input: movie_key, awards_raw (Bronze OMDb alias or P01 Silver).

        Regex baseline separates Oscar wins/nominations from generic counts.
        Preserve raw text, parse status and missing/ambiguous counts as null.
        Distinguish 'Nominated for', 'Won', 'Another', singular and plural.
        Never add Oscar counts to totals without checking overlap.
        """
        require_columns(awards, {"movie_key", "awards_raw"})
        from .awards_regex import parse_awards
        return parse_awards(awards)

    def reconcile(self, parsed: "DataFrame", oscars: "DataFrame", movies=None) -> AwardsResult:
        """Exact title/year + optional TMDB aliases; return scores and conflict audit.

        Requires raw OMDb title/year metadata as well as awards_raw (or awards).
        Unknown award counts stay nullable; CPI is missing without usable evidence.
        """
        from .scoring import score_movies
        return score_movies(parsed, oscars, self.config, movies)

    def evaluate(self, labeled_awards: "DataFrame") -> dict:
        """Field-level exact match on human-checked text;
        reconciliation/source disagreement is separate from parser accuracy.
        """
        from .awards_regex import evaluate_awards
        return evaluate_awards(labeled_awards)
