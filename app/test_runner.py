
"""Run AI-generated Python tests in a restricted Docker container."""

import re
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path


DOCKER_IMAGE = "repopilot-test-runner:1.0"
TIMEOUT_SECONDS = 10
MAX_SOURCE_CHARS = 20_000
MAX_TEST_CHARS = 20_000
MAX_OUTPUT_BYTES = 32_000

# Permit only a simple Python module filename, never a path.
PYTHON_FILENAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,99}\.py$")


def _clean_generated_tests(tests: str) -> str:
    """Remove a surrounding Markdown code fence, if present."""
    tests = tests.strip()

    if tests.startswith("```"):
        lines = tests.splitlines()
        if len(lines) >= 2 and lines[-1].strip() == "```":
            tests = "\n".join(lines[1:-1]).strip()

    return tests


def _read_limited_output(pipe, output: bytearray) -> None:
    """Drain output continuously but retain no more than MAX_OUTPUT_BYTES."""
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
) -> dict:
    """Execute one Python module and its generated tests in Docker."""

    if not isinstance(filename, str) or not PYTHON_FILENAME_RE.fullmatch(filename):
        raise ValueError(
            "filename must be a simple Python filename such as calculator.py"
        )

    if not isinstance(code, str) or not code.strip():
        raise ValueError("Source code cannot be empty")

    if len(code) > MAX_SOURCE_CHARS:
        raise ValueError(f"Source code exceeds {MAX_SOURCE_CHARS} characters")

    if not isinstance(generated_tests, str):
        raise ValueError("Generated tests must be text")

    tests = _clean_generated_tests(generated_tests)

    if not tests:
        raise ValueError("Generated tests cannot be empty")

    if len(tests) > MAX_TEST_CHARS:
        raise ValueError(f"Generated tests exceed {MAX_TEST_CHARS} characters")

    container_name = f"repopilot-tests-{uuid.uuid4().hex[:12]}"
    output = bytearray()
    timed_out = False
    exit_code = None

    # Temporary host directory is deleted automatically after the run.
    with tempfile.TemporaryDirectory(prefix="repopilot-tests-") as temp_dir:
        workspace = Path(temp_dir)
        (workspace / filename).write_text(code, encoding="utf-8")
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

            # Clean up even if the Docker CLI was interrupted.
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
        "filename": filename,
        "passed": exit_code == 0 and not timed_out,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "output": output_text,
    }
