
import hashlib
from pathlib import Path

from app.repository_embeddings import embed_repository_chunks
from app.vector_store import get_qdrant_client, upsert_embeddings


MAX_STORED_CHUNKS_PER_REQUEST = 10


def store_repository_embeddings(
    repo_path: str,
    max_chunks: int = 10,
    start_after: str | None = None,
    resume_file_path: str | None = None,
    start_chunk_index: int = 0,
) -> dict:
    """Embed and store a bounded batch of repository chunks."""

    if not 1 <= max_chunks <= MAX_STORED_CHUNKS_PER_REQUEST:
        raise ValueError(
            "max_chunks must be between 1 and "
            f"{MAX_STORED_CHUNKS_PER_REQUEST}."
        )

    root = Path(repo_path).resolve()

    if not root.is_dir():
        raise ValueError("Repository path is not a valid directory.")

    repository_id = hashlib.sha256(
        str(root).encode("utf-8")
    ).hexdigest()

    # Preserve compatibility with existing callers and tests.
    if (
        start_after is None
        and resume_file_path is None
        and start_chunk_index == 0
    ):
        embedded = embed_repository_chunks(
            repo_path=str(root),
            max_chunks=max_chunks,
        )
    else:
        embedded = embed_repository_chunks(
            repo_path=str(root),
            max_chunks=max_chunks,
            start_after=start_after,
            resume_file_path=resume_file_path,
            start_chunk_index=start_chunk_index,
        )

    # Empty batches have nothing to save.
    if not embedded["items"]:
        return {
            "repository_id": repository_id,
            "chunks_saved": 0,
            "chunks_truncated": embedded["chunks_truncated"],
            "embedding_dimensions": 768,
            "last_processed_path": embedded.get("last_processed_path"),
            "next_cursor": embedded.get("next_cursor"),
        }

    client = get_qdrant_client()

    # If this raises an exception, no successful result or cursor is returned.
    saved_count = upsert_embeddings(
        client=client,
        repository_id=repository_id,
        items=embedded["items"],
    )

    if saved_count != len(embedded["items"]):
        raise RuntimeError(
            "Qdrant did not confirm saving every embedding in the batch."
        )

    # Return the cursor only after the full batch has been saved.
    return {
        "repository_id": repository_id,
        "chunks_saved": saved_count,
        "chunks_truncated": embedded["chunks_truncated"],
        "embedding_dimensions": 768,
        "last_processed_path": embedded.get("last_processed_path"),
        "next_cursor": embedded.get("next_cursor"),
    }
