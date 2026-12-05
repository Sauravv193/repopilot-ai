
import hashlib
from pathlib import Path

from qdrant_client import models

from app.embedding_service import embed_texts
from app.vector_store import get_collection_name, get_qdrant_client



def search_repository(
    repo_path: str,
    question: str,
    limit: int = 5,
) -> dict:
    """Search stored repository chunks and reduce redundant results."""
    if not question.strip():
        raise ValueError("Please provide a search question.")

    if len(question) > 2000:
        raise ValueError("The search question must be under 2,000 characters.")

    if not 1 <= limit <= 5:
        raise ValueError("limit must be between 1 and 5.")

    root = Path(repo_path).resolve()
    if not root.is_dir():
        raise ValueError("Repository path is not a valid directory.")

    repository_id = hashlib.sha256(
        str(root).encode("utf-8")
    ).hexdigest()

    query_vector = embed_texts(
        [question],
        task_type="RETRIEVAL_QUERY",
        batch_size=1,
    )[0]

    client = get_qdrant_client()
    collection_name = get_collection_name()

    if not client.collection_exists(collection_name=collection_name):
        raise ValueError(
            "No stored embeddings found. Store repository embeddings first."
        )

    
    if hasattr(client, "create_payload_index"):
        client.create_payload_index(
            collection_name=collection_name,
            field_name="repository_id",
            field_schema=models.PayloadSchemaType.KEYWORD,
            wait=True,
        )

    # Retrieve extra candidates so redundant results can be skipped.
    response = client.query_points(
        collection_name=collection_name,
        query=query_vector,
        query_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="repository_id",
                    match=models.MatchValue(value=repository_id),
                )
            ]
        ),
        limit=limit,
        with_payload=True,
        with_vectors=False,
    )

    results = []
    file_counts = {}

    for point in response.points:
        payload = point.payload or {}
        file_path = payload.get("file_path")
        start_line = payload.get("start_line")
        end_line = payload.get("end_line")

        # Skip incomplete records that cannot be cited reliably.
        if (
            not file_path
            or not isinstance(start_line, int)
            or not isinstance(end_line, int)
            or start_line < 1
            or end_line < start_line
            or not payload.get("content")
        ):
            continue

        # Keep no more than two chunks from one file.
        if file_counts.get(file_path, 0) >= 2:
            continue

        # Skip chunks that substantially overlap an already selected
        # chunk from the same file.
        is_redundant = False

        for existing in results:
            if existing["file_path"] != file_path:
                continue

            overlap = max(
                0,
                min(end_line, existing["end_line"])
                - max(start_line, existing["start_line"])
                + 1,
            )

            current_length = end_line - start_line + 1
            existing_length = (
                existing["end_line"] - existing["start_line"] + 1
            )

            if overlap / min(current_length, existing_length) >= 0.5:
                is_redundant = True
                break

        if is_redundant:
            continue

        results.append({
            "file_path": file_path,
            "start_line": start_line,
            "end_line": end_line,
            "content": payload["content"],
            "score": point.score,
        })

        file_counts[file_path] = file_counts.get(file_path, 0) + 1

        if len(results) >= limit:
            break

    return {
        "repository_id": repository_id,
        "question": question,
        "result_count": len(results),
        "results": results,
    }
