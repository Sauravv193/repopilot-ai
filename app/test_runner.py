
"""Run generated Python tests against a repository in restricted Docker."""

import re
import shutil
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path, PurePosixPath


DOCKER_IMAGE = "repopilot-test-runner:1.0"
TIMEOUT_SECONDS = 10
MAX_SOURCE_CHARS = 20_000
MAX_TEST_CHARS = 20_000
MAX_OUTPUT_BYTES = 32_000

# Additional sandbox safeguards for repository source preparation.
MAX_PROJECT_FILES = 2_000
MAX_PROJECT_FILE_BYTES = 200_000
MAX_PROJECT_BYTES = 20 * 1024 * 1024

IGNORED_DIRS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__",
    ".pytest_cache", ".mypy_cache", ".tox", "dist", "build",
    ".idea", ".vscode", "coverage",
}

IGNORED_FILES = {
    ".env", ".env.local", ".env.development", ".env.production",
}

PYTHON_PATH_RE = re.compile(r"^[A-Za-z0-9_./-]+\.py$")


def _clean_generated_tests(tests: str) -> str:
    tests = tests.strip()

    if tests.startswith("```"):
        lines = tests.splitlines()
        if len(lines) >= 2 and lines[-1].strip() == "```":
            tests = "\n".join(lines[1:-1]).strip()

    return tests


def _safe_relative_python_path(filename: str) -> Path:
    """Validate a repository-relative Python source path."""
    if not isinstance(filename, str) or not PYTHON_PATH_RE.fullmatch(filename):
        raise ValueError("A valid repository-relative Python filename is required.")

    normalized = filename.replace("\\", "/")
    relative = PurePosixPath(normalized)

    if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts):
        raise ValueError("Source filename must stay inside the repository.")

    return Path(*relative.parts)


def _prepare_python_project(repo_root: Path, workspace: Path) -> int:
    """Copy Python source files only; never copy secrets or dependency folders."""
    copied_files = 0
    copied_bytes = 0

    for source in sorted(repo_root.rglob("*.py")):
        try:
            relative = source.relative_to(repo_root)

            if any(part in IGNORED_DIRS for part in relative.parts):
                continue

            if source.is_symlink() or not source.is_file():
                continue

            if source.name in IGNORED_FILES or source.name.startswith(".env"):
                continue

            size = source.stat().st_size
            if size > MAX_PROJECT_FILE_BYTES:
                continue

            if copied_files >= MAX_PROJECT_FILES:
                raise ValueError(
                    f"Test workspace contains more than {MAX_PROJECT_FILES} Python files."
                )

            if copied_bytes + size > MAX_PROJECT_BYTES:
                raise ValueError(
                    "Python source files exceed the 20 MB test workspace safeguard."
                )

            destination = workspace / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)

            copied_files += 1
            copied_bytes += size

        except (OSError, ValueError):
            raise

    return copied_files


def _read_limited_output(pipe, output: bytearray) -> None:
    try:
        while True:
            chunk = pipe.read(4096)
            if not chunk:
                break

            remaining = MAX_OUTPUT_BYTES - len(output)
            if remaining > 0:
                output.extend(chunk[:remaining])
    finally:
        pipe.close()


def run_python_tests(
    filename: str,
    code: str,
    generated_tests: str,
    repo_path: str,
) -> dict:
    """Execute generated tests with repository imports in an isolated container."""

    relative_source = _safe_relative_python_path(filename)

    if not isinstance(repo_path, str) or not repo_path.strip():
        raise ValueError("Repository path is required to run project tests.")

    repo_root = Path(repo_path).resolve()

    if not repo_root.is_dir():
        raise ValueError("Connected repository path is not a valid directory.")

    if not isinstance(code, str) or not code.strip():
        raise ValueError("Source code cannot be empty.")

    if len(code) > MAX_SOURCE_CHARS:
        raise ValueError(f"Source code exceeds {MAX_SOURCE_CHARS} characters.")

    if not isinstance(generated_tests, str):
        raise ValueError("Generated tests must be text.")

    tests = _clean_generated_tests(generated_tests)

    if not tests:
        raise ValueError("Generated tests cannot be empty.")

    if len(tests) > MAX_TEST_CHARS:
        raise ValueError(f"Generated tests exceed {MAX_TEST_CHARS} characters.")

    source_in_repo = (repo_root / relative_source).resolve()

    if not source_in_repo.is_relative_to(repo_root) or not source_in_repo.is_file():
        raise ValueError("Selected source file does not exist inside the repository.")

    container_name = f"repopilot-tests-{uuid.uuid4().hex[:12]}"
    output = bytearray()
    timed_out = False
    exit_code = None

    with tempfile.TemporaryDirectory(prefix="repopilot-tests-") as temp_dir:
        workspace = Path(temp_dir)

        copied_files = _prepare_python_project(repo_root, workspace)

        # Use the exact source content currently selected in the frontend.
        destination = workspace / relative_source
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(code, encoding="utf-8")

        (workspace / "test_generated.py").write_text(tests, encoding="utf-8")

        command = [
            "docker", "run",
            "--name", container_name,
            "--network", "none",
            "--read-only",
            "--memory", "256m",
            "--cpus", "0.5",
            "--pids-limit", "64",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--user", "65534:65534",
            "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777",
            "--mount",
            f"type=bind,source={workspace.resolve()},target=/workspace,readonly",
            "--workdir", "/workspace",
            "--env", "PYTHONDONTWRITEBYTECODE=1",
            "--env", "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
            "--env", "PYTHONPATH=/workspace",
            DOCKER_IMAGE,
            "python", "-m", "pytest",
            "-p", "no:cacheprovider",
            "-q",
            "/workspace/test_generated.py",
        ]

        process = None
        reader = None

        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
            )

            reader = threading.Thread(
                target=_read_limited_output,
                args=(process.stdout, output),
                daemon=True,
            )
            reader.start()

            try:
                exit_code = process.wait(timeout=TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                timed_out = True
                process.kill()
                process.wait()

            reader.join(timeout=2)

        except FileNotFoundError as exc:
            raise RuntimeError(
                "Docker CLI was not found. Install/start Docker Desktop and retry."
            ) from exc
        finally:
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()

            subprocess.run(
                ["docker", "rm", "-f", container_name],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )

    output_text = output.decode("utf-8", errors="replace")
    if len(output) >= MAX_OUTPUT_BYTES:
        output_text += "\n[Output truncated at 32 KB.]"

    return {
        "filename": relative_source.as_posix(),
        "passed": exit_code == 0 and not timed_out,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "python_project_files_copied": copied_files,
        "output": output_text,
    }
