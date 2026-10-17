"""P07: scalable Funk-SVD collaborative filtering for MovieLens ratings."""

from .config import SVDConfig
from .model import SVDMovieRecommender

__all__ = ["SVDConfig", "SVDMovieRecommender"]
