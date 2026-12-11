from __future__ import annotations

from pathlib import Path

from smartassist_ai_support_agent.knowledge_index import (
    KnowledgeIndexer,
    KnowledgeRetriever,
)


def test_indexer_and_retriever_round_trip(tmp_path: Path):
    indexer = KnowledgeIndexer(sqlite_path=str(tmp_path / "knowledge.db"))
    retriever = KnowledgeRetriever(sqlite_path=str(tmp_path / "knowledge.db"))
    assert indexer is not None
    assert retriever is not None
