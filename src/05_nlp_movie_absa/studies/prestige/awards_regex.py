# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/prestige/awards_regex.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Bộ phân tích regex thận trọng cho chuỗi giải thưởng OMDb, bảo toàn giá trị thiếu/mơ hồ và đánh giá độ khớp theo trường.
# ==============================================================================
"""Conservative extraction baseline; does not perform Oscar entity resolution."""
from __future__ import annotations
import re
import pandas as pd

# Giữ Oscar và generic counts riêng để tránh cộng trùng giải thưởng.
PATTERNS = {
    "oscar_wins": r"\bWon\s+(\d+)\s+Oscars?\b",
    "oscar_nominations": r"\bNominated\s+for\s+(\d+)\s+Oscars?\b",
    "generic_wins": r"\b(\d+)\s+wins?\b",
    "generic_nominations": r"\b(\d+)\s+nominations?\b",
}


# [P05-AWARDS-NULLSAFE] Bóc tách giải Oscar & giải thưởng chung bằng regex bảo toàn NULL != 0 và cách ly chuỗi mơ hồ (ambiguous)
def parse_awards_text(value):
    """Parse một chuỗi OMDb; không biết số lượng thì giữ None, không điền 0."""
    result = {name: None for name in PATTERNS}
    if pd.isna(value) or str(value).strip().casefold() in {"", "n/a", "none"}:
        return dict(result, parse_status="missing")
    ambiguous = False
    for name, pattern in PATTERNS.items():
        matches = re.findall(pattern, str(value), re.I)
        if len(matches) == 1:
            result[name] = int(matches[0])
        elif len(matches) > 1:
            ambiguous = True
    # Nhiều matches không được cộng/chọn tùy tiện; cần người kiểm tra.
    if ambiguous:
        status = "ambiguous"
    elif any(value is not None for value in result.values()):
        status = "partial"
    else:
        status = "unparsed"
    return dict(result, parse_status=status)


# Áp dụng parse_awards_text lên cột awards_raw của DataFrame và gắn các cột đếm kiểu Int64 cùng trạng thái parse_status.
def parse_awards(frame):
    """Giữ cột nguồn, bổ sung counts nullable Int64 và parse_status."""
    if "awards_raw" not in frame:
        raise ValueError("Awards data requires awards_raw")
    base = frame.reset_index(drop=True)
    extracted = pd.DataFrame([parse_awards_text(v) for v in base.awards_raw],
                             columns=list(PATTERNS) + ["parse_status"])
    for column in PATTERNS:
        extracted[column] = extracted[column].astype("Int64")
    return pd.concat([base, extracted], axis=1)


# Đánh giá tỷ lệ khớp chính xác theo từng trường số lượng giải thưởng trên tập nhãn kiểm định thủ công.
def evaluate_awards(annotations=None):
    """Exact-match theo từng field có nhãn thủ công, không dùng Wikipedia làm gold."""
    if annotations is None:
        return {"status": "NOT_EVALUATED", "reason": "Need human-checked counts; source disagreement is not parser accuracy"}
    annotations = annotations.reset_index(drop=True)
    parsed = parse_awards(annotations[["awards_raw"]])
    result = {}
    for name in PATTERNS:
        if name in annotations:
            # Null trong annotation nghĩa là chưa gán nhãn, khác với nhãn số 0.
            valid = annotations[name].notna()
            correct = parsed.loc[valid, name].eq(annotations.loc[valid, name])
            result[name] = {"labeled_rows": int(valid.sum()),
                            "exact_match": float(correct.fillna(False).mean()) if valid.any() else None}
    if not result:
        raise ValueError("Awards annotation CSV needs at least one count field: " + ", ".join(PATTERNS))
    return {"status": "EVALUATED", "fields": result}
