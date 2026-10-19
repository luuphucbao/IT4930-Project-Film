"""Sentiment study package; import algorithms from their own modules."""
__all__ = ["run_study"]


def __getattr__(name):
    if name == "run_study":
        from .pipeline import run_study
        return run_study
    raise AttributeError(name)
