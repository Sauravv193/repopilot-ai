
from types import SimpleNamespace

import pytest

import app.semantic_search as semantic_search


def setup_search_mocks(monkeypatch, tmp_path):
    repo = tmp_path / "sample-repo"
    repo.mkdir()

    monkeypatch.setattr(
        semantic_search,
        "embed_texts",
        lambda texts, task_type, batch_size: [[0.1] * 768],
    )
    monkeypatch.setattr(
        semantic_search,
        "get_collection_name",
        lambda: "test_chunks",
    )

    class FakeClient:
        def collection_exists(self, collection_name):
            return True

        def query_points(self, **kwargs):
            assert kwargs["collection_name"] == "test_chunks"
            assert kwargs["limit"] == 2
            assert kwargs["with_payload"] is True
            assert kwargs["with_vectors"] is False
            assert kwargs["query_filter"].must[0].key == "repository_id"

            return SimpleNamespace(
                points=[
                    SimpleNamespace(
                        score=0.91,
                        payload={
                            "file_path": "app/auth.py",
                            "start_line": 10,
                            "end_line": 14,
                            "content": "def authenticate():\n    pass",
                        },
                    )
                ]
            )

    monkeypatch.setattr(
        semantic_search,
        "get_qdrant_client",
        lambda: FakeClient(),
    )

    return repo


def test_search_returns_source_metadata(monkeypatch, tmp_path):
    repo = setup_search_mocks(monkeypatch, tmp_path)

    result = semantic_search.search_repository(
        str(repo),
        "Where is authentication handled?",
        limit=2,
    )

    assert result["result_count"] == 1
    assert result["results"][0]["file_path"] == "app/auth.py"
    assert result["results"][0]["start_line"] == 10
    assert result["results"][0]["score"] == 0.91


def test_empty_question_is_rejected():
    with pytest.raises(ValueError, match="search question"):
        semantic_search.search_repository(".", "   ")


def test_invalid_result_limit_is_rejected():
    with pytest.raises(ValueError, match="limit"):
        semantic_search.search_repository(".", "Find authentication", limit=6)


def test_missing_collection_is_reported(monkeypatch, tmp_path):
    repo = tmp_path / "sample-repo"
    repo.mkdir()

    monkeypatch.setattr(
        semantic_search,
        "embed_texts",
        lambda *args, **kwargs: [[0.1] * 768],
    )
    monkeypatch.setattr(
        semantic_search,
        "get_collection_name",
        lambda: "missing_collection",
    )

    class FakeClient:
        def collection_exists(self, collection_name):
            return False

    monkeypatch.setattr(
        semantic_search,
        "get_qdrant_client",
        lambda: FakeClient(),
    )

    with pytest.raises(ValueError, match="Store repository embeddings"):
        semantic_search.search_repository(
            str(repo),
            "Find authentication",
        )
