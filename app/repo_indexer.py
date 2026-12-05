
from app.code_chunker import chunk_source
from app.repo_reader import iter_repository_contents


def build_repository_chunks(
    repo_path: str,
    max_chunks: int = 100,
    start_after: str | None = None,
    resume_file_path: str | None = None,
    start_chunk_index: int = 0,
) -> dict:
    """Build bounded chunks and provide a cursor for resuming."""

    if not 1 <= max_chunks <= 200:
        raise ValueError("max_chunks must be between 1 and 200.")

    if start_chunk_index < 0:
        raise ValueError("start_chunk_index cannot be negative.")

    if resume_file_path is None and start_chunk_index != 0:
        raise ValueError(
            "resume_file_path is required when start_chunk_index is nonzero."
        )

    chunks = []
    files_discovered = 0
    files_processed = 0
    characters_read = 0
    chunks_truncated = False
    last_processed_path = start_after
    next_cursor = None

    # Keep compatibility with existing tests that mock this function
    # with a one-argument lambda.
    if start_after is None:
        files = iter(iter_repository_contents(repo_path))
    else:
        files = iter(
            iter_repository_contents(repo_path, start_after=start_after)
        )

    resume_pending = resume_file_path is not None

    while True:
        file = next(files, None)
        if file is None:
            break

        files_discovered += 1
        file_path = file["path"]
        content = file["content"]

        file_chunks = chunk_source(
            source=content,
            file_path=file_path,
            max_chars=4000,
            overlap_lines=10,
            max_lines=100,
        )

        offset = 0

        if resume_pending:
            if file_path != resume_file_path:
                # Resume cursor refers to a later file.
                last_processed_path = file_path
                files_processed += 1
                characters_read += len(content)
                continue

            offset = start_chunk_index
            resume_pending = False

        characters_read += len(content)
        files_processed += 1

        if offset > len(file_chunks):
            raise ValueError(
                "start_chunk_index exceeds the number of chunks in the resume file."
            )

        available_slots = max_chunks - len(chunks)
        remaining_chunks = file_chunks[offset:]

        if len(remaining_chunks) > available_slots:
            chunks.extend(remaining_chunks[:available_slots])
            next_cursor = {
                "start_after": last_processed_path,
                "resume_file_path": file_path,
                "start_chunk_index": offset + available_slots,
            }
            chunks_truncated = True
            break

        chunks.extend(remaining_chunks)
        last_processed_path = file_path

        if len(chunks) == max_chunks:
            next_file = next(files, None)

            if next_file is not None:
                files_discovered += 1
                next_cursor = {
                    "start_after": last_processed_path,
                    "resume_file_path": next_file["path"],
                    "start_chunk_index": 0,
                }
                chunks_truncated = True

            break

    if resume_pending:
        raise ValueError(
            "resume_file_path was not found after the supplied start_after cursor."
        )

    return {
        "repository_path": repo_path,
        "files_discovered_by_reader": files_discovered,
        "files_processed": files_processed,
        "characters_read": characters_read,
        "chunk_count": len(chunks),
        "chunks_truncated": chunks_truncated,
        "last_processed_path": last_processed_path,
        "next_cursor": next_cursor,
        "chunks": chunks,
    }
