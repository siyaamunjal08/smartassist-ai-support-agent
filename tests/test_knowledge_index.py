from __future__ import annotations

from pathlib import Path

from smartassist_ai_support_agent.knowledge_index import (
    KnowledgeIndexer,
    KnowledgeRetriever,
)


def test_indexer_and_retriever_round_trip(tmp_path: Path):
    indexer = KnowledgeIndexer(sqlite_path=str(tmp_path / "knowledge.db"))
    retriever = KnowledgeRetriever(sqlite_path=str(tmp_path / "knowledge.db"))
    knowledge_dir = Path(__file__).resolve().parent.parent / "knowledge" / "sample_faq"

    indexed_count = indexer.index_directory(knowledge_dir)
    assert indexed_count == 6

    supported_cases = [
        ("reset password email forgot sign-in", "account_reset.md"),
        ("locked out after too many failed attempts", "account_reset.md"),
        ("keyboard shortcuts screen reader", "accessibility.md"),
        ("refund course withdrawal graded submission", "refunds.md"),
        ("duplicate charge receipt number billing date", "refunds.md"),
    ]

    for question, expected_source in supported_cases:
        result = retriever.search(question, limit=3)
        assert result.reason is None
        assert result.passages
        assert expected_source in Path(result.passages[0].source_path).name
        assert any(
            expected_source in Path(passage.source_path).name
            for passage in result.passages[:3]
        )

    no_evidence = retriever.search("What is the weather today?", limit=3)
    assert no_evidence.passages == []
    assert no_evidence.reason == "No indexed support document matched the question."
