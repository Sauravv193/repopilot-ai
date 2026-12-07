
"""Run generated Java JUnit 5 tests in a restricted Docker container."""

import re
import shutil
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path, PurePosixPath


DOCKER_IMAGE = "repopilot-java-test-runner:1.0"
TIMEOUT_SECONDS = 20
MAX_SOURCE_CHARS = 20_000
MAX_TEST_CHARS = 20_000
MAX_OUTPUT_BYTES = 32_000

MAX_PROJECT_FILES = 1_000
MAX_PROJECT_FILE_BYTES = 200_000
MAX_PROJECT_BYTES = 20 * 1024 * 1024

IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".tox",
    "dist",
    "build",
    "target",
    ".idea",
    ".vscode",
    "coverage",
}

IGNORED_FILES = {
    ".env",
    ".env.local",
    ".env.development",
    ".env.production",
}

JAVA_PATH_RE = re.compile(r"^[A-Za-z0-9_./-]+\.java$")
PACKAGE_RE = re.compile(
    r"^\s*package\s+([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)\s*;",
    re.MULTILINE,
)
CLASS_RE = re.compile(
    r"\bclass\s+([A-Za-z_$][A-Za-z0-9_$]*)"
)


def _clean_generated_tests(tests: str) -> str:
    tests = tests.strip()

    if tests.startswith("```"):
        lines = tests.splitlines()

        if len(lines) >= 2 and lines[-1].strip() == "```":
            tests = "\n".join(lines[1:-1]).strip()

    return tests


def _safe_relative_java_path(filename: str) -> Path:
    """Validate a repository-relative Java source path."""

    if not isinstance(filename, str) or not JAVA_PATH_RE.fullmatch(filename):
        raise ValueError(
            "A valid repository-relative .java filename is required."
        )

    normalized = filename.replace("\\", "/")
    relative = PurePosixPath(normalized)

    if relative.is_absolute() or any(
        part in {"", ".", ".."} for part in relative.parts
    ):
        raise ValueError(
            "Source filename must stay inside the repository."
        )

    return Path(*relative.parts)


def _prepare_java_project(repo_root: Path, workspace: Path) -> int:
    """Copy Java source files only, excluding secrets and dependency folders."""

    copied_files = 0
    copied_bytes = 0

    for source in sorted(repo_root.rglob("*.java")):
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
                f"Java project contains more than {MAX_PROJECT_FILES} source files."
            )

        if copied_bytes + size > MAX_PROJECT_BYTES:
            raise ValueError(
                "Java source files exceed the 20 MB test workspace safeguard."
            )

        destination = workspace / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)

        copied_files += 1
        copied_bytes += size

    return copied_files


def _read_limited_output(pipe, output: bytearray) -> None:
    """Read process output without allowing unlimited memory growth."""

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


def _get_test_class(tests: str) -> tuple[str, str]:
    """Return the generated test's package and class name."""

    package_match = PACKAGE_RE.search(tests)
    package_name = package_match.group(1) if package_match else ""

    class_match = CLASS_RE.search(tests)

    if not class_match:
        raise ValueError(
            "Generated Java tests must contain a test class declaration."
        )

    class_name = class_match.group(1)

    if package_name:
        qualified_name = f"{package_name}.{class_name}"
    else:
        qualified_name = class_name

    return package_name, qualified_name


def run_java_tests(
    filename: str,
    code: str,
    generated_tests: str,
    repo_path: str,
) -> dict:
    """Compile Java project sources and execute generated JUnit 5 tests."""

    relative_source = _safe_relative_java_path(filename)

    if not isinstance(repo_path, str) or not repo_path.strip():
        raise ValueError("Repository path is required to run project tests.")

    repo_root = Path(repo_path).resolve()

    if not repo_root.is_dir():
        raise ValueError("Connected repository path is not a valid directory.")

    if not isinstance(code, str) or not code.strip():
        raise ValueError("Source code cannot be empty.")

    if len(code) > MAX_SOURCE_CHARS:
        raise ValueError(
            f"Source code exceeds {MAX_SOURCE_CHARS} characters."
        )

    if not isinstance(generated_tests, str):
        raise ValueError("Generated tests must be text.")

    tests = _clean_generated_tests(generated_tests)

    if not tests:
        raise ValueError("Generated tests cannot be empty.")

    if len(tests) > MAX_TEST_CHARS:
        raise ValueError(
            f"Generated tests exceed {MAX_TEST_CHARS} characters."
        )

    package_name, test_class = _get_test_class(tests)

    source_in_repo = (repo_root / relative_source).resolve()

    if (
        not source_in_repo.is_relative_to(repo_root)
        or not source_in_repo.is_file()
    ):
        raise ValueError(
            "Selected Java source file does not exist inside the repository."
        )

    # Confirm Docker and the required image are available before execution.
    try:
        image_check = subprocess.run(
            ["docker", "image", "inspect", DOCKER_IMAGE],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            check=False,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "Docker CLI was not found. Install/start Docker Desktop and retry."
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            "Docker did not respond in time. Check Docker Desktop."
        ) from exc

    if image_check.returncode != 0:
        raise RuntimeError(
            "Java test runner image is missing. Build it using the provided Docker command."
        )

    container_name = f"repopilot-java-tests-{uuid.uuid4().hex[:12]}"
    output = bytearray()
    timed_out = False
    exit_code = None

    with tempfile.TemporaryDirectory(
        prefix="repopilot-java-tests-"
    ) as temp_dir:
        workspace = Path(temp_dir)

        copied_files = _prepare_java_project(repo_root, workspace)

        # Replace the copied selected source with the exact editor content.
        destination = workspace / relative_source
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(code, encoding="utf-8")

        # Place the generated test in its declared Java package directory.
        test_directory = workspace

        if package_name:
            test_directory = workspace.joinpath(*package_name.split("."))

        test_directory.mkdir(parents=True, exist_ok=True)

        test_file = test_directory / f"{test_class.rsplit('.', 1)[-1]}.java"
        test_file.write_text(tests, encoding="utf-8")

        # Compile every staged Java source file, including the generated test.
        source_files = sorted(workspace.rglob("*.java"))

        if not source_files:
            raise ValueError("No Java source files were found to compile.")

        source_arguments = [
            f"/workspace/{path.relative_to(workspace).as_posix()}"
            for path in source_files
        ]

        command = [
            "docker",
            "run",
            "--name",
            container_name,
            "--network",
            "none",
            "--read-only",
            "--memory",
            "512m",
            "--memory-swap",
            "512m",
            "--cpus",
            "0.5",
            "--pids-limit",
            "64",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--user",
            "65534:65534",
            "--tmpfs",
            "/tmp:rw,nosuid,nodev,size=64m,mode=1777",
            "--mount",
            f"type=bind,source={workspace.resolve()},target=/workspace,readonly",
            "--workdir",
            "/workspace",
            "--env",
            f"TEST_CLASS={test_class}",
            DOCKER_IMAGE,
            "sh",
            "-c",
            (
                "mkdir -p /tmp/classes "
                "&& javac -proc:none -encoding UTF-8 "
                "-cp /opt/junit/junit-platform-console-standalone.jar "
                "-d /tmp/classes \"$@\" "
                "&& java "
                "-XX:ActiveProcessorCount=1 "
                "-XX:-UsePerfData "
                "-Xmx128m "
                "-cp /tmp/classes:/opt/junit/junit-platform-console-standalone.jar "
                "org.junit.platform.console.ConsoleLauncher "
                "execute --select-class \"$TEST_CLASS\" --details=tree"
            ),
            "repopilot",
            *source_arguments,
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
        "java_project_files_copied": copied_files,
        "output": output_text,
    }
