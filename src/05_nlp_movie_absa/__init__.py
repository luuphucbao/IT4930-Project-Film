# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/__init__.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Điểm khởi tạo gói P05, cung cấp cơ chế nạp lười các thành phần lọc tag và trích xuất tri thức giải thưởng.
# ==============================================================================
"""P05: independent semantic, sentiment and cinematic prestige studies."""
__all__ = ["AwardsKnowledgeExtractor", "filter_bronze_tags", "filter_tags"]


# Nạp lười lớp trích xuất giải thưởng và hàm lọc tag khi được truy cập từ gói gốc.
def __getattr__(name):
    if name == "AwardsKnowledgeExtractor":
        from .studies.prestige.awards_knowledge import AwardsKnowledgeExtractor
        return AwardsKnowledgeExtractor
    if name in {"filter_bronze_tags", "filter_tags"}:
        from .studies.semantic import tag_filter
        return getattr(tag_filter, name)
    raise AttributeError(name)
