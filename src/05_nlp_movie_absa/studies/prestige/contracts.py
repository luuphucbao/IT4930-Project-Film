"""Prestige result contracts."""
from dataclasses import dataclass
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from pandas import DataFrame


@dataclass
class AwardsResult:
    # movie_features has one row per movie_key; unmatched/conflicting source
    # records remain in reconciliation_audit rather than silently disappearing.
    movie_features: "DataFrame"
    reconciliation_audit: "DataFrame"
    metrics: dict
