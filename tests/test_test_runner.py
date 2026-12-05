
import subprocess
from unittest.mock import patch

import pytest

from app.test_runner import run_python_tests


def test_rejects_invalid_filename():
    with pytest.raises(ValueError, match="filename"):
        run_python_tests(
            filename="../malicious.py",
            code="print('hello')",
            generated_tests="def test_example():\n    assert True",
        )


def test_rejects_empty_source():
    with pytest.raises(ValueError, match="Source code"):
        run_python_tests(
            filename="example.py",
            code=" ",
            generated_tests="def test_example():\n    assert True",
        )


def test_rejects_empty_tests():
    with pytest.raises(ValueError, match="Generated tests"):
        run_python_tests(
            filename="example.py",
            code="value = 1",
            generated_tests=" ",
        )


def test_rejects_oversized_source():
    with pytest.raises(ValueError, match="exceeds"):
        run_python_tests(
            filename="example.py",
            code="x" * 20_001,
            generated_tests="def test_example():\n    assert True",
        )


@patch("app.test_runner.subprocess.run")
@patch("app.test_runner.subprocess.Popen")
def test_reports_successful_execution(mock_popen, mock_cleanup):
    process = mock_popen.return_value
    process.stdout = None
    process.wait.return_value = 0
    process.poll.return_value = 0

    class FakeReader:
        def __init__(self, target, args, daemon):
            self.target = target
            self.args = args

        def start(self):
            # Simulate an empty Docker output stream.
            pass

        def join(self, timeout=None):
            pass

    with patch("app.test_runner.threading.Thread", FakeReader):
        result = run_python_tests(
            filename="example.py",
            code="value = 1",
            generated_tests="def test_example():\n    assert True",
        )

    assert result["passed"] is True
    assert result["timed_out"] is False
    assert result["exit_code"] == 0
    mock_popen.assert_called_once()
    mock_cleanup.assert_called_once()


@patch("app.test_runner.subprocess.run")
@patch("app.test_runner.subprocess.Popen")
def test_reports_timeout(mock_popen, mock_cleanup):
    process = mock_popen.return_value
    process.stdout = None
    process.wait.side_effect = [
        subprocess.TimeoutExpired(cmd="docker run", timeout=10),
        -9,
    ]
    process.poll.return_value = -9

    class FakeReader:
        def __init__(self, target, args, daemon):
            pass

        def start(self):
            pass

        def join(self, timeout=None):
            pass

    with patch("app.test_runner.threading.Thread", FakeReader):
        result = run_python_tests(
            filename="example.py",
            code="value = 1",
            generated_tests="def test_example():\n    assert True",
        )

    assert result["passed"] is False
    assert result["timed_out"] is True
    assert result["exit_code"] is None
    process.kill.assert_called_once()
    mock_cleanup.assert_called_once()
