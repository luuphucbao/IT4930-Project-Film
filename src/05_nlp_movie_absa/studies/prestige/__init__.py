"""Prestige study package; import algorithms from their own modules."""
__all__ = ["run"]


def __getattr__(name):
    if name == "run":
        from .pipeline import run
        return run
    raise AttributeError(name)
