
from unittest.mock import MagicMock, patch

import pytest

from app.ai_service import generate_unit_tests


@patch("app.ai_service.genai.Client")
@patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"})
def test_generate_unit_tests_returns_generated_code(mock_client_class):
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client
    mock_client.models.generate_content.return_value.text = (
        "import calculator\n\n"
        "def test_add():\n"
        "    assert calculator.add(2, 3) == 5\n"
    )

    result = generate_unit_tests(
        code="def add(a, b):\n    return a + b",
        filename="calculator.py",
    )

    assert "import calculator" in result
    assert "def test_add()" in result
    assert "def add(a, b)" not in result
    mock_client.models.generate_content.assert_called_once()


@pytest.mark.parametrize(
    ("code", "filename"),
    [
        ("", "calculator.py"),
        ("def add(a, b): return a + b", ""),
        ("def add(a, b): return a + b", "calculator.txt"),
    ],
)
@patch.dict("os.environ", {"GEMINI_API_KEY": "test-key"})
def test_generate_unit_tests_rejects_invalid_input(code, filename):
    with pytest.raises(ValueError):
        generate_unit_tests(code=code, filename=filename)
