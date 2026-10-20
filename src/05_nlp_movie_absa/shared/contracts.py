"""Shared column-contract validation."""

def require_columns(frame: "DataFrame", required: set[str]) -> None:
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {', '.join(sorted(missing))}")
