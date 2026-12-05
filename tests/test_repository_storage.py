
import pytest

import app.repository_storage as repository_storage


def test_storage_pipeline_saves_embedded_chunks(monkeypatch, tmp_path):
    repo = tmp_path / "sample-repo"
    repo.mkdir()

    monkeypatch.setattr(
        repository_storage,
        "embed_repository_chunks",
        lambda repo_path, max_chunks: {
            "items": [{"file_path": "main.py", "embedding": [0.1] * 768}],
            "chunks_truncated": False,
        },
    )

    captured = {}

    def fake_upsert(client, repository_id, items):
        captured["repository_id"] = repository_id
        captured["items"] = items
        return len(items)

    monkeypatch.setattr(
        repository_storage,
        "get_qdrant_client",
        lambda: object(),
    )
    monkeypatch.setattr(
        repository_storage,
        "upsert_embeddings",
        fake_upsert,
    )

    result = repository_storage.store_repository_embeddings(str(repo))

    assert result["chunks_saved"] == 1
    assert result["chunks_truncated"] is False
    assert len(captured["repository_id"]) == 64
    assert captured["items"][0]["file_path"] == "main.py"


def test_invalid_repository_path_is_rejected(tmp_path):
    missing = tmp_path / "does-not-exist"

    with pytest.raises(ValueError, match="valid directory"):
        repository_storage.store_repository_embeddings(str(missing))


def test_empty_repository_does_not_connect_to_qdrant(monkeypatch, tmp_path):
    repo = tmp_path / "empty-repo"
    repo.mkdir()

    monkeypatch.setattr(
        repository_storage,
        "embed_repository_chunks",
        lambda repo_path, max_chunks: {
            "items": [],
            "chunks_truncated": False,
        },
    )

    def unexpected_call():
        raise AssertionError("Qdrant should not be contacted.")

    monkeypatch.setattr(
        repository_storage,
        "get_qdrant_client",
        unexpected_call,
    )

    result = repository_storage.store_repository_embeddings(str(repo))

    assert result["chunks_saved"] == 0


def test_storage_chunk_limit_is_enforced(tmp_path):
    with pytest.raises(ValueError, match="between 1 and 10"):
        repository_storage.store_repository_embeddings(
            str(tmp_path),
            max_chunks=11,
        )

def test_qdrant_failure_does_not_return_successful_checkpoint(
    monkeypatch, tmp_path
):
    repo = tmp_path / "sample-repo"
    repo.mkdir()

    monkeypatch.setattr(
        repository_storage,
        "embed_repository_chunks",
        lambda repo_path, max_chunks: {
            "items": [
                {
                    "file_path": "main.py",
                    "embedding": [0.1] * 768,
                }
            ],
            "chunks_truncated": True,
            "next_cursor": {
                "start_after": None,
                "resume_file_path": "main.py",
                "start_chunk_index": 1,
            },
        },
    )

    monkeypatch.setattr(
        repository_storage,
        "get_qdrant_client",
        lambda: object(),
    )

    def fail_upsert(client, repository_id, items):
        raise RuntimeError("Simulated Qdrant failure")

    monkeypatch.setattr(
        repository_storage,
        "upsert_embeddings",
        fail_upsert,
    )

    import pytest

    with pytest.raises(RuntimeError, match="Simulated Qdrant failure"):
        repository_storage.store_repository_embeddings(str(repo))
