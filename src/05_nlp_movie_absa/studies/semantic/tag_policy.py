# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/tag_policy.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Áp dụng các ngoại lệ chuẩn hóa tag đã được kiểm duyệt từ tag_policy.csv và quy tắc chuẩn hóa điểm FilmAffinity trên nền quy tắc mềm/cứng.
# ==============================================================================
"""Reviewed exceptions layered over fixed soft/hard normalization.

Raw soft variants stay intact for support counts and audit. Only their grouping
key and final display representative change. Namespaced keys cannot collide with
ordinary alphanumeric hard keys. Unresolved context/alias proposals stay unchanged.
"""
from functools import lru_cache
import hashlib
from pathlib import Path
import re
from decimal import Decimal, InvalidOperation

import pandas as pd
from ...shared.normalization import hard_normalize

POLICY_FILE = Path(__file__).with_name('tag_policy.csv')
FILMAFFINITY = re.compile(r'^(\d+(?:[.,]\d+)?)\s*[- ]\s*filmaffinity$')
VERSION = 'p05_reviewed_tag_policy_v1'


# Đọc và lưu đệm từ điển quy tắc ngoại lệ (split_group, normalize_spelling, repair_encoding) từ tệp tag_policy.csv.
@lru_cache(maxsize=1)
def reviewed_rules():
    rows = pd.read_csv(POLICY_FILE, keep_default_na=False)
    rules = {}
    for row in rows.itertuples():
        if row.action == 'split_group':
            target = row.proposed_key_override
            if not target:
                raise ValueError(f'Missing split key: {row.tag_soft}')
            key = target if target == row.tag_key else 'p05review:' + target
            display = None  # Keep normal distinct-user ranking inside each split.
        elif row.action == 'normalize_spelling':
            display = row.proposed_tag
            if not display:
                raise ValueError(f'Empty spelling correction: {row.tag_soft}')
            key = hard_normalize(display)
        elif row.action == 'repair_encoding':
            # Explicit user decision: preserve current representative exactly.
            key, display = row.tag_key, row.current_representative
        else:
            continue  # No concrete replacement proposed for context/alias review.
        rules[row.tag_soft] = (key, display, row.action)
    return rules


# Phân giải một tag chuẩn hóa mềm thành bộ (khóa gom nhóm, nhãn hiển thị bắt buộc nếu có, lý do áp dụng quy tắc).
def resolve_tag(soft):
    """Return (key, optional forced display, reason) for one original soft tag."""
    match = FILMAFFINITY.fullmatch(soft)
    if match:
        raw = match.group(1).replace(',', '.')
        try:
            score = Decimal(raw)
        except InvalidOperation:
            score = Decimal(-1)
        if '.' not in raw and score > 10 and score <= 100:
            score /= 10  # User-defined 1–10 scale: 55 means 5.5, not 55/100.
        if 1 <= score <= 10:
            text = format(score.normalize(), 'f')
            return f'p05review:filmaffinity:{text}', f'{text}-filmaffinity', 'filmaffinity_1_to_10'
    return reviewed_rules().get(soft, (hard_normalize(soft), None, 'default'))


# Trả về siêu dữ liệu phiên bản, mã băm SHA-256 của tag_policy.csv và mô tả các chính sách chuẩn hóa đang áp dụng.
def policy_metadata():
    return {'version': VERSION, 'file': POLICY_FILE.name,
            'sha256': hashlib.sha256(POLICY_FILE.read_bytes()).hexdigest(),
            'encoding_policy': 'preserve current representative from reviewed snapshot',
            'unresolved_context_and_alias_policy': 'retain existing grouping and representative selection',
            'filmaffinity_policy': '1–10; comma decimal accepted; integers 11–100 divided by 10; invalid scores left unchanged',
            'protected_key_namespace': 'p05review:'}
