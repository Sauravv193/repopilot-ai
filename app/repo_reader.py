
from pathlib import Path
from collections.abc import Iterator

SUPPORTED_EXTENSIONS = {".py", ".java", ".js", ".jsx", ".ts", ".tsx"}
IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "dist",
    "build",
}

MAX_FILES = 500


def read_repository(repo_path: str) -> list[dict]:
    root = Path(repo_path).resolve()

    if not root.is_dir():
        raise ValueError("Repository path is not a valid directory.")

    files = []

    for path in root.rglob("*"):
        if any(part in IGNORED_DIRS for part in path.parts):
            continue

        if not path.is_file() or path.suffix not in SUPPORTED_EXTENSIONS:
            continue

        # Avoid accidentally reading unusually large files.
        if path.stat().st_size > 200_000:
            continue

        files.append({
            "path": path.relative_to(root).as_posix(),
            "size_bytes": path.stat().st_size,
        })

        if len(files) >= MAX_FILES:
            break

    return files

MAX_FILE_SIZE = 100_000  # 100 KB
MAX_FILES_TO_READ = 20
MAX_TOTAL_CHARS = 100_000


def read_repository_contents(repo_path: str) -> dict:
    root = Path(repo_path).resolve()

    if not root.is_dir():
        raise ValueError("Repository path is not a valid directory.")

    results = []
    total_chars = 0

    for path in root.rglob("*"):
        if any(part in IGNORED_DIRS for part in path.parts):
            continue

        if not path.is_file() or path.suffix not in SUPPORTED_EXTENSIONS:
            continue

        if len(results) >= MAX_FILES_TO_READ:
            break

        try:
            if path.stat().st_size > MAX_FILE_SIZE:
                continue

            content = path.read_text(encoding="utf-8")

            remaining = MAX_TOTAL_CHARS - total_chars
            if remaining <= 0:
                break

            content = content[:remaining]
            if not content:
                continue

            results.append({
                "path": path.relative_to(root).as_posix(),
                "content": content,
            })

            total_chars += len(content)

        except (OSError, UnicodeDecodeError):
            continue

    return {
        "file_count": len(results),
        "total_characters": total_chars,
        "files": results,
    }








def iter_repository_contents(
    repo_path: str,
    start_after: str | None = None,
) -> Iterator[dict]:
    """Yield supported source files in stable path order, optionally resuming after a path."""

    root = Path(repo_path).resolve()

    if not root.is_dir():
        raise ValueError("Repository path is not a valid directory.")

    # Sort paths, not file contents, to make cursor-based iteration predictable.
    paths = sorted(
        root.rglob("*"),
        key=lambda path: path.relative_to(root).as_posix(),
    )

    for path in paths:
        try:
            relative_path = path.relative_to(root)
            relative_name = relative_path.as_posix()

            if start_after is not None and relative_name <= start_after:
                continue

            if any(part in IGNORED_DIRS for part in relative_path.parts):
                continue

            if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue

            if path.stat().st_size > MAX_FILE_SIZE:
                continue

            content = path.read_text(encoding="utf-8")

            yield {
                "path": relative_name,
                "content": content,
            }

        except (OSError, UnicodeDecodeError, ValueError):
            continue
