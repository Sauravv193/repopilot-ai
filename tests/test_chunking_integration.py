
from app.code_chunker import chunk_source


def test_chunks_from_realistic_python_file():
    source = "\n".join(
        [
            "class UserService:",
            "    def get_user(self, user_id):",
            "        if user_id is None:",
            "            raise ValueError('user_id is required')",
            "        return {'id': user_id}",
        ]
    )

    chunks = chunk_source(
        source,
        "app/services/user_service.py",
        max_chars=60,
        overlap_lines=1,
        max_lines=3,
    )

    assert len(chunks) > 1
    assert all(
        chunk["file_path"] == "app/services/user_service.py"
        for chunk in chunks
    )
    assert all(chunk["content"].strip() for chunk in chunks)
    assert chunks[0]["start_line"] == 1
    assert chunks[-1]["end_line"] == 5

    # Reconstructing the original text isn't the goal because chunks overlap,
    # but every original source line should appear in at least one chunk.
    combined_content = "\n".join(chunk["content"] for chunk in chunks)
    for line in source.splitlines():
        assert line in combined_content
