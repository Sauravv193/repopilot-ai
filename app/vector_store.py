
import os
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models


VECTOR_SIZE = 768
DEFAULT_COLLECTION = "repopilot_code_chunks"


def get_qdrant_client() -> QdrantClient:
    url = os.getenv("QDRANT_URL", "").strip()
    api_key = os.getenv("QDRANT_API_KEY", "").strip()

    if not url or not api_key:
        raise ValueError(
            "Configure QDRANT_URL and QDRANT_API_KEY in .env first."
        )

    return QdrantClient(
        url=url,
        api_key=api_key,
        timeout=10,
    )


def get_collection_name() -> str:
    return os.getenv("QDRANT_COLLECTION", DEFAULT_COLLECTION).strip()


def ensure_collection(client: QdrantClient) -> str:
    collection_name = get_collection_name()

    if not collection_name:
        raise ValueError("QDRANT_COLLECTION cannot be empty.")

    if not client.collection_exists(collection_name=collection_name):
        client.create_collection(
            collection_name=collection_name,
            vectors_config=models.VectorParams(
                size=VECTOR_SIZE,
                distance=models.Distance.COSINE,
            ),
        )

    return collection_name


def upsert_embeddings(
    client: QdrantClient,
    repository_id: str,
    items: list[dict],
) -> int:
    """Persist embedded chunks and their source metadata."""
    if not repository_id.strip():
        raise ValueError("repository_id cannot be empty.")

    if not items:
        return 0

    points = []

    for item in items:
        vector = item.get("embedding")
        content = item.get("content")
        file_path = item.get("file_path")
        start_line = item.get("start_line")
        end_line = item.get("end_line")

        if not isinstance(content, str) or not content:
            raise ValueError("Every item must contain source content.")

        if not isinstance(file_path, str) or not file_path:
            raise ValueError("Every item must contain a file path.")

        if (
            not isinstance(start_line, int)
            or isinstance(start_line, bool)
            or not isinstance(end_line, int)
            or isinstance(end_line, bool)
            or start_line < 1
            or end_line < start_line
        ):
            raise ValueError("Invalid source line numbers.")

        if (
            not isinstance(vector, list)
            or len(vector) != VECTOR_SIZE
            or any(
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not __import__("math").isfinite(value)
                for value in vector
            )
        ):
            raise ValueError("Each embedding must be a finite 768-value vector.")

        stable_key = (
            f"{repository_id}|{file_path}|{start_line}|{content}"
        )
        point_id = str(uuid5(NAMESPACE_URL, stable_key))

        points.append(
            models.PointStruct(
                id=point_id,
                vector=[float(value) for value in vector],
                payload={
                    "repository_id": repository_id,
                    "file_path": file_path,
                    "start_line": start_line,
                    "end_line": end_line,
                    "content": content,
                    "chunk_index": item.get("chunk_index", 0),
                },
            )
        )

    collection_name = ensure_collection(client)

    client.upsert(
        collection_name=collection_name,
        points=points,
        wait=True,
    )

    return len(points)
