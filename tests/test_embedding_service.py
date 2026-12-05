
from types import SimpleNamespace

import pytest

import app.embedding_service as embedding_service


class FakeModels:
    def __init__(self):
        self.calls = []

    def embed_content(self, *, model, contents, config):
        self.calls.append({
            "model": model,
            "contents": contents,
            "config": config,
        })

        return SimpleNamespace(
            embeddings=[
                SimpleNamespace(values=[0.1] * 768)
                for _ in contents
            ]
        )


class FakeClient:
    def __init__(self, api_key):
        self.api_key = api_key
        self.models = FakeModels()


def test_empty_input_returns_no_vectors(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def unexpected_client_call(**kwargs):
        raise AssertionError("Client should not be created for empty input.")

    monkeypatch.setattr(
        embedding_service.genai,
        "Client",
        unexpected_client_call,
    )

    assert embedding_service.embed_texts([]) == []


def test_texts_are_embedded_in_batches(monkeypatch):
    fake_client = FakeClient("test-key")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(
        embedding_service.genai,
        "Client",
        lambda api_key: fake_client,
    )

    vectors = embedding_service.embed_texts(
        ["function one", "function two", "function three"],
        batch_size=2,
    )

    assert len(vectors) == 3
    assert all(len(vector) == 768 for vector in vectors)
    assert len(fake_client.models.calls) == 2
    assert fake_client.models.calls[0]["contents"] == [
        "function one",
        "function two",
    ]
    assert fake_client.models.calls[1]["contents"] == ["function three"]


def test_blank_text_is_rejected():
    with pytest.raises(ValueError, match="non-empty"):
        embedding_service.embed_texts(["   "])


def test_oversized_text_is_rejected():
    with pytest.raises(ValueError, match="character limit"):
        embedding_service.embed_texts(["x" * 12_001])


def test_invalid_batch_size_is_rejected():
    with pytest.raises(ValueError, match="batch_size"):
        embedding_service.embed_texts(["hello"], batch_size=9)


def test_missing_api_key_is_rejected(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        embedding_service.embed_texts(["hello"])
