
from app.code_chunker import chunk_source


def test_empty_source_returns_no_chunks():
    assert chunk_source("", "example.py") == []


def test_small_source_keeps_line_numbers_and_path():
    source = "def greet():\n    return 'hello'"

    chunks = chunk_source(source, "src/example.py")

    assert len(chunks) == 1
    assert chunks[0]["file_path"] == "src/example.py"
    assert chunks[0]["start_line"] == 1
    assert chunks[0]["end_line"] == 2
    assert chunks[0]["content"] == source


def test_large_source_creates_overlapping_chunks():
    source = "\n".join(f"line_{i}" for i in range(1, 11))

    chunks = chunk_source(
        source,
        "example.py",
        max_chars=100,
        overlap_lines=2,
        max_lines=4,
    )

    assert len(chunks) > 1
    assert chunks[0]["end_line"] == 4
    assert chunks[1]["start_line"] == 3
    assert chunks[0]["content"].splitlines()[-2:] == (
        chunks[1]["content"].splitlines()[:2]
    )


def test_long_line_is_split_to_respect_character_limit():
    source = "x" * 25

    chunks = chunk_source(
        source,
        "example.py",
        max_chars=10,
        overlap_lines=0,
        max_lines=5,
    )

    assert [len(chunk["content"]) for chunk in chunks] == [10, 10, 5]
    assert all(chunk["start_line"] == 1 for chunk in chunks)


def test_invalid_chunk_settings_are_rejected():
    import pytest

    with pytest.raises(ValueError):
        chunk_source("hello", "example.py", max_chars=0)

    with pytest.raises(ValueError):
        chunk_source("hello", "example.py", max_lines=5, overlap_lines=5)



def test_python_functions_are_kept_together_when_they_fit():
    source = (
        "def first():\n"
        "    return 1\n"
        "\n"
        "def second():\n"
        "    return 2\n"
    )

    chunks = chunk_source(
        source,
        "example.py",
        max_chars=100,
        max_lines=10,
        overlap_lines=2,
    )

    assert len(chunks) == 1
    assert chunks[0]["content"] == source
    assert chunks[0]["start_line"] == 1
    assert chunks[0]["end_line"] == 5


def test_python_chunks_prefer_function_boundaries():
    source = (
        "def first():\n"
        "    return 1\n"
        "\n"
        "def second():\n"
        "    return 2\n"
    )

    chunks = chunk_source(
        source,
        "example.py",
        max_chars=100,
        max_lines=3,
        overlap_lines=0,
    )

    assert len(chunks) == 2
    assert chunks[0]["content"] == "def first():\n    return 1"
    assert chunks[0]["start_line"] == 1
    assert chunks[0]["end_line"] == 2
    assert chunks[1]["content"] == "def second():\n    return 2\n"
    assert chunks[1]["start_line"] == 4
    assert chunks[1]["end_line"] == 5

