
import pytest

import app.repo_indexer as repo_indexer


def mock_files(monkeypatch, files):
    monkeypatch.setattr(
        repo_indexer,
        "iter_repository_contents",
        lambda path: iter(files),
    )


def test_build_chunks_from_multiple_files(monkeypatch):
    mock_files(
        monkeypatch,
        [
            {"path": "app/main.py", "content": "def main():\n    return 1"},
            {"path": "app/utils.py", "content": "def helper():\n    return 2"},
        ],
    )

    result = repo_indexer.build_repository_chunks("sample-repo")

    assert result["files_discovered_by_reader"] == 2
    assert result["files_processed"] == 2
    assert result["chunk_count"] == 2
    assert {c["file_path"] for c in result["chunks"]} == {
        "app/main.py",
        "app/utils.py",
    }


def test_chunk_limit_is_enforced(monkeypatch):
    mock_files(
        monkeypatch,
        [
            {"path": "one.py", "content": "a\nb\nc\nd\ne\nf"},
            {"path": "two.py", "content": "g\nh\ni\nj\nk\nl"},
        ],
    )

    result = repo_indexer.build_repository_chunks(
        "sample-repo", max_chunks=1
    )

    assert result["chunk_count"] == 1
    assert result["chunks_truncated"] is True


def test_invalid_chunk_limit_is_rejected():
    with pytest.raises(ValueError):
        repo_indexer.build_repository_chunks("sample-repo", max_chunks=0)

    with pytest.raises(ValueError):
        repo_indexer.build_repository_chunks("sample-repo", max_chunks=201)


def test_empty_files_are_counted_as_processed(monkeypatch):
    mock_files(
        monkeypatch,
        [
            {"path": "empty.py", "content": ""},
            {"path": "blank.py", "content": ""},
        ],
    )

    result = repo_indexer.build_repository_chunks("sample-repo")

    assert result["files_discovered_by_reader"] == 2
    assert result["files_processed"] == 2
    assert result["chunk_count"] == 0
    assert result["chunks"] == []
    assert result["chunks_truncated"] is False


def test_empty_repository_returns_no_chunks(monkeypatch):
    mock_files(monkeypatch, [])

    result = repo_indexer.build_repository_chunks("empty-repo")

    assert result["files_discovered_by_reader"] == 0
    assert result["files_processed"] == 0
    assert result["characters_read"] == 0
    assert result["chunk_count"] == 0
    assert result["chunks"] == []
    assert result["chunks_truncated"] is False


def test_character_count_tracks_processed_content(monkeypatch):
    mock_files(
        monkeypatch,
        [
            {"path": "one.py", "content": "print('one')"},
            {"path": "two.py", "content": "print('two')"},
        ],
    )

    result = repo_indexer.build_repository_chunks("sample-repo")

    assert result["characters_read"] == len("print('one')") + len("print('two')")


def test_chunks_preserve_file_paths_and_line_numbers(monkeypatch):
    mock_files(
        monkeypatch,
        [
            {
                "path": "app/main.py",
                "content": "def main():\n    return 1\n",
            },
            {
                "path": "app/utils.py",
                "content": "def helper():\n    return 2\n",
            },
        ],
    )

    result = repo_indexer.build_repository_chunks("sample-repo")

    assert result["chunk_count"] == 2

    for chunk in result["chunks"]:
        assert chunk["file_path"] in {"app/main.py", "app/utils.py"}
        assert chunk["start_line"] >= 1
        assert chunk["end_line"] >= chunk["start_line"]

    assert {c["file_path"] for c in result["chunks"]} == {
        "app/main.py",
        "app/utils.py",
    }


def test_empty_iterator_reports_zero_files(monkeypatch):
    mock_files(monkeypatch, [])

    result = repo_indexer.build_repository_chunks("sample-repo")

    assert result["files_discovered_by_reader"] == 0
    assert result["files_processed"] == 0
    assert result["characters_read"] == 0
    assert result["chunk_count"] == 0


def test_chunk_count_matches_returned_chunks(monkeypatch):
    mock_files(
        monkeypatch,
        [
            {"path": "one.py", "content": "def one():\n    return 1\n"},
            {"path": "two.py", "content": "def two():\n    return 2\n"},
            {"path": "three.py", "content": "def three():\n    return 3\n"},
        ],
    )

    result = repo_indexer.build_repository_chunks(
        "sample-repo", max_chunks=2
    )

    assert result["chunk_count"] == len(result["chunks"])
    assert result["chunk_count"] <= 2


def test_indexer_stops_processing_after_chunk_limit(monkeypatch):
    mock_files(
        monkeypatch,
        [
            {"path": "one.py", "content": "def one():\n    return 1\n"},
            {"path": "two.py", "content": "def two():\n    return 2\n"},
            {"path": "three.py", "content": "def three():\n    return 3\n"},
        ],
    )

    result = repo_indexer.build_repository_chunks(
        "sample-repo", max_chunks=1
    )

    assert result["chunk_count"] == 1
    assert result["files_processed"] == 1
    assert result["chunks_truncated"] is True


def test_exact_chunk_limit_without_remaining_files_is_not_truncated(
    monkeypatch,
):
    mock_files(
        monkeypatch,
        [{"path": "one.py", "content": "def one():\n    return 1\n"}],
    )

    result = repo_indexer.build_repository_chunks(
        "sample-repo", max_chunks=1
    )

    assert result["chunk_count"] == 1
    assert result["files_processed"] == 1
    assert result["chunks_truncated"] is False


def test_truncation_is_reported_when_one_file_exceeds_limit(monkeypatch):
    mock_files(
        monkeypatch,
        [
            {
                "path": "large.py",
                "content": "\n".join(
                    f"line_{i} = {i}" for i in range(300)
                ),
            },
        ],
    )

    result = repo_indexer.build_repository_chunks(
        "sample-repo", max_chunks=1
    )

    assert result["chunk_count"] == 1
    assert result["chunks_truncated"] is True

def test_resume_cursor_returns_remaining_chunks(monkeypatch):
    mock_files(
        monkeypatch,
        [
            {
                "path": "large.py",
                "content": "\n".join(
                    f"line_{i} = {i}" for i in range(300)
                ),
            },
        ],
    )

    first_batch = repo_indexer.build_repository_chunks(
        "sample-repo",
        max_chunks=1,
    )

    assert first_batch["chunks_truncated"] is True
    assert first_batch["next_cursor"] is not None

    cursor = first_batch["next_cursor"]

    # Use the same mocked file collection for the second batch.
    second_batch = repo_indexer.build_repository_chunks(
        "sample-repo",
        max_chunks=1,
        start_after=cursor["start_after"],
        resume_file_path=cursor["resume_file_path"],
        start_chunk_index=cursor["start_chunk_index"],
    )

    assert second_batch["chunk_count"] == 1
    assert (
        second_batch["chunks"][0]["start_line"]
        > first_batch["chunks"][0]["start_line"]
    )


def test_resume_cursor_is_none_when_indexing_is_complete(monkeypatch):
    mock_files(
        monkeypatch,
        [
            {
                "path": "small.py",
                "content": "def example():\n    return 1\n",
            },
        ],
    )

    result = repo_indexer.build_repository_chunks(
        "sample-repo",
        max_chunks=10,
    )

    assert result["chunks_truncated"] is False
    assert result["next_cursor"] is None
