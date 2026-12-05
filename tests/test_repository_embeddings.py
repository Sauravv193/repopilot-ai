
import pytest

import app.repository_embeddings as repository_embeddings


def test_repository_chunks_are_linked_to_embeddings(monkeypatch):
    monkeypatch.setattr(
        repository_embeddings,
        "build_repository_chunks",
        lambda repo_path, max_chunks: {
            "repository_path": repo_path,
            "chunks_truncated": False,
            "chunks": [
                {
                    "chunk_index": 0,
                    "file_path": "app/main.py",
                    "start_line": 1,
                    "end_line": 2,
                    "content": "def main():\n    return 1",
                }
            ],
        },
    )

    captured = {}

    def fake_embed_texts(texts, task_type, batch_size):
        captured["texts"] = texts
        captured["task_type"] = task_type
        captured["batch_size"] = batch_size
        return [[0.25] * 768]

    monkeypatch.setattr(
        repository_embeddings,
        "embed_texts",
        fake_embed_texts,
    )

    result = repository_embeddings.embed_repository_chunks("sample-repo")

    assert result["chunk_count"] == 1
    assert result["embedding_dimensions"] == 768
    assert result["items"][0]["file_path"] == "app/main.py"
    assert result["items"][0]["start_line"] == 1
    assert len(result["items"][0]["embedding"]) == 768
    assert "File: app/main.py" in captured["texts"][0]
    assert captured["task_type"] == "RETRIEVAL_DOCUMENT"
    assert captured["batch_size"] == 5


def test_empty_repository_does_not_call_embedding_api(monkeypatch):
    monkeypatch.setattr(
        repository_embeddings,
        "build_repository_chunks",
        lambda repo_path, max_chunks: {
            "repository_path": repo_path,
            "chunks_truncated": False,
            "chunks": [],
        },
    )

    def unexpected_call(*args, **kwargs):
        raise AssertionError("Embedding should not run for an empty repository.")

    monkeypatch.setattr(repository_embeddings, "embed_texts", unexpected_call)

    result = repository_embeddings.embed_repository_chunks("empty-repo")

    assert result["chunk_count"] == 0
    assert result["items"] == []


def test_chunk_limit_is_enforced():
    with pytest.raises(ValueError, match="max_chunks"):
        repository_embeddings.embed_repository_chunks(
            "sample-repo",
            max_chunks=11,
        )


def test_mismatched_embedding_count_is_rejected(monkeypatch):
    monkeypatch.setattr(
        repository_embeddings,
        "build_repository_chunks",
        lambda repo_path, max_chunks: {
            "repository_path": repo_path,
            "chunks_truncated": False,
            "chunks": [
                {
                    "chunk_index": 0,
                    "file_path": "app/main.py",
                    "start_line": 1,
                    "end_line": 1,
                    "content": "print('hello')",
                }
            ],
        },
    )
    monkeypatch.setattr(
        repository_embeddings,
        "embed_texts",
        lambda *args, **kwargs: [],
    )

    with pytest.raises(ValueError, match="does not match"):
        repository_embeddings.embed_repository_chunks("sample-repo")
