"""Semantic study package; import algorithms from their own modules."""
__all__ = ["run_comparison"]


def __getattr__(name):
    if name == "run_comparison":
        from .pipeline import run_comparison
        return run_comparison
    raise AttributeError(name)
