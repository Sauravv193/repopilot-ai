
from app.embedding_service import embed_texts
from app.repo_indexer import build_repository_chunks


MAX_EMBEDDING_CHUNKS = 10


def embed_repository_chunks(
    repo_path: str,
    max_chunks: int = MAX_EMBEDDING_CHUNKS,
    start_after: str | None = None,
    resume_file_path: str | None = None,
    start_chunk_index: int = 0,
) -> dict:
    """Create embeddings for a bounded batch of repository chunks."""

    if not 1 <= max_chunks <= MAX_EMBEDDING_CHUNKS:
        raise ValueError(
            f"max_chunks must be between 1 and {MAX_EMBEDDING_CHUNKS}."
        )

    # Preserve compatibility with existing tests and callers.
    if (
        start_after is None
        and resume_file_path is None
        and start_chunk_index == 0
    ):
        indexed = build_repository_chunks(
            repo_path=repo_path,
            max_chunks=max_chunks,
        )
    else:
        indexed = build_repository_chunks(
            repo_path=repo_path,
            max_chunks=max_chunks,
            start_after=start_after,
            resume_file_path=resume_file_path,
            start_chunk_index=start_chunk_index,
        )

    chunks = indexed["chunks"]

    result = {
        "repository_path": repo_path,
        "chunk_count": 0,
        "embedding_dimensions": 768,
        "chunks_truncated": indexed["chunks_truncated"],
        "last_processed_path": indexed.get("last_processed_path"),
        "next_cursor": indexed.get("next_cursor"),
        "items": [],
    }

    if not chunks:
        return result

    texts = [
        (
            f"File: {chunk['file_path']}\n"
            f"Lines: {chunk['start_line']}-{chunk['end_line']}\n\n"
            f"{chunk['content']}"
        )
        for chunk in chunks
    ]

    vectors = embed_texts(
        texts,
        task_type="RETRIEVAL_DOCUMENT",
        batch_size=5,
    )

    if len(vectors) != len(chunks):
        raise ValueError(
            "The number of embeddings does not match the chunks."
        )

    items = []

    for chunk, vector in zip(chunks, vectors):
        items.append({
            "chunk_index": chunk["chunk_index"],
            "file_path": chunk["file_path"],
            "start_line": chunk["start_line"],
            "end_line": chunk["end_line"],
            "content": chunk["content"],
            "embedding": vector,
        })

    result["chunk_count"] = len(items)
    result["items"] = items

    return result
