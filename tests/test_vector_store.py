
from types import SimpleNamespace

import pytest

import app.vector_store as vector_store


class FakeQdrantClient:
    def __init__(self, collection_exists=False):
        self.exists = collection_exists
        self.created = []
        self.upsert_calls = []

    def collection_exists(self, collection_name):
        return self.exists

    def create_collection(self, **kwargs):
        self.created.append(kwargs)
        self.exists = True

    def upsert(self, **kwargs):
        self.upsert_calls.append(kwargs)


def sample_item():
    return {
        "chunk_index": 0,
        "file_path": "app/main.py",
        "start_line": 1,
        "end_line": 2,
        "content": "def main():\n    return 1",
        "embedding": [0.1] * 768,
    }


def test_missing_cloud_configuration_is_rejected(monkeypatch):
    monkeypatch.delenv("QDRANT_URL", raising=False)
    monkeypatch.delenv("QDRANT_API_KEY", raising=False)

    with pytest.raises(ValueError, match="QDRANT_URL"):
        vector_store.get_qdrant_client()


def test_collection_is_created_when_missing(monkeypatch):
    monkeypatch.setenv("QDRANT_COLLECTION", "test_chunks")
    client = FakeQdrantClient()

    name = vector_store.ensure_collection(client)

    assert name == "test_chunks"
    assert len(client.created) == 1
    assert client.created[0]["vectors_config"].size == 768


def test_existing_collection_is_reused(monkeypatch):
    monkeypatch.setenv("QDRANT_COLLECTION", "test_chunks")
    client = FakeQdrantClient(collection_exists=True)

    vector_store.ensure_collection(client)

    assert client.created == []


def test_embedding_is_saved_with_source_metadata(monkeypatch):
    monkeypatch.setenv("QDRANT_COLLECTION", "test_chunks")
    client = FakeQdrantClient()

    saved = vector_store.upsert_embeddings(
        client,
        "sample-repo",
        [sample_item()],
    )

    assert saved == 1
    point = client.upsert_calls[0]["points"][0]
    assert point.payload["repository_id"] == "sample-repo"
    assert point.payload["file_path"] == "app/main.py"
    assert point.payload["start_line"] == 1
    assert len(point.vector) == 768


def test_invalid_vector_is_rejected():
    item = sample_item()
    item["embedding"] = [0.1, 0.2]

    with pytest.raises(ValueError, match="768-value"):
        vector_store.upsert_embeddings(
            FakeQdrantClient(),
            "sample-repo",
            [item],
        )


def test_empty_items_do_not_contact_qdrant():
    client = FakeQdrantClient()

    assert vector_store.upsert_embeddings(client, "sample-repo", []) == 0
    assert client.created == []
    assert client.upsert_calls == []
