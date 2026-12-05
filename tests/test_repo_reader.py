
from app.repo_reader import iter_repository_contents


def test_iterator_returns_files_in_stable_path_order(tmp_path):
    (tmp_path / "z.py").write_text("z = 1", encoding="utf-8")
    (tmp_path / "a.py").write_text("a = 1", encoding="utf-8")
    (tmp_path / "nested").mkdir()
    (tmp_path / "nested" / "b.py").write_text(
        "b = 1", encoding="utf-8"
    )

    files = list(iter_repository_contents(str(tmp_path)))

    assert [item["path"] for item in files] == [
        "a.py",
        "nested/b.py",
        "z.py",
    ]


def test_iterator_resumes_after_given_path(tmp_path):
    for name in ["a.py", "b.py", "c.py"]:
        (tmp_path / name).write_text(
            f"# {name}", encoding="utf-8"
        )

    files = list(
        iter_repository_contents(
            str(tmp_path),
            start_after="b.py",
        )
    )

    assert [item["path"] for item in files] == ["c.py"]


def test_iterator_keeps_ignoring_virtual_environment(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / ".venv").mkdir()

    (tmp_path / "app" / "main.py").write_text(
        "print('hello')", encoding="utf-8"
    )
    (tmp_path / ".venv" / "ignored.py").write_text(
        "print('ignored')", encoding="utf-8"
    )

    files = list(iter_repository_contents(str(tmp_path)))

    assert [item["path"] for item in files] == ["app/main.py"]


def test_iterator_rejects_invalid_repository_path(tmp_path):
    missing = tmp_path / "missing"

    try:
        list(iter_repository_contents(str(missing)))
        assert False, "Expected invalid repository path to be rejected"
    except ValueError as exc:
        assert "valid directory" in str(exc)
