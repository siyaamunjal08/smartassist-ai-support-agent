from __future__ import annotations

from pathlib import Path

import pytest

from smartassist_ai_support_agent.knowledge_index import KnowledgeIndexer, KnowledgeRetriever


@pytest.fixture()
def sample_knowledge_dir() -> Path:
    return Path("knowledge/sample_faq")


def test_indexing_is_repeatable(tmp_path: Path, sample_knowledge_dir: Path) -> None:
    db_path = tmp_path / "knowledge.db"
    indexer = KnowledgeIndexer(str(db_path))

    first_count = indexer.index_directory(sample_knowledge_dir)
    second_count = indexer.index_directory(sample_knowledge_dir)

    assert first_count == second_count
    retriever = KnowledgeRetriever(str(db_path))
    result = retriever.search("How do I reset my password?")
    assert result.reason is None
    assert len(result.passages) >= 1


def test_known_questions_rank_expected_passages(tmp_path: Path, sample_knowledge_dir: Path) -> None:
    db_path = tmp_path / "knowledge.db"
    KnowledgeIndexer(str(db_path)).index_directory(sample_knowledge_dir)

    result = KnowledgeRetriever(str(db_path)).search("duplicate payment refund")

    assert result.reason is None
    assert result.passages[0].title == "Refunds"
    assert result.passages[0].section == "Payment updates"
    assert result.passages[0].source_path.endswith("refunds.md")
    assert "duplicate charge" in result.passages[0].passage


def test_citation_metadata_is_preserved(tmp_path: Path, sample_knowledge_dir: Path) -> None:
    db_path = tmp_path / "knowledge.db"
    KnowledgeIndexer(str(db_path)).index_directory(sample_knowledge_dir)

    result = KnowledgeRetriever(str(db_path)).search("account locked after failed sign-ins")

    passage = result.passages[0]
    assert passage.title == "Account Reset"
    assert passage.source_path.endswith("account_reset.md")
    assert passage.section == "Locked account"
    assert "five failed sign-in attempts" in passage.passage


def test_unsupported_questions_return_empty_reason(tmp_path: Path, sample_knowledge_dir: Path) -> None:
    db_path = tmp_path / "knowledge.db"
    KnowledgeIndexer(str(db_path)).index_directory(sample_knowledge_dir)

    result = KnowledgeRetriever(str(db_path)).search("What is the weather today?")

    assert result.passages == []
    assert result.reason == "No indexed support document matched the question."
