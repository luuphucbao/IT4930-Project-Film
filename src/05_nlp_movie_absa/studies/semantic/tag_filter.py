# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/tag_filter.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Lọc và chuẩn hóa kho tag MovieLens tầng Bronze bằng quy tắc mềm/cứng kết hợp chính sách ngoại lệ đã duyệt, chọn nhãn đại diện theo số người dùng duy nhất.
# ==============================================================================
"""Canonicalize delivered Bronze tags by distinct-user support, without editing sources."""
from __future__ import annotations
import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sys
import pandas as pd

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
    __package__ = "src.05_nlp_movie_absa.studies.semantic"
from ...shared.normalization import soft_normalize, hard_normalize
from .tag_policy import resolve_tag, policy_metadata


@dataclass
class FilterResult:
    events: pd.DataFrame
    variants: pd.DataFrame
    canonical_tags: pd.DataFrame
    rejected_variants: pd.DataFrame
    metrics: dict
    policy_audit: pd.DataFrame | None = None

    # Xuất các bảng tổng hợp biến thể, nhãn chuẩn, nhãn bị loại, tần suất phim-tag (ẩn user ID) và chỉ số lọc.
    def save(self, directory: Path):
        """Export aggregates; never export individual user IDs."""
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        if self.policy_audit is not None:
            self.policy_audit.to_csv(directory / "tag_policy_audit.csv", index=False)
        self.variants.to_parquet(directory / "tag_variants.parquet", index=False)
        self.canonical_tags.to_parquet(directory / "canonical_tags.parquet", index=False)
        self.rejected_variants.to_parquet(directory / "rejected_variants.parquet", index=False)
        groups = ["movielens_movie_id", "tag_key", "tag"]
        aggregate = self.events.groupby(groups, dropna=False).agg(
            event_count=("tag", "size"), distinct_user_count=("movielens_user_id", "nunique")).reset_index()
        aggregate.to_parquet(directory / "movie_tag_counts.parquet", index=False)
        (directory / "filter_metrics.json").write_text(
            json.dumps(self.metrics, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


# [P05-TAG-CANONICAL] Chuẩn hóa 2M nhãn MovieLens (NFKC + tag_policy.csv), chọn đại diện theo hợp số người dùng duy nhất
def filter_tags(events: pd.DataFrame) -> FilterResult:
    """One representative per hard key; retain event multiplicity and original text.

    Users repeated across movies/events count once per soft variant. Support for
    a key is the union of its users, never the sum of variant user counts.
    Soft/hard normalization uses fixed base rules plus reviewed policy overrides. Representative selection uses
    distinct-user statistics from the entire input snapshot, before downstream
    movie splits. This dictionary scope does not itself define the learning
    protocol of the downstream models.
    """
    required = {"tag", "movielens_user_id", "movielens_movie_id"}
    missing = required - set(events.columns)
    if missing:
        raise ValueError(f"Bronze tags missing columns: {sorted(missing)}")
    if {"tag_original", "tag_soft", "tag_key"} & set(events.columns):
        raise ValueError("Expected raw tag events, not an already filtered table")
    frame = events.copy()
    mapping = {value: soft_normalize(value) for value in frame.tag.dropna().unique()}
    frame["tag_soft"] = frame.tag.map(mapping).fillna("")
    # Resolve each distinct string once; preserve original tag_soft for support.
    resolutions = {value: resolve_tag(value) for value in frame.tag_soft.unique()}
    frame["tag_key"] = frame.tag_soft.map({s: rule[0] for s, rule in resolutions.items()})
    forced = {}
    for key, display, _ in resolutions.values():
        if display is not None:
            if key in forced and forced[key] != display:
                raise ValueError(f'Conflicting reviewed display labels for {key}')
            forced[key] = display
    rejected = (frame[frame.tag_key.eq("")].groupby("tag_soft", dropna=False).size()
                .reset_index(name="event_count"))
    rejected["reason"] = "empty_after_hard_normalization"
    kept = frame.loc[frame.tag_key.ne("")].copy()
    variants = kept.groupby(["tag_key", "tag_soft"], sort=True).agg(
        distinct_user_count=("movielens_user_id", "nunique"),
        event_count=("tag", "size")).reset_index()
    ranked = variants.sort_values(
        ["tag_key", "distinct_user_count", "event_count", "tag_soft"],
        ascending=[True, False, False, True], kind="stable")
    winners = ranked.drop_duplicates("tag_key")[["tag_key", "tag_soft", "distinct_user_count"]].rename(
        columns={"tag_soft": "tag", "distinct_user_count": "representative_user_count"})
    # Ranking still selects a source variant; a reviewed display can override its
    # spelling without pooling/double-counting variant-level distinct users.
    winners["tag_selected_by_support"] = winners["tag"]
    winners["tag"] = [forced.get(key, label) for key, label in zip(winners.tag_key, winners.tag)]
    winners["representative_policy"] = winners.tag_key.map(
        lambda key: "reviewed_override" if key in forced else "distinct_user_support")
    support = kept.groupby("tag_key").agg(
        distinct_user_count=("movielens_user_id", "nunique"),
        event_count=("tag", "size"), variant_count=("tag_soft", "nunique")).reset_index()
    canonical = winners.merge(support, on="tag_key", validate="one_to_one").sort_values("tag_key").reset_index(drop=True)
    variants = variants.merge(canonical[["tag_key", "tag"]], on="tag_key", validate="many_to_one")
    variants["is_representative"] = variants.tag_soft.eq(variants.tag)
    variants["tag_key_before_policy"] = variants.tag_soft.map(hard_normalize)
    audit = pd.DataFrame([
        {"tag_soft": soft, "tag_key_before_policy": hard_normalize(soft),
         "tag_key": key, "forced_representative": display, "policy_action": reason}
        for soft, (key, display, reason) in resolutions.items() if reason != 'default'
    ], columns=["tag_soft", "tag_key_before_policy", "tag_key", "forced_representative", "policy_action"])
    kept = kept.rename(columns={"tag": "tag_original"}).merge(
        canonical[["tag_key", "tag"]], on="tag_key", how="left", validate="many_to_one", sort=False)
    metrics = {
        "input_events": len(events), "retained_events": len(kept),
        "rejected_events": int(frame.tag_key.eq("").sum()),
        "raw_unique_tags": int(events.tag.nunique()), "soft_unique_tags": int(frame.tag_soft.nunique()),
        "valid_soft_variants": len(variants), "canonical_keys": len(canonical),
        "keys_with_multiple_variants": int(canonical.variant_count.gt(1).sum()),
        "events_with_unknown_user": int(kept.movielens_user_id.isna().sum()),
        "soft_normalization": "Unicode NFKC, casefold, strip and collapse Unicode whitespace",
        "hard_normalization": "Unicode alphanumeric base key; reviewed splits/aliases and FilmAffinity rules override grouping",
        "tag_policy": policy_metadata(),
        "policy_affected_soft_variants": len(audit),
        "ranking": "distinct users DESC, event count DESC, soft tag ASC",
        "support_policy": "distinct users per soft variant; key support is union; null user IDs excluded",
        "dictionary_scope": "entire input Bronze snapshot; representatives selected by distinct-user counts before downstream movie train/test split",
    }
    return FilterResult(kept, variants.reset_index(drop=True), canonical, rejected, metrics, audit)


# Đọc tệp Parquet tag Bronze, chạy chuẩn hóa filter_tags và bổ sung siêu dữ liệu dung lượng cùng mã băm SHA-256 nguồn.
def filter_bronze_tags(path: Path) -> FilterResult:
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Missing Bronze tag Parquet: {path}")
    result = filter_tags(pd.read_parquet(path))
    result.metrics.update(source_file=path.name, source_bytes=path.stat().st_size,
                          source_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    return result


# Phân tích tham số dòng lệnh, chạy bộ lọc tag Bronze và lưu toàn bộ artifact chuẩn hóa ra thư mục đích.
def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[4]
    parser.add_argument("--input", type=Path, default=root / "data/01_bronze/bronze_raw_movielens_tags.parquet")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parents[2] / "outputs/tag_filter")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    result = filter_bronze_tags(args.input)
    result.save(args.output_dir)
    print(json.dumps(result.metrics, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
