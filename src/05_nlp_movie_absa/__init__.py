"""P05: independent semantic, sentiment and cinematic prestige studies."""
__all__ = ["AwardsKnowledgeExtractor", "filter_bronze_tags", "filter_tags"]


def __getattr__(name):
    if name == "AwardsKnowledgeExtractor":
        from .studies.prestige.awards_knowledge import AwardsKnowledgeExtractor
        return AwardsKnowledgeExtractor
    if name in {"filter_bronze_tags", "filter_tags"}:
        from .studies.semantic import tag_filter
        return getattr(tag_filter, name)
    raise AttributeError(name)
